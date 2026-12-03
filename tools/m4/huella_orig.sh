#!/bin/bash
# M4 (WSL): lanza Xvfb y el Momodora original de Linux bajo tools/m4/huella_orig.py. Uso: huella_orig.sh FRAMES [CAPTURA_CADA]
# La partida guardada del original (~/.config/MomodoraRUtM) se aparta a ~/.config/MomodoraRUtM.m4_aparte_FECHA (no se borra).
# M4_GUION=ruta (WSL) cambia el guion; M4_SAVES=carpeta (WSL) con slot*.sav/config.ini: se parte de esas partidas.
T=/mnt/d/Proyectos/MomodoraVita/tools; W=/mnt/d/Proyectos/MomodoraVita/work; M=~/momo
for p in $(pgrep -x MomodoraRUtM) $(pgrep -x Xvfb); do kill -9 "$p"; done; sleep 1
[ -d ~/.config/MomodoraRUtM ] && mv ~/.config/MomodoraRUtM ~/.config/MomodoraRUtM.m4_aparte_$(date +%Y%m%d_%H%M%S)
[ -n "$M4_SAVES" ] && { mkdir -p ~/.config/MomodoraRUtM; cp "$M4_SAVES"/* ~/.config/MomodoraRUtM/; }
mkdir -p /tmp/stubs; cd /tmp/stubs && as --32 $T/stubs/vidmodestub_320.s -o vm320.o && \
  ld -m elf_i386 -shared -soname libXxf86vm.so.1 vm320.o /usr/lib/i386-linux-gnu/libc.so.6 -o $M/libXxf86vm.so.1 || exit 1
setsid Xvfb :99 -screen 0 320x240x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
export DISPLAY=:99 LD_LIBRARY_PATH=$M LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=0 ALSOFT_DRIVERS=wave ALSOFT_CONF=$T/alsoft_medida.conf
OUT=${M4_OUT:-$W/m4/orig}; rm -rf $OUT; mkdir -p $OUT
timeout 3600 python3 -I $T/m4/huella_orig.py $M/MomodoraRUtM $W/linux_gml.tsv ${M4_GUION:-$W/m4/guion.txt} $OUT ${1:-6000} ${2:-500}
echo "salida $?"; cat $OUT/trazador.log | tail -20; wc -l < $OUT/huella.txt
for p in $(pgrep -x Xvfb); do kill -9 "$p"; done
