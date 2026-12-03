#!/bin/bash
# M4: nuestro runner (PC) siguiendo work/m4/guion.txt; huella de oPlayer por frame. Uso: tools/m4/huella_runner.sh FRAMES SALIDA_DIR [CAPTURA_CADA]
cd "$(dirname "$0")/../.." || exit 1
export PATH=/c/msys64/ucrt64/bin:$PATH
MAC="/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
N=${1:-6000}; OUT=${2:-work/m4/runner}; CADA=${3:-300}
mkdir -p "$OUT"; rm -f "$OUT"/*.bmp "$OUT"/*.png; rm -rf work/m4/save; mkdir -p work/m4/save   # partida limpia
[ -n "$M4_SAVES" ] && cp "$M4_SAVES"/* work/m4/save/   # o las partidas dadas (slot*.sav, config.ini)
ARGS=(); for ((f = CADA; f <= N; f += CADA)); do ARGS+=(--shot $f "$OUT/f$(printf %05d $f).bmp"); done
VS_GUION=${M4_GUION:-work/m4/guion.txt} YYC_HUELLA=gml_Object_oPlayer_Step_1 timeout 1800 build/pc/vsrunner.exe work/mixta/vsdata_full/vsdata "$MAC/Resources" work/m4/save \
  --yyc "$MAC/MacOS/MomodoraRUtM" --frames "$N" --turbo "${ARGS[@]}" > "$OUT/salida.txt" 2>&1
echo "salida $?"
cp work/m4/save/vsrunner.log "$OUT/vsrunner.log"
grep "\[huella\]" "$OUT/vsrunner.log" | sed 's/^.*\[huella\] //' > "$OUT/huella.txt"
grep "\[vars\]" "$OUT/vsrunner.log" | sed 's/^.*\[vars\] //' > "$OUT/vars.txt"
python -I tools/mixta/bmp2png.py "$OUT"/*.bmp && rm -f "$OUT"/*.bmp
grep -E "\[room\]|\[guion\]" "$OUT/vsrunner.log"; wc -l < "$OUT/huella.txt"
