# Momodora: Reverie Under the Moonlight PSVITA

**ULTRA IA VIBECODED!**

RDEIN,BOMBSERVICE y PLAYISM, Gracias por Tanto! Perdón por tan POCO!

[Español](#español) · [English](#english)

## Español

[INSTALACION MANUAL](https://github.com/Botarguirix/MomodoraRUTMVita/blob/main/docs/INSTALACION_MANUAL.md)

Port nativo para PS Vita de *Momodora: Reverie Under the Moonlight*. No es un emulador: usa un runner propio y la lógica del
juego se genera en **tu PC, a partir de tu propia copia de Steam**.

**Versión 1.1.0** · Estado: en desarrollo. Se juega en la Vita y la mayoría de las salas va a 60 fps (medido a 444 MHz); las más
cargadas bajan de ahí.

> ⚠️ **No hay VPK para descargar.** Lleva código derivado del juego, así que cada uno genera el suyo con el convertidor.
> Este repositorio no incluye el juego (ni código, ni gráficos, ni música, ni textos). Hace falta tu **copia legal** en Steam.
> No apoyo la piratería: no pidas ni compartas archivos del juego.

### Cómo instalarlo

**1. Prepara la Vita** (una sola vez)

- HENkaku o h-encore, VitaShell y «Unsafe homebrew» activado.
- `ur0:data/libshacccg.suprx` extraído con **ShaRKBR33D**. Sin él no arranca.
- Unos 120 MB libres en `ux0:`.
- Recomendado: PSVshell a 444 MHz y los plugins DMR y CapUnlocker (así se ha probado).

**2. Prepara el PC** (una sola vez)

- Instala [MSYS2](https://www.msys2.org) y [VitaSDK](https://vitasdk.org) con todos sus paquetes.
- En Steam abre `steam://open/console` (Win + R) y escribe `download_depot 428550 428553`. Es la versión de Mac: hace falta
  aunque uses Windows, porque de ahí sale la lógica.

**3. Convierte**

1. En la [última versión](https://github.com/Botarguirix/MomodoraRUTMVita/releases/latest) baja **Source code (zip)** y haz
   **Extraer todo**. (`CONVERTIR.bat` no aparece suelto en la página: está dentro de la carpeta extraída.)
2. Doble clic en **`CONVERTIR.bat`**. Busca tu copia, comprueba la versión, traduce, compila y convierte los datos. La primera
   vez tarda una hora o más.
3. Al final tendrás en `work/para_la_vita/`: `momodora.vpk`, la carpeta `data` y un `LEEME.txt`.

No descarga el juego ni envía nada. Si prefieres hacerlo a mano: [instalación manual](docs/INSTALACION_MANUAL.md).

**4. Pásalo a la Vita**

1. Conecta la Vita con VitaShell (SELECT: USB o FTP).
2. Copia la carpeta `data` a la raíz de `ux0:` (combinar carpetas).
3. Copia el `.vpk` a la Vita e instálalo desde VitaShell.
4. Abre **Momodora RUtM**. El primer arranque puede tardar cerca de un minuto.

Debe quedar así:

```
ux0:data/momodora/MomodoraRUtM
ux0:data/momodora/vsdata/   game.vsd, paths.bin, shaders/, snd/, tex/
ux0:data/momodora/game/     game.ini, language/, music/, scripts/
ux0:data/momodora/save/     tus partidas (se crea sola)
```

⚠️ El VPK que genera el convertidor **aún no se ha probado en la Vita**, y como no lleva los atajos de rendimiento privados,
irá más lento en salas cargadas y jefes. Lo generado es **solo para uso personal**.

**Actualizar:** vuelve a convertir e instala el VPK encima. Tus partidas no se tocan, pero haz una copia antes.

### Si algo falla

| Problema | Solución |
|---|---|
| «No se encuentran los datos de Momodora» | Falta `ux0:data/momodora/vsdata/` |
| «Falta el ejecutable de Mac» | Falta `ux0:data/momodora/MomodoraRUtM` |
| Se cierra al abrir o pantalla negra | Revisa `ur0:data/libshacccg.suprx` y «Unsafe homebrew» |
| Los textos salen en blanco | Falta `ux0:data/momodora/game/language/` |

### Controles

| Botón | Mando | Mando (alt.) |
|---|---|---|
| Cruz / Cuadrado | Saltar / golpear | Saltar / golpear |
| L / R | Esquivar / arco | Esquivar / cambiar de objeto |
| Triángulo / Círculo | Usar objeto / cambiar de objeto | Usar objeto / arco |
| SELECT / START | Mapa / menú | Mapa / menú |

Puedes poner cada acción en el botón que quieras: △ en la pantalla de controles, o *Settings → Customize keys*.

**Logros:** los 9 del juego, guardados en la consola. Se ven en el menú de pausa (pestaña del trofeo).

**MENU MODS** (SELECT + L + R, pausa el juego): mostrar rendimiento, barreras y orbes de jefe, hojas al golpear, fuente y
tamaño del texto. No tiene trucos ni da ventajas. Trae 15 fuentes libres y puedes añadir tus `.ttf` (hasta 2 MB) en
`ux0:data/momodora/fuentes/`. Algunas se leen mal en tamaño pequeño.

**Modos nuevos (MENU MODS, se aplican al entrar en la siguiente sala):**
- **Master Quest** (x2, x3, x4): cada enemigo normal aparece varias veces, con copias de tipos al azar.
- **Randomizer:** los enemigos normales cambian al azar (la misma semilla da siempre el mismo resultado). Los jefes, llaves y blasones no cambian.

**Cambios de la 1.1.0:** los jefes ya no pierden vida solos (Arsonista, Lubella 2, Choir), las bombas de Lupiar caen en arco, 
los acentos y la ñ salen bien, los logros se conservan al cerrar el juego y la muerte de la Reina lleva menos partículas 
(esto último solo en builds con atajos, no en el VPK del convertidor).

### Proyecto 100 % "vibecoded"

Todo (código, herramientas, pruebas y documentación) lo ha escrito una IA con Claude Code. El usuario dirige y prueba en una
PS Vita real. Puede haber errores que nadie haya revisado a mano.

| Modelo | Uso |
|---|---|
| **Claude Opus 5.5** | Modelo principal: diseño, traductor, runner, depuración, documentación |
| **Claude Sonnet 5.5** | Último jefe, MENU MODS, fuentes y convertidor |
| **Claude Haiku 5.5** | Subagentes / tareas concretas |

### Aviso legal y créditos

- *Momodora* es propiedad de rdein / Bombservice y su editora. Proyecto de fans sin ánimo de lucro, sin relación con ellos, con
  Steam ni con Sony.
- Runner base: [ValdisStoryVita](https://github.com/Botarguirix/ValdisStoryVita). Además: [VitaSDK](https://vitasdk.org),
  [vitaGL](https://github.com/Rinnegatamante/vitaGL) (Rinnegatamante) y [stb](https://github.com/nothings/stb) (Sean Barrett).
- 15 fuentes SIL OFL 1.1: autores en [LICENCIAS_OFL.txt](runner/vita/fuentes/LICENCIAS_OFL.txt).

### Documentación

[Instalación manual](docs/INSTALACION_MANUAL.md) · [ROADMAP](docs/ROADMAP.md) · [Ruta mixta](docs/RUTA_MIXTA.md) ·
[Huella M4](docs/M4_HUELLA.md) · [Viabilidad](docs/VIABILIDAD.md)

## English

[MANUAL INSTALLATION](https://github.com/Botarguirix/MomodoraRUTMVita/blob/main/docs/INSTALACION_MANUAL.md)

Native PS Vita port of *Momodora: Reverie Under the Moonlight*. Not an emulator: it uses a custom runner, and the game logic is
generated **on your PC from your own Steam copy**.

**Version 1.1.0** · Status: in development. Playable on the Vita; most rooms run at 60 fps (measured at 444 MHz), the busiest
ones drop below that.

> ⚠️ **There is no VPK to download.** It contains code derived from the game, so everyone builds their own with the converter.
> This repository contains no game files (no code, art, music or text). You need your **own legal Steam copy**.
> This project does not support piracy: do not ask for or share game files.

### How to install

**1. Vita (once):** HENkaku/h-encore, VitaShell, "Unsafe homebrew" enabled, ~120 MB free on `ux0:`, and
`ur0:data/libshacccg.suprx` extracted on the console with ShaRKBR33D (it won't start without it). Recommended: PSVshell at
444 MHz plus DMR and CapUnlocker.

**2. PC (once):** install [MSYS2](https://www.msys2.org) and [VitaSDK](https://vitasdk.org) with all its packages. In Steam, open
`steam://open/console` and run `download_depot 428550 428553` (the Mac version, needed even on Windows).

**3. Convert:** get **Source code (zip)** from the [latest release](https://github.com/Botarguirix/MomodoraRUTMVita/releases/latest),
extract it and double-click **`CONVERTIR.bat`** inside the extracted folder (its messages are in Spanish). It finds and verifies
your depot, translates, builds and converts the data; the first run takes an hour or more. Output goes to
`work/para_la_vita/`: the `.vpk`, a `data` folder and a `LEEME.txt`. Prefer doing it by hand? See the
[manual install](docs/INSTALACION_MANUAL.md).

**4. Copy to the Vita:** with VitaShell, copy `data` to the root of `ux0:` (merge folders), then install the `.vpk` and launch
**Momodora RUtM**. The first start can take about a minute.

⚠️ The converter's VPK has **not been tested on a real Vita yet**, and without the private performance shortcuts it runs slower
in busy rooms and boss fights. For personal use only. Updating: convert again and install over the old one; saves are kept, but
back them up first.

**MODS menu** (SELECT + L + R): performance overlay, boss barriers and orbs, leaves on hit, font and text size. No cheats.

**New modes (MODS menu, applied when you enter the next room):**
- **Master Quest** (x2, x3, x4): every normal enemy appears several times, with random-type copies.
- **Randomizer:** normal enemies are swapped at random (same seed, same result). Bosses, keys and crests are unchanged.

**1.1.0 changes:** bosses no longer lose health on their own (Arsonist, Lubella 2, Choir), Lupiar's bombs fall in an arc, 
accents and ñ render correctly, achievements persist after closing the game, and the Queen's death spawns fewer particles 
(the latter only in builds with shortcuts, not in the converter's VPK).
15 bundled SIL OFL 1.1 fonts ([licences](runner/vita/fuentes/LICENCIAS_OFL.txt)); add your own `.ttf` files in
`ux0:data/momodora/fuentes/`.

**100 % vibecoded:** all written by AI with Claude Code (**Opus 5.5** main model, **Sonnet 5.5** for the latest work, **Haiku 5.5**
for sub-agents); the user directs and tests on real hardware.

**Legal:** fan project, not affiliated with the developer, publisher, Steam or Sony. Requires App ID 428550, build 7613706
(Mac depot file SHA-256 `5c61dd3c19ff65908dbba87c54c04c5eb945f311e377588383e760899c09c4c9`).
