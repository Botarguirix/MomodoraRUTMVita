#!/bin/bash
# Cuenta instrucciones durante SEGUNDOS en la medida de medir_partida3 y vuelca. Uso: cg_ventana.sh SEGUNDOS
P=$(pgrep callgrind-x86 | head -1); [ -n "$P" ] || { echo SIN_MEDIDA; exit 1; }
callgrind_control -z "$P" >/dev/null
callgrind_control -i on "$P" >/dev/null
sleep "${1:-120}"
callgrind_control -d "$P" >/dev/null
callgrind_control -i off "$P" >/dev/null
ls -t /tmp/cg5 | head -4
