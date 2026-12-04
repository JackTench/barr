#!/usr/bin/env python3

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

# ROM offset of the start of the input file.
# Used to report ROM addresses.
ROM_BASE: Final = 0x237D0

# Repo root, so default paths work wherever this is run from.
ROOT: Final = Path(__file__).resolve().parent.parent

# ELF constants (32-bit, big-endian, MIPS, relocatable).
EM_MIPS: Final = 8
ET_REL: Final = 1
EF_MIPS_ARCH_2: Final = 0x10000000
SHT_PROGBITS, SHT_SYMTAB, SHT_STRTAB, SHT_NOBITS, SHT_REL = 1, 2, 3, 8, 9
SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 1, 2, 4
STB_LOCAL, STB_GLOBAL = 0, 1
STT_FUNC, STT_SECTION = 2, 3
R_MIPS_32, R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16 = 2, 4, 5, 6

# Section indices in the ELF we write. Symbol N (1-4) is the section symbol for section N.
TEXT, RODATA, DATA, BSS = 1, 2, 3, 4

# RELA "target section" field (bits 31-28) -> ELF section.
TARGET_SECTION: Final = {0: TEXT, 1: RODATA, 2: DATA, 3: BSS}
# RELA "patch section" field (bits 27-26) -> ELF section. Note 1 and 2 are swapped vs target.
PATCH_SECTION: Final = {0: TEXT, 1: DATA, 2: RODATA}
# RELA type field (bits 25-22) -> ELF relocation type. 3 and 4 are no-ops in the loader.
RELOC_TYPE: Final = {0: R_MIPS_HI16, 1: R_MIPS_LO16, 2: R_MIPS_26, 5: R_MIPS_32, 6: R_MIPS_32}

# CLI arguments (for parser).
class Args(argparse.Namespace):
    # Ignore warnings.
    file: str # pyright: ignore[reportUninitializedInstanceVariable]
    out: str # pyright: ignore[reportUninitializedInstanceVariable]

# One MODU FORM, split into it's parts.
@dataclass
class Module:
    rom: int
    # From MDBG, without ".o".
    name: str
    # 4 character ID from COMM.
    ident: str
    # Bytes the loader reserves before code.
    prefix: int
    # Entry point, offset into .text.
    entry: int
    # COMM +0x20, overwritten at load time.
    unknown_20: int
    text: bytes
    rodata: bytes
    data: bytes
    bss_size: int
    relocs: list[int]

def be32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "big")

# Helper for parsing one MODU FORM's chunks into a module.
def parse_module(data: bytes, pos: int, size: int) -> Module:
    chunks: dict[bytes, bytes] = {}
    chunk = pos + 12
    while chunk + 8 <= pos + 8 + size:
        length = be32(data, chunk + 4)
        chunks[data[chunk : chunk + 4]] = data[chunk + 8 : chunk + 8 + length]
        chunk += 8 + length

    comm, code, rela = chunks[b"COMM"], chunks[b"CODE"], chunks[b"RELA"]
    prefix, entry, text_size, rodata_size, data_size, bss_size, count = (
        be32(comm, i) for i in range(0, 0x1C, 4)
    )
    if text_size + rodata_size + data_size != len(code):
        raise ValueError(f"MODU at ROM 0x{pos + ROM_BASE:X}: section sizes don't add uup to CODE")

    rodata_start = text_size
    data_start = text_size + rodata_size
    return Module(
        rom=pos + ROM_BASE,
        name=chunks[b"MDBG"].split(b"\0")[0].decode("ascii").removesuffix(".o"),
        ident=comm[0x1C:0x20].decode("ascii"),
        prefix=prefix,
        entry=entry,
        unknown_20=be32(comm, 0x20),
        text=code[:rodata_start],
        rodata=code[rodata_start:data_start],
        data=code[data_start:],
        bss_size=bss_size,
        relocs=[be32(rela, i * 4) for i in range(count)],
    )

# Helper for scanning for every MODU FORM in the blob.
def find_modules(data: bytes) -> list[Module]:
    modules: list[Module] = []
    pos = 0
    while (pos := data.find(b"FORM", pos)) != -1:
        size = be32(data, pos + 4)
        if data[pos + 8 : pos + 12] != b"MODU" or pos + 8 + size > len(data):
            pos += 4
            continue
        modules.append(parse_module(data, pos, size))
        pos += 8 + size
    return modules

# Helper for converting RELA words into ELF REL entries, grouped by the section they patch.
# Order is kept, so each HI16 stays directly before it's LO16 as ELF expects.
def convert_relocs(module: Module) -> dict[int, list[tuple[int, int, int]]]:
    rels: dict[int, list[tuple[int, int, int]]] = {TEXT: [], RODATA: [], DATA: []}
    for word in module.relocs:
        target = TARGET_SECTION[word >> 28]
        patch = PATCH_SECTION[(word >> 26) & 0x3]
        kind = (word >> 22) & 0xF
        offset = (word & 0x3FFFFF) << 1
        if kind not in RELOC_TYPE:
            continue
        # The append is already in the instruction/word. (REL style)
        # Carries over as is.
        rels[patch].append((offset, target, RELOC_TYPE[kind]))
    return rels

