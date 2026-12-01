#!/bin/bash
# Rendu final de l'épisode 1 (séquentiel, reprise automatique : les images existantes sont sautées)
cd "$(dirname "$0")"
PY=${BLENDER_PY:-/tmp/bpyenv/venv/bin/python}
for sc in ${SCENES:-SC01 SC02 SC03 SC04 SC05 SC06}; do
  $PY render_ep01.py --scene $sc --res ${RES:-67} --samples ${SAMPLES:-4} 2>&1 | grep --line-buffered -E "^\[frame\]|^\[done\]|Error|Traceback"
done
echo "[ALL DONE]"
