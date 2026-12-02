#!/bin/bash
# Sube un archivo a save/ de la Vita sin el fallo "stale" de vita-agent: a un nombre remoto nuevo y luego se renombra.
# Uso (WSL): vita_subir.sh ARCHIVO_LOCAL NOMBRE_EN_SAVE
VA=~/wsl-agent-momodora.sh; T=$(date +%H%M%S%N | cut -c1-10); F=$(realpath "$1")
timeout 120 $VA fs upload --yes "$F" ux0:data/momodora/save/subida_$T.tmp 2>&1 | grep -q '"complete":true' || { echo "subida fallida: $1"; exit 1; }
timeout 60 $VA fs move --yes ux0:data/momodora/save/$2 ux0:data/momodora/save/${2}_old_$T > /dev/null 2>&1
timeout 60 $VA fs move --yes ux0:data/momodora/save/subida_$T.tmp ux0:data/momodora/save/$2 2>&1 | grep -q '"code":0' && echo "subido $2" || echo "no se pudo renombrar a $2"
