#!/bin/bash

python -m venv ~/venvs/n64
source ~/venvs/n64

pip install -U "splat64[mips]"
