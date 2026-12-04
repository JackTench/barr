#!/usr/bin/env python3

import os
from pathlib import Path

print("Configuring build system")

# Always work from the repo's root, wherever this is run from.
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
print(f"Working from {ROOT}")

BASENAME = "beetleadventurerac"
BUILD = Path("build")
CROSS = "mips64-elf-"

LD_SCRIPT = BUILD / f"{BASENAME}.ld"
MAP = BUILD / f"{BASENAME}.map"
UNDEF_SYMS = BUILD / "undefined_syms_auto.txt"
UNDEF_FUNCS = BUILD / "undefined_funcs_auto.txt"

# Make build folder if it does not exist.
if not os.path.exists(BUILD):
    print(f"Created build folder at {ROOT}/{BUILD}")
    os.makedirs(BUILD)
else:
    print(f"Using existing build folder at {ROOT}/{BUILD}")

# Remove makefile to replace with new copy.
Path("build.ninja").unlink(missing_ok=True)

# asm/1050.s -> build/asm/1050.o (matches the paths in the .ld script)
def obj_for(src: Path) -> Path:
    o = BUILD / src.with_suffix(".o")
    print(f"Object lookup for {src} returned {o}")
    return o

# File discovery.
s_files = sorted(Path("asm").rglob("*.s"))
bin_files = sorted(Path("assets").rglob("*.bin"))

# Makefile writer.
lines: list[str] = []
def w(to_write: str):
    if to_write == "":
        print("Writing blank line")
    else:
        print(f"Writing line: {to_write}")
    lines.append(to_write)

# WRITER: Variables.
w(f"cross = {CROSS}")
w("asflags = -EB -march=vr4300 -mabi=32 -G 0 -I include")
w(f"ldflags = -T {UNDEF_SYMS} -T {UNDEF_FUNCS} -T {LD_SCRIPT} -Map {MAP} --no-check-sections")
w("")

# WRITER: Rules.
w("rule as")
w("  command = ${cross}as $asflags -o $out $in")
w("  description = AS $in")
w("")
w("rule bin")
w("  command = ${cross}objcopy -I binary -O elf32-bigmips -B mips $in $out")
w("  description = BIN $in")
w("")
w("rule ld")
w("  command = ${cross}ld $ldflags -o $out")
w("  description = LD $out")
w("")
w("rule objcopy")
w("  command = ${cross}objcopy -O binary $in $out")
w("  description = ROM $out")
w("")
# Add useful helpers to makefile.
# Ninja runs commands from where build.ninja lives.
# This path is relative to the root, not to helpers.
w("rule check")
w("  command = python3 helpers/check_game_dump.py $in")
w("  description = CHECK $in")
w("")
# Re-configure makefile.
w("rule configure")
w("  command = python3 helpers/configure.py")
w("  generator = 1")
w("  description = CONFIGURE")
w("")

# WRITER: Build statements.
objs: list[Path] = []
for s in s_files:
    o = obj_for(s)
    objs.append(o)
    w(f"build {o}: as {s} | include/macro.inc")
for b in bin_files:
    o = obj_for(b)
    objs.append(o)
    w(f"build {o}: bin {b}")
w("")

_ = Path("build.ninja").write_text("\n".join(lines) + "\n")
print("Wrote build.ninja file")
