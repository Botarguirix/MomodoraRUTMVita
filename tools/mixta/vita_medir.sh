#!/bin/bash
# Pasada de medida en la Vita con archivos de prueba en save/ (WSL).
# Uso: bash tools/mixta/vita_medir.sh AGENTE ETIQUETA SEGUNDOS [instalar|no] ARCHIVO_LOCAL:NOMBRE_EN_SAVE ...
#   p. ej. vita_medir.sh ~/wsl-agent-momodora41.sh postA 90 instalar /tmp/tour.txt:tour_pa.txt /tmp/vacio:godmode_pa
# Sube los archivos, (instala el VPK), lanza, pasa del titulo con Cruz, espera, baja el registro y deja los archivos
# renombrados a NOMBRE_off_ETIQUETA para que la siguiente partida normal no los use.
set -u
VA=$1; TAG=$2; T=$3; INST=$4; shift 4
P=/mnt/d/Proyectos/MomodoraVita; W=$P/work/mixta; S=ux0:data/momodora/save
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
for spec in "$@"; do
    ok=0   # justo despues de cerrar la app las primeras subidas a veces fallan: reintentar
    # copia con nombre unico: el agente da por hecha (fase "recover") una subida del mismo archivo a la misma ruta y no escribe
    for n in 1 2 3 4; do TMPF=/tmp/vm_$$_${n}_$(date +%s%N)_${spec#*:}; cp "${spec%%:*}" "$TMPF"
        timeout 120 $VA fs upload --yes --overwrite "$TMPF" "$S/${spec#*:}" > /dev/null 2>&1
        if timeout 120 $VA fs list $S 2>&1 | grep -q "\"name\":\"${spec#*:}\""; then ok=1; break; fi; sleep 5; done
    [ $ok = 1 ] || { echo "FALLO subiendo ${spec#*:}"; exit 1; }
done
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
timeout 120 $VA screen capture --output $W/vita_$TAG.jpg > /dev/null 2>&1
timeout 120 $VA app close MOMO00003 > /dev/null 2>&1; sleep 3
LOG=log_${TAG}_$(date +%H%M%S).log   # nombre nuevo cada vez: fs move no pisa un archivo que ya existe
timeout 120 $VA fs move --yes $S/vsrunner.log $S/$LOG > /dev/null 2>&1
timeout 120 $VA fs download $S/$LOG $W/vita_logs/$LOG > /dev/null 2>&1
for spec in "$@"; do timeout 120 $VA fs move --yes "$S/${spec#*:}" "$S/${spec#*:}_off_${TAG}_$(date +%H%M%S)" > /dev/null 2>&1; done
echo "registro $W/vita_logs/$LOG"
grep -E "\[recorrido\]|\[prueba\]|FALLO|CAIDA" $W/vita_logs/$LOG | cut -c1-400
