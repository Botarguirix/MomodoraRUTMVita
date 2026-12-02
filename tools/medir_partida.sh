#!/bin/bash
# Medida larga: callgrind + piloto que entra en una partida. Uso: medir_partida.sh SEGUNDOS
T=/mnt/d/Proyectos/MomodoraVita/tools; W=/mnt/d/Proyectos/MomodoraVita/work
bash $T/medir_frames.sh ${1:-3600} /tmp/cg3
rm -f /tmp/piloto.log
setsid python3 -I $T/piloto.py :99 $W/firmas.json /tmp/cg3 /tmp/piloto.log 300 > /tmp/piloto.out 2>&1 &
sleep 2; cat /tmp/piloto.log
