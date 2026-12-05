#!/usr/bin/env python3

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Final

from extract_modu import (
    BSS, DATA, R_MIPS_26, R_MIPS_32, R_MIPS_HI16, R_MIPS_LO16, ROM_BASE, ROOT, RODATA,
    SHT_NOBITS, STT_SECTION, TEXT, be32,
)

# ELF section -> RELA "target section" field (bits 31-28). Inverse of TARGET_SECTION.
TARGET_FIELD: Final = {TEXT: 0, RODATA: 1, DATA: 2, BSS: 3}
# ELF section -> RELA "patch section" field (bits 27-26). Inverse of PATCH_SECTION.
PATCH_FIELD: Final = {TEXT: 0, DATA: 1, RODATA: 2}
# ELF relocation type -> RELA type field (bits 25-22). The game only ever uses 5 for R_MIPS_32.
TYPE_FIELD: Final = {R_MIPS_HI16: 0, R_MIPS_LO16: 1, R_MIPS_26: 2, R_MIPS_32: 5}

# Our section numbering, by ELF section name.
SECTION_IDS: Final = {".text": TEXT, ".rodata": RODATA, ".data": DATA, ".bss": BSS}
# The game lists relocations for .text, then .data, then .rodata.
RELOC_ORDER: Final = (".rel.text", ".rel.data", ".rel.rodata")
MDBG_SIZE: Final = 0x20

# CLI arguments (for parser).
class Args(argparse.Namespace):
    # Ignore warnings
    folder: str # pyright: ignore[reportUninitializedInstanceVariable]
    out: str # pyright: ignore[reportUninitializedInstanceVariable]
    check: bool # pyright: ignore[reportUninitializedInstanceVariable]

class Section:
    def __init__(self, elf: bytes, header: int):
        name, self.kind, _, _, offset, self.size, self.link, self.info, _, _ = struct.unpack_from(
            ">10I", elf, header
        )
        self.name_offset: int = name
        self.data: bytes = b"" if self.kind == SHT_NOBITS else elf[offset : offset + self.size]
        self.name: str = ""

# Helper for reading a relocatable ELF's sections by name.
def read_sections(elf: bytes) -> list[Section]:
    if elf[:4] != b"\x7fELF" or elf[4] != 1 or elf[5] != 2:
        raise ValueError("not a 32-bit big endian ELF")
    shoff = be32(elf, 0x20)
    shnum, shstrndx = struct.unpack_from(">HH", elf, 0x30)
    sections = [Section(elf, shoff + i * 40) for i in range(shnum)]
    names = sections[shstrndx].data
    for section in sections:
        end = names.index(b"\0", section.name_offset)
        section.name = names[section.name_offset : end].decode("ascii")
    return sections

# Helper for converting one ELF's relocations into RELA words, in the game's order.
def convert_relocs(sections: list[Section]) -> list[int]:
    by_name = {s.name: s for s in sections}
    symtab = by_name[".symtab"].data

    words: list[int] = []
    for rel_name in RELOC_ORDER:
        rel = by_name.get(rel_name)
        if rel is None:
            continue
        patch = PATCH_FIELD[SECTION_IDS[rel_name.removeprefix(".rel")]]
        for i in range(0, len(rel.data), 8):
            offset, info = struct.unpack_from(">II", rel.data, i)
            sym, kind = info >> 8, info & 0xFF

            # MODU relocations can only point at a section, with the addend stored in place.
            _, _, _, sym_info, _, shndx = struct.unpack_from(">IIIBBH", symtab, sym * 16)
            if sym_info & 0xF != STT_SECTION:
                raise ValueError(f"{rel_name} +0x{offset:X}: relocation against a named symbol")
            target = TARGET_FIELD[SECTION_IDS[sections[shndx].name]]

            words.append(target << 28 | patch << 26 | TYPE_FIELD[kind] << 22 | offset >> 1)
    return words

# Helper for finding the entrytpoint symbol's offset into .text.
def find_entry(sections: list[Section], name: str) -> int | None:
    by_name = {s.name: s for s in sections}
    symtab, strtab = by_name[".symtab"].data, by_name[".strtab"].data
    wanted = f"{name}_entry".encode("ascii") + b"\0"
    for i in range(0, len(symtab), 16):
        st_name, value = struct.unpack_from(">II", symtab, i)
        if strtab[st_name : st_name + len(wanted)] == wanted:
            return value
    return None

# Helper for writing one IFF chunk: tag, big-endian length, then data.
def chunk(tag: bytes, data: bytes) -> bytes:
    return tag + struct.pack(">I", len(data)) + data

# Helper for packing one extracted module (.o + .json) back into MODU FORM.
def pack(obj: Path) -> tuple[bytes, dict[str, str | int]]:
    info: dict[str, str | int] = json.loads(obj.with_suffix(".json").read_text())
    name = str(info["name"])
    sections = read_sections(obj.read_bytes())
    by_name = {s.name: s for s in sections}

    text, rodata, data = (by_name[n].data if n in by_name else b"" for n in (".text", ".rodata", ".data"))
    bss_size = by_name[".bss"].size if ".bss" in by_name else 0
    relocs = convert_relocs(sections)
    entry = find_entry(sections, name)
    if entry is None:
        entry = int(info["entry"])

    comm = struct.pack(
        ">7I4sII",
        int(info["prefix"]), entry, len(text), len(rodata), len(data), bss_size, len(relocs),
        str(info["id"]).encode("ascii"), int(str(info["unknown_20"]), 16), 0,
    )
    mdbg = f"{name}.o".encode("ascii").ljust(MDBG_SIZE, b"\0")
    rela = b"".join(struct.pack(">I", w) for w in relocs)
    rela += b"\0"  * (-len(rela) % 8)

    body = b"MODU" + b"".join((
        chunk(b"PAD ", b"\0" * 4),
        chunk(b"COMM", comm),
        chunk(b"CODE", text + rodata + data),
        chunk(b"MDBG", mdbg),
        chunk(b"RELA", rela),
    ))
    return chunk(b"FORM", body), info

def main() -> int:
    parser = argparse.ArgumentParser(description="Pack extracted modules (.o + .json) back into MODU FORMs.")
    _ = parser.add_argument("folder", nargs="?", default=str(ROOT / "assets" / "modules"), help="extracted modules")
    _ = parser.add_argument("-o", "--out", default=str(ROOT / "build" / "modules"), help="output folder")
    _ = parser.add_argument("--check", action="store_true", help="compare against assets/237D0.bin")
    args = parser.parse_args(namespace=Args())

    try:
        objects = sorted(Path(args.folder).glob("*.o"))
        if not objects:
            raise ValueError(f"no .o files in {args.folder}")
        blob = (ROOT / "assets" / "237D0.bin").read_bytes() if args.check else b""
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)

        mismatches = 0
        for obj in objects:
            packed, info = pack(obj)
            _ = (out / f"{obj.stem}.modu").write_bytes(packed)
            if not args.check:
                print(f"PACK {obj.stem}.modu: 0x{len(packed):X} bytes")
                continue
            start = int(str(info["rom"]), 16) - ROM_BASE
            if blob[start : start + len(packed)] == packed:
                print(f"OK: {obj.stem}")
            else:
                print(f"MISMATCH: {obj.stem} (ROM {info['rom']})")
                mismatches += 1
    except (OSError, ValueError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    if args.check:
        print(f"\n{len(objects) - mismatches}/{len(objects)} modules match")

    return 1 if mismatches else 0

if __name__ == "__main__":
    sys.exit(main())
