# Momodora: Reverie Under the Moonlight PSVITA

**ULTRA IA VIBECODED!**

RDEIN,BOMBSERVICE y PLAYISM, Gracias por Tanto! Perdón por tan POCO!

[Español](#español) · [English](#english)

## Español

Port nativo para PS Vita de *Momodora: Reverie Under the Moonlight* (GameMaker Studio 1.4). No es un emulador: usa un runner
propio (el de [ValdisStoryVita](https://github.com/Botarguirix/ValdisStoryVita)) y la lógica del juego se obtiene en el PC de cada
usuario a partir de **su propia copia** de Steam ("ruta mixta": ver [docs/RUTA_MIXTA.md](docs/RUTA_MIXTA.md)).

**Versión 1.0.1** · Title ID `MOMO00003` · Estado: en desarrollo. Arranca y se juega en la Vita; la mayoría de las
salas va a 60 fps (medido a 444 MHz); las más cargadas bajan de ahí. Los releases son solo de código: no llevan VPK.

### 🤖 Proyecto 100 % "vibecoded"

Todo (código, herramientas, pruebas y documentación) lo ha escrito una IA. El usuario dirige, prueba en una PS Vita real y da
feedback. Puede haber errores que nadie ha revisado a mano.

| Modelo de IA | Uso |
|---|---|
| **Claude Opus 5.5** (Anthropic) | Modelo principal: diseño, traductor, runner, depuración en la Vita, documentación |
| **Claude Sonnet 5.5** (Anthropic) | Rendimiento del último jefe, MENU MODS, fuentes y convertidor |
| **Claude Haiku 5.5** (Anthropic) | Subagentes / tareas concretas |

Herramienta: Claude Code.

### ⚠️ Aviso legal

- **Este proyecto NO apoya, promueve ni facilita la piratería.** Hace falta tu **propia copia legal** del juego en Steam. No hay
  enlaces a copias no autorizadas; no pidas ni compartas archivos del juego.
- Este repositorio **no incluye el juego**: ni código, gráficos, música, textos ni ejecutable. Tampoco la lógica traducida ni los
  atajos que reescriben eventos del juego (`runner/src/atajos_juego.inc`): eso se genera en local y es **solo para uso personal**.
- *Momodora* es propiedad de su autor (rdein / Bombservice) y su editora. Proyecto de fans sin ánimo de lucro, sin relación con
  ellos, con Steam ni con Sony.

### Instalación

No hay VPK para descargar: lleva código derivado del juego, así que **cada uno genera el suyo en su PC** con su copia de Steam.
La primera vez se tarda una hora o más, casi todo en descargas y compilación. Si descargas el zip no necesitas `git`.

#### Forma rápida: el convertidor

1. Instala lo del punto 1 y descarga la copia de Mac del punto 2.
2. En la [última versión](https://github.com/Botarguirix/MomodoraRUTMVita/releases/latest), baja **Source code (zip)** y haz **Extraer todo**. El archivo `CONVERTIR.bat` está dentro de la
   carpeta extraída (no aparece suelto en la lista de la página; no lo abras desde dentro del zip).
3. Doble clic en **`CONVERTIR.bat`**. Comprueba lo que falta, busca tu copia, verifica la versión, traduce, compila y convierte
   los datos. La primera vez tarda bastante.
4. Sigue el punto 5 con lo que queda en `work/para_la_vita/`: `momodora.vpk`, la carpeta `data` y un `LEEME.txt`.

No descarga el juego ni envía nada; si faltan paquetes de MSYS2, pregunta antes de instalarlos. Los puntos 3 y 4 son lo mismo
hecho a mano. Lo generado es **solo para uso personal**.

⚠️ Probado en un clon del repositorio, en un PC que ya tenía las herramientas. El VPK así generado **todavía no se ha probado en
la Vita** y, al no llevar los atajos, irá más lento en salas cargadas y jefes.

#### 1. Qué necesitas

| Dónde | Qué |
|---|---|
| PS Vita | HENkaku o h-encore, VitaShell y «Unsafe homebrew» activado en Ajustes HENkaku; unos 120 MB libres en `ux0:` |
| PS Vita | `ur0:data/libshacccg.suprx` (compilador de shaders), extraído en la propia consola con **ShaRKBR33D**. Sin él no arranca |
| PS Vita (recomendado) | PSVshell a 444 MHz y los plugins DMR (memoria extra) y CapUnlocker: es como se prueba. Sin ellos no está probado |
| PC | Windows con [MSYS2](https://www.msys2.org) (terminal **UCRT64**) y [VitaSDK](https://vitasdk.org) con todos sus paquetes (`vdpm`, `./install-all.sh`) |
| Steam | El juego comprado en tu cuenta |

Todos los comandos van en la terminal **MSYS2 UCRT64**. Paquetes:

```bash
pacman -S --needed git mingw-w64-ucrt-x86_64-{gcc,binutils,cmake,ninja,python,zlib}
export VITASDK=/c/vitasdk PATH=/c/vitasdk/bin:$PATH    # la carpeta donde tengas VitaSDK
```

#### 2. Descargar la versión de Mac desde tu Steam

Hace falta aunque uses Windows: de su ejecutable sale la lógica. Abre `steam://open/console` (Win + R) y escribe en la consola de Steam:

```
download_depot 428550 428553
```

Queda en `<carpeta de Steam>/steamapps/content/app_428550/depot_428553/`. Comprueba que es la versión correcta:

```bash
MAC="/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
sha256sum "$MAC/MacOS/MomodoraRUtM"    # 5c61dd3c19ff65908dbba87c54c04c5eb945f311e377588383e760899c09c4c9
```

| Juego | App ID | Build | Archivo usado |
|---|---|---|---|
| Momodora: Reverie Under the Moonlight (Steam) | 428550 | 7613706 | `MomodoraRUtM` (depot de Mac 428553, 22 488 976 bytes) |

#### 3. Generar la lógica y compilar el VPK

```bash
git clone https://github.com/Botarguirix/MomodoraRUTMVita.git && cd MomodoraRUTMVita
python tools/mixta/generar_logica.py "$MAC/MacOS/MomodoraRUtM"
cmake -S runner -B build/vita -G Ninja -DCMAKE_TOOLCHAIN_FILE="$(cygpath -m "$VITASDK")/share/vita.toolchain.cmake"
cmake --build build/vita
```

La última orden tarda unos 15 minutos o más. El resultado es `build/vita/vsvita.vpk`.

#### 4. Convertir los datos del juego

```bash
cmake -S runner -B build/herramientas -G Ninja -DVS_TOOLS_ONLY=ON && cmake --build build/herramientas
D=work/para_la_vita/data/momodora; mkdir -p $D/game
./build/herramientas/vsconv.exe all "$MAC/Resources/game.ios" "$MAC/Resources" $D
python tools/mixta/exportar_shaders.py "$MAC/Resources/game.ios" $D/vsdata
cp "$MAC/MacOS/MomodoraRUtM" $D/
cp -r "$MAC/Resources/"{game.ini,language,music,scripts} $D/game/
```

#### 5. Pasarlo a la Vita

1. Conecta la Vita con VitaShell (SELECT: USB o FTP).
2. Copia la carpeta `work/para_la_vita/data` a la raíz de `ux0:` (combinar carpetas).
3. Copia `build/vita/vsvita.vpk` a la Vita e instálalo desde VitaShell.
4. Abre **Momodora RUtM**. El arranque puede tardar cerca de un minuto.

Tiene que quedar así:

```
ux0:data/momodora/MomodoraRUtM
ux0:data/momodora/vsdata/   game.vsd, paths.bin, vdx4.ok, shaders/, snd/, tex/
ux0:data/momodora/game/     game.ini, language/, music/, scripts/
ux0:data/momodora/save/     partidas y registro (se crea sola)
```

**Actualizar:** `git pull`, repite `cmake --build build/vita` e instala el VPK encima. Las partidas están en
`ux0:data/momodora/save/` y no se tocan; aun así, haz una copia antes.

| Problema | Solución |
|---|---|
| «No se encuentran los datos de Momodora» | Falta `ux0:data/momodora/vsdata/` (pasos 4 y 5) |
| «Falta el ejecutable de Mac» | Falta `ux0:data/momodora/MomodoraRUtM` |
| Se cierra al abrir o la pantalla queda negra | Revisa `ur0:data/libshacccg.suprx` y «Unsafe homebrew» |
| Los textos salen en blanco | Falta `ux0:data/momodora/game/language/` |

**Diferencia con las medidas de este README:** los fps se miden con atajos nativos que reescriben eventos del juego
(`runner/src/atajos_juego.inc`). Son código derivado y no se publican. Sin ellos el juego compila igual, pero irá más lento en las
salas cargadas.

### Controles

| Botón | Mando | Mando (alt.) |
|---|---|---|
| Cruz / Cuadrado | Saltar / golpear | Saltar / golpear |
| L / R | Esquivar / arco | Esquivar / cambiar de objeto |
| Triángulo / Círculo | Usar objeto / cambiar de objeto | Usar objeto / arco |
| SELECT / START | Mapa / menú | Mapa / menú |

Saltar, golpear, arco, esquivar, usar objeto y cambiar de objeto se pueden poner en el botón que quieras: △ en la pantalla de
controles, o *Settings → Customize keys*. Los carteles del juego muestran el botón elegido.

**Logros:** los 9 del juego, guardados en la consola (`save/logros.ini`). Se ven en el menú de pausa, en la pestaña del trofeo. Iconos de Steam, opcional:
`python tools/logros_iconos.py` antes de copiar los datos.

**MENU MODS** (SELECT + L + R, pausa el juego): mostrar rendimiento, barreras de jefe, orbes de jefe, hojas al golpear, fuente y
tamaño del texto. No tiene trucos ni da ventajas. Fuentes: la original, 4 del sistema de la Vita y 15 libres que van en el VPK;
puedes añadir tus `.ttf` (hasta 2 MB) en `ux0:data/momodora/fuentes/`. Algunas se leen mal en tamaño pequeño.

### Créditos

- *Momodora: Reverie Under the Moonlight*: rdein / Bombservice.
- [VitaSDK](https://vitasdk.org), [vitaGL](https://github.com/Rinnegatamante/vitaGL) (Rinnegatamante) y sus librerías.
- Runner base: [ValdisStoryVita](https://github.com/Botarguirix/ValdisStoryVita).
- 15 fuentes con licencia SIL OFL 1.1: autores y texto en [LICENCIAS_OFL.txt](runner/vita/fuentes/LICENCIAS_OFL.txt).
- [stb](https://github.com/nothings/stb) (Sean Barrett).

### Documentación

[ROADMAP](docs/ROADMAP.md) · [Ruta mixta](docs/RUTA_MIXTA.md) · [Huella M4 frente al original](docs/M4_HUELLA.md) ·
[Viabilidad](docs/VIABILIDAD.md)

## English

Native PS Vita port of *Momodora: Reverie Under the Moonlight* (GameMaker Studio 1.4). Not an emulator: it uses a custom runner
(from ValdisStoryVita), and the game logic is generated on each user's PC from **their own Steam copy**.

**Version 1.0.1** · Title ID `MOMO00003` · Status: in development. Releases are source code only (no VPK).

**100 % vibecoded:** everything was written by AI (**Claude Opus 5.5** as the main model, **Claude Sonnet 5.5** for the latest work, **Claude Haiku 5.5** for sub-agents, via
Claude Code); the user directs and tests on real hardware.

**Legal:** this project does not support piracy. You need your own legal Steam copy (App ID 428550, build 7613706, Mac depot
file SHA-256 above). This repository contains no game files, no translated game code and no rewritten game events; those are
generated locally for personal use only. Fan project, not affiliated with the developer, publisher, Steam or Sony.

### Installation

There is no VPK to download: it contains code derived from the game, so **you build your own** from your Steam copy.

**Quick way:** install the tools (step 1) and download your Mac depot (step 3), then get **Source code (zip)** from the
[latest release](https://github.com/Botarguirix/MomodoraRUTMVita/releases/latest), extract it and double-click `CONVERTIR.bat` inside the extracted folder (messages are in Spanish). It checks
the tools, finds and verifies the depot, translates, builds and converts; everything ends up in `work/para_la_vita/`. For personal
use only. The resulting build has not been tested on hardware yet and, without the private shortcuts, runs slower in busy rooms.

1. **Vita:** HENkaku/h-encore, VitaShell, "Unsafe homebrew" enabled, ~120 MB free on `ux0:`, and `ur0:data/libshacccg.suprx`
   (extract it on the console with ShaRKBR33D). Recommended: PSVshell at 444 MHz, DMR and CapUnlocker (untested without them).
2. **PC:** Windows, MSYS2 (UCRT64 terminal) and VitaSDK with all its packages (`vdpm`, `./install-all.sh`).
3. **Game:** open `steam://open/console` and run `download_depot 428550 428553` (the Mac version, needed even on Windows).
4. In the MSYS2 UCRT64 terminal:

```bash
pacman -S --needed git mingw-w64-ucrt-x86_64-{gcc,binutils,cmake,ninja,python,zlib}
export VITASDK=/c/vitasdk PATH=/c/vitasdk/bin:$PATH
MAC="/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
git clone https://github.com/Botarguirix/MomodoraRUTMVita.git && cd MomodoraRUTMVita
# game logic + VPK (about 15 minutes or more) -> build/vita/vsvita.vpk
python tools/mixta/generar_logica.py "$MAC/MacOS/MomodoraRUtM"
cmake -S runner -B build/vita -G Ninja -DCMAKE_TOOLCHAIN_FILE="$(cygpath -m "$VITASDK")/share/vita.toolchain.cmake"
cmake --build build/vita
# game data -> work/para_la_vita/data
cmake -S runner -B build/herramientas -G Ninja -DVS_TOOLS_ONLY=ON && cmake --build build/herramientas
D=work/para_la_vita/data/momodora; mkdir -p $D/game
./build/herramientas/vsconv.exe all "$MAC/Resources/game.ios" "$MAC/Resources" $D
python tools/mixta/exportar_shaders.py "$MAC/Resources/game.ios" $D/vsdata
cp "$MAC/MacOS/MomodoraRUtM" $D/
cp -r "$MAC/Resources/"{game.ini,language,music,scripts} $D/game/
```

5. With VitaShell, copy `work/para_la_vita/data` to the root of `ux0:` (merge folders), then install `vsvita.vpk`.

The frame rates quoted here use native shortcuts that rewrite game events; those are derived code and are not published, so your
build will be slower in busy rooms.

**MODS menu** (SELECT + L + R): performance overlay, boss barriers, boss orbs, leaves on hit, font and text size. No cheats.
It bundles 15 SIL OFL 1.1 fonts ([licences](runner/vita/fuentes/LICENCIAS_OFL.txt)); you can add your own `.ttf` files in
`ux0:data/momodora/fuentes/`.
