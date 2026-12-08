#!/usr/bin/env bash
# Convertidor: genera en TU PC, desde TU copia de Steam, el VPK y los datos para la PS Vita. No descarga el juego ni lo reparte.
# Uso (MSYS2 UCRT64): bash tools/convertir/convertir.sh ["carpeta del depot de Mac"]      o doble clic en CONVERTIR.bat
# Lo que genera deriva del juego: solo para uso personal.
set -u -o pipefail
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$RAIZ"
SHA=5c61dd3c19ff65908dbba87c54c04c5eb945f311e377588383e760899c09c4c9
SALIDA="$RAIZ/work/para_la_vita"; REG="$RAIZ/work/convertir.log"; mkdir -p "$RAIZ/work"; : > "$REG"
paso() { printf '\n== %s\n' "$1" | tee -a "$REG"; }
falla() { printf '\nNO SE PUDO CONTINUAR: %s\n' "$1" | tee -a "$REG"; printf 'Registro completo: %s\n' "$REG"; exit 1; }
corre() { "$@" >> "$REG" 2>&1 || { tail -25 "$REG"; falla "ha fallado: $1 $2"; }; }
pregunta() { [ -t 0 ] || return 1; local r; read -r -p "$1 " r; printf '%s' "$r"; }

paso "1/6 Herramientas del PC"
export PATH="/ucrt64/bin:$PATH"
FALTAN=()
# vale el Python de MSYS2 o uno de Windows ya instalado
PY=""
for c in /ucrt64/bin/python.exe "$(cygpath -u "${LOCALAPPDATA:-C:/}")"/Programs/Python/Python3*/python.exe /c/Python3*/python.exe "/c/Program Files"/Python3*/python.exe; do
    [ -x "$c" ] && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null && PY="$c" && break
done
[ -n "$PY" ] || FALTAN+=(mingw-w64-ucrt-x86_64-python)
for par in gcc:gcc objdump:binutils cmake:cmake ninja:ninja; do
    [ -x "/ucrt64/bin/${par%%:*}.exe" ] || FALTAN+=("mingw-w64-ucrt-x86_64-${par##*:}")
done
[ -f /ucrt64/include/zlib.h ] || FALTAN+=(mingw-w64-ucrt-x86_64-zlib)
if [ ${#FALTAN[@]} -gt 0 ]; then
    echo "Faltan paquetes de MSYS2: ${FALTAN[*]}"
    case "$(pregunta '¿Los instalo ahora con pacman (descarga de internet)? [s/N]')" in
        s|S) pacman -S --needed --noconfirm "${FALTAN[@]}" || falla "pacman no pudo instalar los paquetes" ;;
        *) falla "instálalos con:  pacman -S --needed ${FALTAN[*]}" ;;
    esac
fi
[ -n "$PY" ] || PY=/ucrt64/bin/python.exe
echo "correcto (Python: $PY)"