# Helper for building a string table.
# Returns the bytes and each string's offset.
def strtab(names: list[str]) -> tuple[bytes, dict[str, int]]:
    blob = b"\0"
    offsets: dict[str, int] = {"": 0}
    for name in names:
        if name not in offsets:
            offsets[name] = len(blob)
            blob += name.encode("ascii") + b"\0"
    return blob, offsets

# Helper for writing a module as a relocatable ELF object.
def build_elf(module: Module) -> bytes:
    rels = convert_relocs(module)
    entry_name = f"{module.name}_entry"

    # Symbols: null, one per section
    # (.text/.rodata/.data/.bss)
    # then the global entry point.
    sym_strs, sym_offsets = strtab([entry_name])
    symbols = struct.pack(">IIIBBH", 0, 0, 0, 0, 0, 0)
    for section in (TEXT, RODATA, DATA, BSS):
        symbols += struct.pack(">IIIBBH", 0, 0, 0, (STB_LOCAL << 4) | STT_SECTION, 0, section)
    first_global = 5
    symbols += struct.pack(
        ">IIIBBH", sym_offsets[entry_name], module.entry, 0, (STB_GLOBAL << 4) | STT_FUNC, 0 , TEXT
    )

    def rel_bytes(entries: list[tuple[int, int, int]]) -> bytes:
        return b"".join(struct.pack(">II", off, (sym << 8) | kind) for off, sym, kind in entries)

    # (name, type, flags, contents, size if NOBITS, link, info, align, entsize)
    SYMTAB, STRTAB = 8, 9
    sections = [
        (".text", SHT_PROGBITS, SHF_ALLOC | SHF_EXECINSTR, module.text, 0, 0, 0, 16, 0),
        (".rodata", SHT_PROGBITS, SHF_ALLOC, module.rodata, 0, 0, 0, 16, 0),
        (".data", SHT_PROGBITS, SHF_ALLOC | SHF_WRITE, module.data, 0, 0, 0, 16, 0),
        (".bss", SHT_NOBITS, SHF_ALLOC | SHF_WRITE, b"", module.bss_size, 0, 0, 16, 0),
        (".rel.text", SHT_REL, 0, rel_bytes(rels[TEXT]), 0, SYMTAB, TEXT, 4, 8),
        (".rel.rodata", SHT_REL, 0, rel_bytes(rels[RODATA]), 0, SYMTAB, RODATA, 4, 8),
        (".rel.data", SHT_REL, 0, rel_bytes(rels[DATA]), 0, SYMTAB, DATA, 4, 8),
        (".symtab", SHT_SYMTAB, 0, symbols, 0, STRTAB, first_global, 4, 16),
        (".strtab", SHT_STRTAB, 0, sym_strs, 0, 0, 0, 1, 0),
    ]
    shstr, shstr_offsets = strtab([s[0] for s in sections] + [".shstrtab"])
    sections.append((".shstrtab", SHT_STRTAB, 0, shstr, 0, 0, 0, 1, 0))

    # Lay out section contents after the 52-byte ELF header, then the section header table.
    body = b""
    headers = struct.pack(">10I", *([0] * 10))
    for name, kind, flags, contents, nobits_size, link, info, align, entsize in sections:
        offset = 52 + len(body)
        offset += -offset % align
        body += b"\0" * (offset - 52 - len(body)) + contents
        size = nobits_size if kind == SHT_NOBITS else len(contents)
        headers += struct.pack(
            ">10I", shstr_offsets[name], kind, flags, 0, offset, size, link, info, align, entsize
        )
    body += b"\0" * (-(52 + len(body)) % 4)
    shoff = 52 + len(body)

    # 32 bit big endian ver 1
    ident = b"\x7fELF" + bytes([1, 2, 1]) + b"\0" * 9
    header = ident + struct.pack(
        ">HHIIIIIHHHHHH",
        ET_REL, EM_MIPS, 1, 0, 0, shoff, EF_MIPS_ARCH_2,
        52, 0, 0, 40, len(sections) + 1, len(sections),
    )
    return header + body + headers

# Helper for the info the ELF can't hold.
# Needed to pack the MODU back up.
def sidecar(module: Module) -> str:
    info = {
        "name": module.name,
        "id": module.ident,
        "rom": f"0x{module.rom:X}",
        "prefix": module.prefix,
        "entry": module.entry,
        "unknown_20": f"0x{module.unknown_20:X}",
    }
    # Spit out as JSON.
    return json.dumps(info, indent=2) + "\n"

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract MODU code modules as relocatable ELF objects.")
    _ = parser.add_argument("file", nargs="?", default=str(ROOT / "assets" / "237D0.bin"), help="file to search")
    _ = parser.add_argument("-o", "--out", default=str(ROOT / "assets" / "modules"), help="output folder")
    args = parser.parse_args(namespace=Args())

    try:
        data = Path(args.file).read_bytes()
        modules = find_modules(data)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for module in modules:
            _ = (out / f"{module.name}.o").write_bytes(build_elf(module))
            _ = (out / f"{module.name}.json").write_text(sidecar(module))
            print(
                f"ROM 0x{module.rom:X} {module.ident} {module.name}.o: "
                + f"text 0x{len(module.text):X} rodata 0x{len(module.rodata):X} "
                + f"data 0x{len(module.data):X} bss 0x{module.bss_size:X} relocs {len(module.relocs)}"
            )
    except (OSError, ValueError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    print(f"\nExtracted {len(modules)} modules to {args.out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
