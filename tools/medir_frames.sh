#!/bin/bash
# Mide instrucciones por frame de la build de Linux bajo callgrind (WSL + Xvfb). Uso: medir_frames.sh SEGUNDOS DIR_SALIDA
M=~/momo
SECS=${1:-900}; OUT=${2:-/tmp/cg2}
export DISPLAY=:99 LD_LIBRARY_PATH=$M LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=0
pgrep -x Xvfb >/dev/null || (setsid Xvfb :99 -screen 0 1280x720x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &)
for p in $(pgrep callgrind-x86) $(pgrep -x MomodoraRUtM); do kill -9 "$p"; done
sleep 1
rm -rf "$OUT"; mkdir -p "$OUT"; cd "$OUT" || exit 1
setsid timeout -s KILL "$SECS" valgrind --tool=callgrind --separate-threads=yes --dump-before=glXSwapBuffers \
  --dump-instr=no --compress-strings=no --compress-pos=no "$M/MomodoraRUtM" > "$OUT.log" 2>&1 &
sleep 3
pgrep callgrind-x86 >/dev/null && echo EN_MARCHA || { echo NO_ARRANCO; tail -5 "$OUT.log"; }
