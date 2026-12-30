#!/bin/bash
# Uso: run-shots.sh  (PY = python com PyQt6)
cd "$(dirname "$0")"; mkdir -p out; PY=${PY:-python3}
QT_QPA_PLATFORM=offscreen $PY shots.py out/dark dark pt 960 860 nv 2>&1 | grep -v "propagateSize\|XDG"
QT_QPA_PLATFORM=offscreen $PY shots.py out/light light pt 960 860 2>&1 | grep -v "propagateSize\|XDG"
QT_QPA_PLATFORM=offscreen $PY shots.py out/small dark de 760 560 nv 2>&1 | grep -v "propagateSize\|XDG"
