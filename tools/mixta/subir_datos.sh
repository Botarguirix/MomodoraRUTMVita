#!/bin/bash
# Sube a la Vita (agente, WSL) lo que necesita Momodora en ux0:data/momodora/: vsdata (game.vsd, tex, snd, shaders),
# la musica (game/music/*.oggx) y el ejecutable de Mac (logica YYC: de el se leen sus datos). Solo uso personal.
# Uso (en WSL): bash tools/mixta/subir_datos.sh [solo_exe]
set -u
P=/mnt/d/Proyectos/MomodoraVita
MAC="/mnt/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
VA=${VA:-~/wsl-agent-momodora.sh}   # otra Vita: VA=~/wsl-agent-valdis.sh
R=ux0:data/momodora
mk() { timeout 120 "$VA" fs mkdir --yes "$1" > /dev/null 2>&1; }
up() {   # origen destino
    for t in 1 2 3; do
        if timeout 600 "$VA" fs upload --yes --overwrite --skip-hash "$1" "$2" > /tmp/up.log 2>&1; then echo "ok $2"; return 0; fi
        echo "reintento $t: $2"; sleep 2
    done
    echo "FALLO $2"; tail -3 /tmp/up.log; return 1
}
for d in "$R" "$R/save" "$R/vsdata" "$R/vsdata/tex" "$R/vsdata/snd" "$R/vsdata/shaders" "$R/game" "$R/game/music" "$R/game/language"; do mk "$d"; done
up "$MAC/MacOS/MomodoraRUtM" "$R/MomodoraRUtM"
[ "${1:-}" = solo_exe ] && exit 0
V=$P/work/mixta/vsdata_full/vsdata
up "$V/game.vsd" "$R/vsdata/game.vsd"
[ -f "$V/paths.bin" ] && up "$V/paths.bin" "$R/vsdata/paths.bin"   # paths (Edea); tools/mixta/exportar_paths.py
[ -f "$V/vdx4.ok" ] && up "$V/vdx4.ok" "$R/vsdata/vdx4.ok"
for f in "$V"/shaders/*; do up "$f" "$R/vsdata/shaders/$(basename "$f")"; done
for f in "$V"/tex/*; do up "$f" "$R/vsdata/tex/$(basename "$f")"; done
for d in "$MAC"/Resources/language/*; do l=$(basename "$d"); mk "$R/game/language/$l"; up "$d/sentences.msf" "$R/game/language/$l/sentences.msf"; done   # textos del juego: sin ellos todo sale en blanco
up "$MAC/Resources/game.ini" "$R/game/game.ini"
for f in "$MAC"/Resources/music/*; do up "$f" "$R/game/music/$(basename "$f")"; done
for f in "$V"/snd/*; do up "$f" "$R/vsdata/snd/$(basename "$f")"; done
echo SUBIDA_TERMINADA
