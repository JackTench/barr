#!/usr/bin/env python3

import os
from pathlib import Path

# Always work from the repo's root, wherever this is run from.
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

BUILD = Path("build")

# Make build folder if it does not exist.
if not os.path.exists(BUILD):
    os.makedirs(BUILD)

# asm/1050.s -> build/asm/1050.o (matches the paths in the .ld script)
def obj_for(src: Path) -> Path:
    return BUILD / src.with_suffix(".0")

# File discovery.
s_files = sorted(Path("asm").rglob("*.s"))
bin_files = sorted(Path("assets").rglob("*.bin"))

# Makefile writer.
lines: list[str] = []
w = lines.append

_ = Path("build.ninja").write_text("\n".join(lines) + "\n")
print("Wrote build.ninja file")
