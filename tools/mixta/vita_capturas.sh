#!/bin/bash
# Instala, lanza, pasa del titulo con Cruz y hace una captura cada CADA segundos durante SEGUNDOS. Uso (WSL): vita_capturas.sh SEGUNDOS CADA [instalar|no]
VA=${VA:-~/wsl-agent-momodora.sh}; P=/mnt/d/Proyectos/MomodoraVita; W=$P/work/mixta; T=${1:-120}; C=${2:-15}
D=$W/capturas_$(date +%H%M%S); mkdir -p $D
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
if [ "${3:-instalar}" = instalar ]; then
  N=momovita_$(date +%H%M%S).vpk; timeout 300 $VA fs upload --yes $P/build/vita/vsvita.vpk ux0:data/momodora/$N > /dev/null 2>&1
  timeout 600 $VA app install --yes ux0:data/momodora/$N > /dev/null 2>&1
fi
timeout 120 $VA app launch MOMO00003 > /dev/null 2>&1; sleep 45
for i in $(seq 1 6); do timeout 60 $VA input submit $W/vita_in/cruz.json > /dev/null 2>&1; sleep 4; done
for ((s = 0; s < T; s += C)); do sleep $C; timeout 60 $VA screen capture --output $D/c$(printf %04d $s).jpg > /dev/null 2>&1; done
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
LOG=log_$(date +%H%M%S).log
timeout 120 $VA fs move --yes ux0:data/momodora/save/vsrunner.log ux0:data/momodora/save/$LOG > /dev/null 2>&1
timeout 120 $VA fs download ux0:data/momodora/save/$LOG $W/vita_logs/$LOG > /dev/null 2>&1
echo "capturas $D registro $W/vita_logs/$LOG"
