#!/bin/bash
# Medida a 320x240 (menos dibujo por software). Uso: medir_partida2.sh MINUTOS
T=/mnt/d/Proyectos/MomodoraVita/tools; W=/mnt/d/Proyectos/MomodoraVita/work; M=~/momo
for p in $(pgrep -f "python3 -I $T/piloto"); do kill "$p"; done
for p in $(pgrep callgrind-x86) $(pgrep -x MomodoraRUtM) $(pgrep -x Xvfb); do kill -9 "$p"; done
sleep 1
cd /tmp/stubs && as --32 $T/stubs/vidmodestub_320.s -o vm320.o && \
  ld -m elf_i386 -shared -soname libXxf86vm.so.1 vm320.o /usr/lib/i386-linux-gnu/libc.so.6 -o $M/libXxf86vm.so.1 || exit 1
setsid Xvfb :99 -screen 0 320x240x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
export DISPLAY=:99 LD_LIBRARY_PATH=$M LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=0
OUT=/tmp/cg4; rm -rf $OUT $W/cg4_capturas; mkdir -p $OUT; cd $OUT
setsid timeout -s KILL $(( ${1:-90} * 60 + 60 )) valgrind --tool=callgrind --separate-threads=yes \
  --dump-before=glXSwapBuffers --dump-instr=no --compress-strings=no --compress-pos=no $M/MomodoraRUtM > $OUT.log 2>&1 &
sleep 5
setsid python3 -I $T/piloto2.py :99 $OUT $W/cg4_capturas ${1:-90} > /tmp/piloto2.out 2>&1 &
sleep 3; pgrep callgrind-x86 >/dev/null && echo MEDIDA_EN_MARCHA; pgrep -f "python3 -I $T/piloto2" >/dev/null && echo PILOTO_EN_MARCHA