paso "2/6 VitaSDK"
[ -n "${VITASDK:-}" ] || VITASDK=/c/vitasdk
VITASDK="$(cygpath -u "$VITASDK")"
[ -x "$VITASDK/bin/arm-vita-eabi-gcc.exe" ] || falla "no está VitaSDK en $VITASDK. Instálalo desde https://vitasdk.org (o define VITASDK)"
LIBS=()
for l in vitaGL vitashark SceShaccCgExt mathneon taihen_stub vorbisfile vorbis ogg z; do [ -f "$VITASDK/arm-vita-eabi/lib/lib$l.a" ] || LIBS+=("$l"); done
[ ${#LIBS[@]} -eq 0 ] || falla "a VitaSDK le faltan librerías: ${LIBS[*]}. Instálalas todas con vdpm (./install-all.sh)"
export VITASDK="$(cygpath -m "$VITASDK")" PATH="$(cygpath -u "$VITASDK")/bin:$PATH"
echo "correcto: $VITASDK"

paso "3/6 Tu copia del juego (versión de Mac de Steam)"
busca() {   # acepta la carpeta del depot, la .app o Contents
    local d; d="$(cygpath -u "${1//\"/}" 2>/dev/null)" || return 1
    for c in "$d" "$d/Contents" "$d/MomodoraRUtM.app/Contents"; do
        [ -f "$c/MacOS/MomodoraRUtM" ] && [ -f "$c/Resources/game.ios" ] && { MAC="$c"; return 0; }
    done; return 1
}
MAC=""
if [ $# -ge 1 ]; then busca "$1" || falla "en '$1' no está MomodoraRUtM.app"
else
    STEAMS=("/c/Program Files (x86)/Steam" "/c/Program Files/Steam" /d/Steam /d/SteamLibrary /e/Steam /e/SteamLibrary)
    for s in "${STEAMS[@]}"; do busca "$s/steamapps/content/app_428550/depot_428553" && break; done
    if [ -z "$MAC" ]; then
        printf '%s\n' "No la encuentro. Para descargarla: pulsa Win+R, escribe  steam://open/console  y en la consola de Steam:" "    download_depot 428550 428553" "Cuando termine, Steam dice en qué carpeta quedó."
        r="$(pregunta 'Arrastra aquí esa carpeta y pulsa Intro:')"; [ -n "$r" ] && busca "$r" || falla "sin la copia de Mac no se puede generar nada"
    fi
fi
echo "encontrada: $MAC"
[ "$(sha256sum "$MAC/MacOS/MomodoraRUtM" | cut -d' ' -f1)" = "$SHA" ] || falla "el ejecutable no es el de la versión admitida (build 7613706, ver README)"
echo "versión correcta"

paso "4/6 Traducir la lógica (varios minutos)"
GEN="$RAIZ/work/mixta/gen"
if [ -f "$GEN/.en_curso" ]; then echo "la vez anterior se cortó: se repite"; rm -rf "$GEN"; fi
if [ -f "$GEN/xl_decl.h" ]; then echo "ya estaba traducida"
else
    mkdir -p "$GEN"; : > "$GEN/.en_curso"
    corre "$PY" tools/mixta/generar_logica.py "$(cygpath -m "$MAC/MacOS/MomodoraRUtM")"
    rm -f "$GEN/.en_curso"; echo "correcto"
fi

paso "5/6 Compilar el VPK (la primera vez, 15 minutos o más)"
corre cmake -S runner -B build/vita -G Ninja -DCMAKE_TOOLCHAIN_FILE="$VITASDK/share/vita.toolchain.cmake"
cmake --build build/vita 2>&1 | tee -a "$REG" | grep --line-buffered -oE '^\[[0-9]+/[0-9]+\]' | tr '\n' '\r'
[ "${PIPESTATUS[0]}" = 0 ] && [ -f build/vita/vsvita.vpk ] || { grep -m5 -i 'error' "$REG"; falla "la compilación falló"; }
echo; echo "correcto"

paso "6/6 Convertir los datos del juego"
corre cmake -S runner -B build/herramientas -G Ninja -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++ -DVS_TOOLS_ONLY=ON
corre cmake --build build/herramientas
D="$SALIDA/data/momodora"; mkdir -p "$D/game"
corre ./build/herramientas/vsconv.exe all "$(cygpath -m "$MAC/Resources/game.ios")" "$(cygpath -m "$MAC/Resources")" "$(cygpath -m "$D")"
corre "$PY" -I tools/mixta/exportar_shaders.py "$(cygpath -m "$MAC/Resources/game.ios")" "$(cygpath -m "$D/vsdata")"
cp "$MAC/MacOS/MomodoraRUtM" "$D/" && cp -r "$MAC/Resources/"{game.ini,language,music,scripts} "$D/game/" || falla "no se pudieron copiar los archivos del juego"
cp build/vita/vsvita.vpk "$SALIDA/momodora.vpk" || falla "no se pudo copiar el VPK"
printf '%s\r\n' "Para tu PS Vita (con VitaShell, por USB o FTP):" "1. Copia la carpeta data a la raíz de ux0: (combinar carpetas)." "2. Copia momodora.vpk a la Vita e instálalo." "3. Abre Momodora RUtM. El primer arranque puede tardar cerca de un minuto." "" "Hace falta ur0:data/libshacccg.suprx y Unsafe homebrew activado." "Solo para uso personal: no compartas el VPK ni los datos." > "$SALIDA/LEEME.txt"

paso "LISTO"
echo "Todo está en: $(cygpath -w "$SALIDA")"
