# M4: huella frente al original (🖥️ PC + WSL, 01-12-2026)

Comparar, frame a frame y con la misma entrada, el estado del juego en nuestra ruta mixta (runner de Valdis + lógica traducida de
Mac) con el **Momodora original de Linux** (32 bits, YYC, motor de YoYo) ejecutándose sin modificar en WSL.

## Método

- **Mismo guion de teclas** para los dos: `work/m4/guion.txt` (códigos VK).
  - Fase 1: desde que existe `oMain`, espera 300 frames, pulsa Intro y luego A cada 60 frames hasta entrar en `rmForest01` sin
    `oIntroCutscene` ni `oDialog` (pasa menú, intro y diálogos).
  - Fase 2: teclas en frames relativos a ese momento (andar, saltar, atacar, rodar).
- **Nuestro runner**: `tools/m4/huella_runner.sh` (env `VS_GUION`, `YYC_HUELLA=gml_Object_oPlayer_Step_1`). Registra, al entrar en
  el Begin Step del jugador, `x`, `y`, `sprite_index`, `image_index`, `hspeed`, `vspeed`, sala, id y todas sus variables de usuario.
- **El original**: `tools/m4/huella_orig.sh` → `tools/m4/huella_orig.py`, un mini depurador en Python con **ptrace**, sin compilar
  nada y sin tocar el ejecutable en disco.
  - Pone `int3` en funciones `gml_*` (direcciones de `work/linux_gml.tsv`): `oPlayer_Step_1` para leer el estado,
    `oMain_Step_0` para contar frames e inyectar con XTest las teclas del frame siguiente, y `gml_Room_*_Create` para saber la sala.
  - Lee la instancia en `/proc/PID/mem`. Campos de `CInstance` sacados del ejecutable de Mac (`GV_X`…): x `+0x88`, y `+0x8c`,
    sprite `+0x60`, image_index `+0x64`, hspeed `+0xb4`, vspeed `+0xb8`, id `+0x4c`.
  - Las variables de usuario están en `YYObjectBase+4` (array) o, en Linux, en el `CHashMap` de `+0x34` (elementos `{casilla, RValue*, hash}`).
    **Las casillas coinciden entre las compilaciones de Mac y Linux.**
  - `M4_TRAZA=desde,hasta` registra todos los eventos `gml_Object_*` que corren en esos frames.
- Comparadores: `tools/m4/comparar.py` (huella) y `tools/m4/comparar_vars.py` (variables; nombres en `work/m4/casillas.tsv`, orientativos).
- Las dos huellas cuentan frames igual: pasos completos (los que ejecutan `oMain_Step_0`).

## Resultado (5398 frames: menú, intro, diálogos y 3000 frames jugando en `rmForest01`)

| | Antes de M4 | Después |
|---|---|---|
| Menú, intro, cinemática y diálogos (2410 frames) | 1–2 frames de desfase en varios eventos | **idénticos bit a bit**: huella y todas las variables de usuario del jugador |
| `x`, `y`, `image_index`, `hspeed`, `vspeed` (todo) | `image_index` distinto casi siempre; el fin de animación llegaba un frame antes | **idénticos en los 5398 frames** |
| Sprite | 338 frames distintos | 220, todos de la animación de reposo **aleatoria** |
| Variables de usuario distintas | 20 casillas | 5, todas por azar |

Las 5 casillas que quedan dependen de `random`: el juego llama a `randomize()` (semilla de la hora), así que el original tampoco se
repite entre dos ejecuciones (lo comprobamos: esos valores cambian de una ejecución del original a otra). Son la elección de la animación
de reposo, dos reales aleatorios y dos ids de instancia que dependen de cuántas partículas aleatorias se crearon.

## Diferencias del motor encontradas y corregidas (todas sacadas del ejecutable de Mac)

1. **`x`, `y`, `xprevious`, `yprevious`, `xstart`, `ystart`, `hspeed`, `vspeed`, `speed`, `direction`, `image_index`,
   `image_speed`, `image_xscale/yscale`, `image_angle`, `image_alpha` y `depth` son `float`** en el `CInstance` de YoYo. El runner usaba
   `double`: `image_index += 0,2` llegaba justo al entero y el fin de animación saltaba un frame antes (`runtime.h`).
2. **Cambio de sala a mitad de paso** (`DoAStep`): tras cada fase (Begin Step, alarmas, teclado, Step, movimiento, Other, colisiones,
   End Step), si hay sala pendiente se corta el paso y **ese frame no se dibuja** (`Game::stepAborted`).
3. **Eventos con sala pendiente** (`Perform_Event_Object`): las instancias no persistentes no ejecutan nada, y las persistentes (o
   todas si la sala es persistente) solo Create, Destroy, Alarm y Other. Por eso, tras un `room_goto`, el resto del Step de ese
   frame no hace nada (`Game::eventBlocked`).
4. **`xprevious`/`yprevious` se copian al empezar el paso**, antes de animar y del Begin Step, no en la fase de movimiento.
5. **Alarmas** (`HandleAlarm`, `SV_Alarm`): temporizador entero, el valor se convierte a float y se redondea con `lrint`, y un índice
   mayor de 11 cuenta como 0. Se procesan por número de alarma; si el temporizador es ≥ 0 se resta 1 y, si queda en 0, se dispara
   (se queda en 0). Solo cuentan los objetos que tienen ese evento.
6. **Ids de instancias de sonido desde 400000** (antes 300000, herencia de Valdis): el contador coincidía, solo la base no.
7. **Ids de instancias nuevas desde `GEN8.LastObj` + 1** (en PC se lee del `game.ios`; en la Vita, id más alto de sala + 1, que en
   Momodora es `LastObj`).
8. **El primer frame en `rmInit`**: con 2 y 3, `rmInit` → `rmMenu` ya no gasta un paso, como en el original.

Visto pero sin cambiar: YoYo reparte cada evento **por objeto** (los objetos que tienen ese evento, en su orden, y dentro de cada uno
sus instancias); el runner, por instancia. En esta sala no ha producido diferencias.

## Límites

- Solo `rmForest01` y la intro; sin enemigos. Falta repetirlo en salas con enemigos, jefes, guardar/cargar y cambios de sala jugando.
- Lo aleatorio no se puede comparar mientras el juego siembre con la hora. Para compararlo haría falta la misma semilla en los dos
  y el mismo generador que YoYo.
- Se compara el jugador; el resto de instancias, no.
- Todo en PC. Los cambios del motor van también a la Vita, que hay que volver a probar.
