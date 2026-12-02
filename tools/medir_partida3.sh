#!/bin/bash
# Como medir_partida2, pero callgrind arranca SIN contar (--instr-atstart=no): carga, logo y menus van mucho mas rapido.
# Cuando una captura muestre la partida, contar con tools/cg_ventana.sh SEGUNDOS (activa, espera, vuelca, desactiva).
# Uso: medir_partida3.sh MINUTOS   (volcados en /tmp/cg5, capturas en work/cg5_capturas/tSSSSS.png)
T=/mnt/d/Proyectos/MomodoraVita/tools; W=/mnt/d/Proyectos/MomodoraVita/work; M=~/momo
for p in $(pgrep -f "python3 -I $T/piloto"); do kill "$p"; done
for p in $(pgrep callgrind-x86) $(pgrep -x MomodoraRUtM) $(pgrep -x Xvfb); do kill -9 "$p"; done
sleep 1
mkdir -p /tmp/stubs; cd /tmp/stubs && as --32 $T/stubs/vidmodestub_320.s -o vm320.o && \
  ld -m elf_i386 -shared -soname libXxf86vm.so.1 vm320.o /usr/lib/i386-linux-gnu/libc.so.6 -o $M/libXxf86vm.so.1 || exit 1
setsid Xvfb :99 -screen 0 320x240x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
export DISPLAY=:99 LD_LIBRARY_PATH=$M LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=0 ALSOFT_DRIVERS=wave ALSOFT_CONF=$T/alsoft_medida.conf
OUT=/tmp/cg5; rm -rf $OUT $W/cg5_capturas; mkdir -p $OUT; cd $OUT
setsid timeout -s KILL $(( ${1:-90} * 60 + 60 )) valgrind --tool=callgrind --separate-threads=yes --instr-atstart=no \
  --dump-instr=no --compress-strings=no --compress-pos=no $M/MomodoraRUtM > $OUT.log 2>&1 &
sleep 5
setsid python3 -I $T/piloto3.py :99 $W/cg5_capturas ${1:-90} > /tmp/piloto3.out 2>&1 &
sleep 3; pgrep callgrind-x86 >/dev/null && echo MEDIDA_EN_MARCHA; pgrep -f "python3 -I $T/piloto3" >/dev/null && echo PILOTO_EN_MARCHA
