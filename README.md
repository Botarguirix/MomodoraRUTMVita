# Momodora: Reverie Under the Moonlight PSVITA

**ULTRA IA VIBECODED!**

[Español](#español) · [English](#english)

## Español

Port nativo para PS Vita de *Momodora: Reverie Under the Moonlight* (GameMaker Studio 1.4). No es un emulador: usa un runner
propio (el de [ValdisStoryVita](https://github.com/Botarguirix/ValdisStoryVita)) y la lógica del juego se obtiene en el PC de cada
usuario a partir de **su propia copia** de Steam ("ruta mixta": ver [docs/RUTA_MIXTA.md](docs/RUTA_MIXTA.md)).

**Versión 0.1.0-alpha** · Title ID `MOMO00003` · Estado: en desarrollo. Arranca y se juega en la Vita; el bosque va a 60 fps
(medido a 444 MHz); se están recorriendo todas las salas buscando fallos. Los releases son solo de código: no llevan VPK.

### 🤖 Proyecto 100 % "vibecoded"

Todo (código, herramientas, pruebas y documentación) lo ha escrito una IA. El usuario dirige, prueba en una PS Vita real y da
feedback. Puede haber errores que nadie ha revisado a mano.

| Modelo de IA | Uso |
|---|---|
| **Claude Opus 5.5** (Anthropic) | Modelo principal: diseño, traductor, runner, depuración en la Vita, documentación |
| **Claude Haiku 5.5** (Anthropic) | Subagentes / tareas concretas |

Herramienta: Claude Code.

### ⚠️ Aviso legal

- **Este proyecto NO apoya, promueve ni facilita la piratería.** Hace falta tu **propia copia legal** del juego en Steam. No hay
  enlaces a copias no autorizadas; no pidas ni compartas archivos del juego.
- Este repositorio **no incluye el juego**: ni código, gráficos, música, textos ni ejecutable. Tampoco la lógica traducida ni los
  atajos que reescriben eventos del juego (`runner/src/atajos_juego.inc`): eso se genera en local y es **solo para uso personal**.
- *Momodora* es propiedad de su autor (rdein / Bombservice) y su editora. Proyecto de fans sin ánimo de lucro, sin relación con
  ellos, con Steam ni con Sony.

### Versión de Steam necesaria

| Juego | App ID | Build | Archivo usado | SHA-256 |
|---|---|---|---|---|
| Momodora: Reverie Under the Moonlight (Steam) | 428550 | 7613706 | `MomodoraRUtM.app/Contents/MacOS/MomodoraRUtM` (depot de Mac 428553, 22 488 976 bytes) | `5c61dd3c19ff65908dbba87c54c04c5eb945f311e377588383e760899c09c4c9` |

```powershell
Get-FileHash "<ruta de Steam>\steamapps\content\app_428550\depot_428553\MomodoraRUtM.app\Contents\MacOS\MomodoraRUtM" -Algorithm SHA256
```

### Compilar

Requisitos: VitaSDK, CMake + Ninja, MSYS2 (UCRT64) para la versión de PC y Python 3. La lógica del juego se genera desde tu
copia con las herramientas de `tools/mixta/` (pasos en [docs/RUTA_MIXTA.md](docs/RUTA_MIXTA.md)).

### Créditos

- *Momodora: Reverie Under the Moonlight*: rdein / Bombservice.
- [VitaSDK](https://vitasdk.org), [vitaGL](https://github.com/Rinnegatamante/vitaGL) (Rinnegatamante) y sus librerías.
- Runner base: [ValdisStoryVita](https://github.com/Botarguirix/ValdisStoryVita).

### Documentación

[ROADMAP](docs/ROADMAP.md) · [Ruta mixta](docs/RUTA_MIXTA.md) · [Huella M4 frente al original](docs/M4_HUELLA.md) ·
[Viabilidad](docs/VIABILIDAD.md)

## English

Native PS Vita port of *Momodora: Reverie Under the Moonlight* (GameMaker Studio 1.4). Not an emulator: it uses a custom runner
(from ValdisStoryVita), and the game logic is generated on each user's PC from **their own Steam copy**.

**Version 0.1.0-alpha** · Title ID `MOMO00003` · Status: in development. Releases are source code only (no VPK).

**100 % vibecoded:** everything was written by AI (**Claude Opus 5.5** as the main model, **Claude Haiku 5.5** for sub-agents, via
Claude Code); the user directs and tests on real hardware.

**Legal:** this project does not support piracy. You need your own legal Steam copy (App ID 428550, build 7613706, Mac depot
file SHA-256 above). This repository contains no game files, no translated game code and no rewritten game events; those are
generated locally for personal use only. Fan project, not affiliated with the developer, publisher, Steam or Sony.
