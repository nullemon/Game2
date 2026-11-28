#!/bin/bash
# Render all concept finals (idle + action) at 768 px, then in-game tests and the sheet.
cd "$(dirname "$0")"
PY=/tmp/claude-0/bvenv/bin/python
mkdir -p /tmp/claude-0/concepts/raw
for c in ${@:-c1_lumen c2_dandelion c3_lantern c4_pebble c5_jelly c6_acorn}; do
  for p in idle action; do
    $PY $c.py $p final 2>&1 | grep -E "Traceback|Error|->" 
  done
done
for f in /tmp/claude-0/concepts/[1-6]_*[a-z].png; do
  case "$f" in *_action.png|*_ingame.png) continue;; esac
  $PY ingame.py "$f" "${f%.png}_ingame.png"
done
$PY sheet.py
