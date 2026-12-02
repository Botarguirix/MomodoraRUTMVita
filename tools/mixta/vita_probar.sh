#!/bin/bash
# Instala el VPK en la Vita (cerrando antes la app), lo lanza, pasa del titulo a la primera sala con Cruz, espera y saca el registro.
# Uso (WSL): bash tools/mixta/vita_probar.sh [SEGUNDOS_EN_SALA] [instalar|no]
set -u
VA=~/wsl-agent-momodora.sh; P=/mnt/d/Proyectos/MomodoraVita; W=$P/work/mixta
T=${1:-60}; INST=${2:-instalar}
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
if [ "$INST" = instalar ]; then
    N=momovita_$(date +%H%M%S).vpk
    timeout 300 $VA fs upload --yes $P/build/vita/vsvita.vpk ux0:data/momodora/$N > /dev/null 2>&1
    timeout 600 $VA app install --yes ux0:data/momodora/$N > /dev/null 2>&1
    L=$(stat -c %s $P/build/vita/eboot.bin)
    R=$(timeout 120 $VA fs list ux0:app/MOMO00003 2>&1 | tail -1 | grep -o '"name":"eboot.bin"[^}]*' | grep -o '"bytes":"[0-9]*"' | grep -o '[0-9]*')
    echo "eboot local $L instalado $R"; [ "$L" = "$R" ] || { echo "INSTALACION NO APLICADA"; exit 1; }
fi
timeout 120 $VA app launch MOMO00003 > /dev/null 2>&1; sleep 45
for i in $(seq 1 6); do timeout 60 $VA input submit $W/vita_in/cruz.json > /dev/null 2>&1; sleep 4; done
sleep "$T"
timeout 120 $VA screen capture --output $W/vita_ultima.jpg > /dev/null 2>&1
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
LOG=log_$(date +%H%M%S).log
timeout 120 $VA fs move --yes ux0:data/momodora/save/vsrunner.log ux0:data/momodora/save/$LOG > /dev/null 2>&1
timeout 120 $VA fs download ux0:data/momodora/save/$LOG $W/vita_logs/$LOG > /dev/null 2>&1
echo "registro $W/vita_logs/$LOG"
grep -E "yycperfil|\[perf\]" $W/vita_logs/$LOG | tail -6 | cut -c1-420
