# Instalación manual (sin CONVERTIR.bat) · Manual install

Es lo mismo que hace `CONVERTIR.bat`, paso a paso. Todos los comandos van en la terminal **MSYS2 UCRT64**.
This is what `CONVERTIR.bat` does, step by step. Run everything in the **MSYS2 UCRT64** terminal.

## 1. Herramientas / Tools

```bash
pacman -S --needed git mingw-w64-ucrt-x86_64-{gcc,binutils,cmake,ninja,python,zlib}
export VITASDK=/c/vitasdk PATH=/c/vitasdk/bin:$PATH    # tu carpeta de VitaSDK / your VitaSDK folder
```

## 2. Versión de Mac desde Steam / Mac depot from Steam

Abre `steam://open/console` (Win + R) y escribe / open it and run:

```
download_depot 428550 428553
```

Comprueba que es la versión correcta / check it is the right build:

```bash
MAC="/c/Program Files (x86)/Steam/steamapps/content/app_428550/depot_428553/MomodoraRUtM.app/Contents"
sha256sum "$MAC/MacOS/MomodoraRUtM"    # 5c61dd3c19ff65908dbba87c54c04c5eb945f311e377588383e760899c09c4c9
```

## 3. Lógica y VPK / Logic and VPK

```bash
git clone https://github.com/Botarguirix/MomodoraRUTMVita.git && cd MomodoraRUTMVita
python tools/mixta/generar_logica.py "$MAC/MacOS/MomodoraRUtM"
cmake -S runner -B build/vita -G Ninja -DCMAKE_TOOLCHAIN_FILE="$(cygpath -m "$VITASDK")/share/vita.toolchain.cmake"
cmake --build build/vita      # ~15 min -> build/vita/MomodoraRUTMVita-1.1.0.vpk
```

## 4. Datos del juego / Game data

```bash
cmake -S runner -B build/herramientas -G Ninja -DVS_TOOLS_ONLY=ON && cmake --build build/herramientas
D=work/para_la_vita/data/momodora; mkdir -p $D/game
./build/herramientas/vsconv.exe all "$MAC/Resources/game.ios" "$MAC/Resources" $D
python tools/mixta/exportar_shaders.py "$MAC/Resources/game.ios" $D/vsdata
cp "$MAC/MacOS/MomodoraRUtM" $D/
cp -r "$MAC/Resources/"{game.ini,language,music,scripts} $D/game/
```

Luego copia la carpeta `data` y el VPK a la Vita (ver el README).
Then copy the `data` folder and the VPK to the Vita (see the README).

## Actualizar / Updating

`git pull`, repite `cmake --build build/vita` e instala el VPK encima. Las partidas (`ux0:data/momodora/save/`) no se tocan;
aun así, haz una copia antes. / `git pull`, rebuild and install the VPK over the old one. Saves are not touched; back up anyway.
