#!/bin/bash
# Partida automatica en PC con la logica traducida (ruta mixta). Uso: tools/mixta/partida.sh FRAMES SALIDA_DIR [CAPTURA_CADA]
# Pulsa A (saltar/aceptar) a menudo, anda a la derecha, ataca (S), dispara (D) y rueda (Q); capturas periodicas.
cd "$(dirname "$0")/../.." || exit 1
export PATH=/c/msys64/ucrt64/bin:$PATH
MAC="/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
N=${1:-9000}; OUT=${2:-work/mixta/partida}; CADA=${3:-600}
mkdir -p "$OUT"; rm -f "$OUT"/*.bmp; rm -rf work/mixta/save; mkdir -p work/mixta/save   # partida limpia: sin guardados de pruebas anteriores
ARGS=(--key 1250 13)
for f in 1300 1400 1500 1700 1900 2100; do ARGS+=(--key $f 65); done
for ((f = 2200; f < N; f += 90)); do ARGS+=(--hold $f 65 30); done      # A mantenida: salto alto / pasar dialogo
for ((f = 2400; f < N; f += 400)); do ARGS+=(--hold $f 39 300); done     # derecha
for ((f = 2450; f < N; f += 170)); do ARGS+=(--key $f 83); done          # S: cuerpo a cuerpo
for ((f = 2600; f < N; f += 530)); do ARGS+=(--key $f 68); done          # D: arco
for ((f = 2800; f < N; f += 900)); do ARGS+=(--key $f 81); done          # Q: rodar
for ((f = CADA; f <= N; f += CADA)); do ARGS+=(--shot $f "$OUT/f$(printf %05d $f).bmp"); done
timeout 1800 env $EXTRA build/pc/vsrunner.exe work/mixta/vsdata_full/vsdata "$MAC/Resources" work/mixta/save --yyc "$MAC/MacOS/MomodoraRUtM" \
  --frames "$N" --turbo "${ARGS[@]}" > "$OUT/salida.txt" 2>&1
echo "salida $?"
cp work/mixta/save/vsrunner.log "$OUT/vsrunner.log"
python -I tools/mixta/bmp2png.py "$OUT"/*.bmp && rm -f "$OUT"/*.bmp
grep -E "\[room\]" "$OUT/vsrunner.log"
grep -E "FALLO|CAIDA|falta|sustituto|salto indirecto|aviso|variable integrada no" "$OUT/vsrunner.log" | sed 's/[0-9]\{5,\}/N/g' | sort | uniq -c | sort -rn | head -30
