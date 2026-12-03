# Ruta mixta: motor de Valdis + lógica YYC traducida — estudio (30-11-2026)

Idea: usar el runner de Valdis (C++ nativo, 60 fps ✅ en Valdis) como motor y traducir de x86 a C **solo** las 3955
funciones `gml_*` de Momodora, implementando las funciones del motor de YoYo a las que llaman.
Nada de esto está probado en la Vita ni en el PC: es un inventario con cifras medidas en PC (🖥️) y estimaciones (⚠️).

## Datos de partida (🖥️)
- La build de macOS tiene **tabla de símbolos completa** (`work/mac/simbolos.tsv`): nombres y tipos C++ de la lógica y del motor.
- Coste propio de la lógica en la primera sala: 0,09–0,17 M instrucciones x86 por frame (~2 %); el resto es motor de YoYo.
- La lógica hace **7400–12 900 llamadas al motor por frame** y se ejecutan **~120–135 eventos `gml_*` por frame** (`tools/cgreparto.py`, volcados de cg5).

## Lo que la lógica necesita del motor (de `tools/macllamadas.py` → `work/mac/llamadas_gml.tsv`)
180 225 llamadas estáticas desde las funciones `gml_*`, a **100 destinos distintos**:

| Grupo | Ejemplos | Notas |
|---|---|---|
| Valores (`RValue`/`YYRValue`, 16 bytes) | `FREE_RValue__Pre` (79 294 llamadas), `REAL_RValue`, operadores `+ - * /`, comparación, `YYSetString` | Hay que respetar el formato de memoria de YoYo |
| Variables | `Variable_GetValue_Direct`, `Variable_SetValue_Direct`, `YYGML_Variable_*`, y sobre todo **`self->vtable[2](self, id)`**, que devuelve un puntero a la casilla `RValue` de la variable | El código lee y escribe **en el sitio**: las instancias deben tener esa disposición de memoria |
| Control | iteradores `with`, `YYGML_CallLegacyFunction` (3916), scripts `gml_Script_*`, pila de trazas, `_Unwind_Resume` (solo limpieza) | |
| Funciones integradas | 213 `g_FUNC_*` (vía «legacy») + ~60 `YYGML_*` directas = **263 distintas** | |
| Variables | 1468 `g_VAR_*` (del juego e integradas como `x`, `sprite_index`...) | Se resuelven por nombre al arrancar |

## Cruce con el runner de Valdis (solo lectura de `ValdisStoryVita/runner/src`, ~11 000 líneas)
- El runner implementa **179** funciones integradas (las que usa Valdis). De las 263 de Momodora **ya están 79; faltan 184**
  (`work/mixta/faltan.txt`).
- Faltan de todo tipo:
  - triviales: `sin`, `cos`, `abs`, `max`, `lerp`, cadenas...;
  - estructuras: `ds_list`, `ds_map`, `ds_queue` y regiones de `ds_grid`;
  - **superficies y shaders**: el cambio de paleta `pal_swap` los usa y Valdis no tiene ninguno de los dos;
  - tiles, activación y desactivación de instancias, `path_*`, archivos de texto e `ini`, audio con emisores;
  - sustitutos vacíos: Steam, ventana, `external_*`.
- El modelo de datos de Valdis (`Value`, `Instance`) **no es** el de YoYo: hace falta una capa compatible con YYC
  (RValue de 16 bytes, cadenas y arrays con contador de referencias, objetos con la tabla virtual que espera el código).

## Estimación de CPU en la Vita ⚠️ (sin medir)
- Lógica traducida: 0,09–0,17 M instr. × 5,6 ciclos ÷ 500 MHz ≈ **1–2 ms**.
- 7400–12 900 llamadas al motor por frame, nativas, a ~50–150 ciclos ≈ **1–4 ms**.
- Motor: el de Valdis, que en salas normales cabe en el frame a 60 fps ✅ (en Valdis, no en Momodora).
- Total plausible por debajo de 16,7 ms, frente a ~70 ms de la traducción completa. **Hay que demostrarlo.**

## Trabajo (copia del runner en esta carpeta; Valdis no se toca)
1. Capa YYC: `RValue`, cadenas, arrays, instancias con tabla virtual, ~100 ayudas del motor, iteradores `with`, llamadas legacy.
2. 184 funciones integradas que faltan, más las variables integradas por número (tabla número → nombre).
3. Leer `game.unx` con el conversor de Valdis (mismo formato GMS1; comprobar).
4. Traducir las funciones `gml_*` **del ejecutable de Mac** (con nombres, las llamadas se enlazan por nombre) o del de Linux
   (habría que emparejar ~300 direcciones del motor con sus nombres).
5. Despacho de eventos del runner hacia las funciones traducidas, como el AOT de PC de Valdis.

## Riesgos
- **1:1**: el motor de Valdis se validó con Valdis. Momodora puede depender de detalles de YoYo (orden de eventos, profundidad,
  colisiones precisas, `with`, desactivación de instancias) que Valdis no usaba.
- Superficies y shaders: nuevos en el runner.
- Sin referencia para comparar automáticamente: el original de Linux no se puede inspeccionar con facilidad. Habría que
  registrar el estado de las instancias en el original (en WSL) y en el runner.
- Volumen: la capa YYC + 184 funciones es comparable a una parte grande del runner actual.

## Prueba mínima propuesta antes de comprometerse
Traducir unos pocos eventos simples (por ejemplo `oForestProp_Step_0`), compilarlos en el PC contra una capa YYC mínima y
comprobar que corren. Con eso se ve si la capa compatible es manejable antes de portar nada a la Vita.

## Prueba mínima: resultado (🖥️ PC, 30-11-2026)
Dos eventos traducidos desde el ejecutable de Mac y ejecutados sobre una capa YYC mínima escrita en C (64 bits, memoria del
invitado emulada como en la prueba 2). Sin la Vita y sin el runner de Valdis todavía.

- `oMoney_Alarm_0` (variable = 1) y `oForestProp_Step_0` (el adorno del bosque que se balancea; el evento de lógica más caro de la
  primera sala), con sus constructores estáticos: 4 funciones, 353 instrucciones, **traducidas por `xlat.py` sin cambiarlo**.
  Solo se añadió lo propio de Mac: el truco `call`/`pop` de clang (`tools/mixta/xlmac.py`).
- GML reconstruido de `oForestProp_Step_0`:
  `if (global.v4c == 3) instance_destroy(); image_index = v47; v120 += 1; image_angle = v107 + v60 + v354 * sin(v120 / v15);`
  `if (v107 > 0) v107 -= 1; else if (v107 < 0) v107 += 1;` (comparaciones con `g_GMLMathEpsilon`).
- Capa (`tools/mixta/yyc_capa.c`, ~250 líneas):
  - las 12 funciones del motor que usan (`RValue` real, `=`, `+=`, `-=`, `+`, `*`, `/`, liberar, `Variable_SetValue_Direct`,
    `instance_destroy`, `CallLegacyFunction` con `sin`, `__cxa_atexit`);
  - la tabla virtual de instancia con `InternalGetYYVarRef`;
  - la resolución por nombre de las 1468 `g_VAR_*` y 213 `g_FUNC_*`, como hace el motor al arrancar.
- **26 de 26 comprobaciones idénticas bit a bit** en 6 casos: destrucción, las tres ramas de `v107`, límites del margen.
  La pila, la pila x87 y la traza de pila de YoYo quedan restauradas. 21–23 llamadas al motor por ejecución del evento.
- Ojo: lo «esperado» sale de leer el desensamblado, no de ejecutar el original. Comprueba la traducción y la capa juntas,
  pero no es una comparación 1:1 con el x86 original (para eso hace falta un compilador de C de 32 bits en WSL: `gcc-multilib`).
- Hallazgo: el juego usa `g_GMLMathEpsilon` = **1e-10** (en el archivo), no el 0,00001 por defecto de GMS 1.4.

### Escala (`tools/mixta/cobertura.py`)
- **7906 de 7910** funciones `gml_*` (eventos, scripts, salas y sus constructores) pasan el traductor tal cual (99,9 %).
  Las 4 restantes y otras 7 usan tablas de saltos (`switch`) con el formato PIC de Mac: falta soportarlas.
- El código alcanzable llama a **97 funciones distintas del motor** (`work/mixta/motor_necesario.tsv`), además de las 263
  integradas por nombre (79 ya en Valdis).

### Siguiente paso posible
Ampliar la capa a las 97 funciones del motor y montar el despacho de eventos sobre una copia del runner de Valdis
(colisiones, dibujo, salas). Antes, si se quiere 1:1 estricto: comparar con el original nativo en WSL (necesita `gcc-multilib`).

## Decisión (30-11-2026): **se sigue la ruta mixta**
Elegida por el usuario frente a «traducción completa primero». Consecuencia aceptada: el 1:1 del motor no viene por construcción;
hay que buscar y corregir las diferencias entre el motor de Valdis y el de YoYo.

### Base comprobada (🖥️)
- Copia del runner de Valdis en `runner/` (commit `93a33da`, ver `runner/ORIGEN.md`). El original no se toca.
- Su conversor lee el `game.ios` **de Mac** sin errores: 273 salas, 815 objetos, 931 sprites, 210 sonidos, 10 texturas, 507 scripts.
  Se usan los datos de Mac porque la lógica traducida es la de Mac (lleva números de objeto, sprite y sala incrustados).
- **Los 2671 eventos de objeto de los datos tienen cada uno su función `gml_Object_<objeto>_<Evento>_<n>`** en el ejecutable de Mac,
  sin que falte ni sobre ninguna (`vsdinfo objevents`). Las colisiones usan el número del otro objeto. Hay `gml_Room_<sala>_Create`.
- Pendiente del conversor: el orden de salas de GMS 1.4 sale vacío.
- Tamaño a traducir: 3955 funciones, 1,74 M instrucciones (incluye bloques de excepciones que no se traducen) + 3955 constructores
  (67 000). C estimado 150–200 MB ⚠️: generar en muchos archivos y compilar en paralelo.

### Hitos
| Hito | Qué | Hecho cuando |
|---|---|---|
| M1 | Traducir y compilar todas las `gml_*` en el PC | Las 3955 funciones compiladas; tiempo y tamaño medidos |
| M2 | Puente runner ↔ lógica: instancias con su bloque YYC en memoria del invitado, eventos → funciones traducidas, variables integradas ↔ `Instance` del runner | La primera sala crea sus instancias y ejecuta sus eventos |
| M3 | Capa YYC completa: cadenas, arrays, `with`, scripts, las 97 funciones del motor y las 184 integradas que faltan | Título y primera sala en el PC con captura, sin «FALTA» en el registro |
| M4 | Huella frente al original (estado por frame, misma entrada) | Diferencias localizadas y explicadas |
| M5 | Vita: compilar, memoria, CPU por frame [CPU-bound] | Título ✅ en la Vita con medidas |

## M1: toda la lógica traducida y compilada (🖥️ PC, 30-11-2026)
- `tools/mixta/xlall.py`: 7906 funciones traducidas (1 538 830 instrucciones alcanzables) en 119 archivos de C (95 MB), más tabla de
  direcciones y nombres y sustitutos para lo que falta (4 funciones con `switch` de Mac; 85 funciones del motor aún sin capa).
- **Compilan los 121 archivos sin errores**: 13 min con 8 procesos (gcc 16 de MSYS2, x86-64, `-O1`).
- Tamaño del código máquina: **103 MiB** con `-O1` y comprobaciones de límites en cada acceso. Es demasiado para la Vita.
  Muestra (`xl_000.c`): `-O1` 866 KB → `-Os` 435 KB → **`-Os` sin comprobaciones 383 KB (−56 %)** → total estimado ~45 MiB en x86-64 y
  ~30–35 MB en ARM Thumb-2 ⚠️ (sin medir; el AOT de Valdis ocupaba 21–36 MB).
- Siguiente reducción (traductor): no guardar ni recargar los 8 registros SSE y los 8 generales en cada llamada al motor
  cuando la función no los usa, y quitar las banderas que nadie lee.
- Los registros SSE 128 bits se copian en cada `SAVE()`/`LOAD()`: probablemente la mayor parte del tamaño.

## M2: el runner ejecuta la lógica traducida (🖥️ PC, 30-11-2026)
- `runner/src/yyc.cpp` (puente) + `yyc_gml.inc` (44 adaptadores generados por `tools/mixta/gengml.py`) + `fn_momo.cpp`
  (~150 funciones integradas de GMS 1.4 que Valdis no tenía) + enganches en `runtime.cpp`, `vm.cpp`, `main_pc.cpp` (`--yyc RUTA`).
- Cómo numera YYC las variables (averiguado en el ejecutable de Mac):
  - integradas: número = orden de registro en `InitLocalVariables`/`InitGlobalVariables`/`InitYoYoBuiltInVariables` (211, `work/mixta/integradas.tsv`);
  - propias: casilla fija del compilador, densa (1111 de instancia, 305 globales); por nombre solo se accede a 41 integradas.
    `Variable_*_Direct` usa `<10000` = integrada, `>=100000` = casilla + 100000. `GetYYVarRef(id)` = `vars[id]`.
- Otras piezas resueltas: iteradores `with` (lista con centinela, recorrida hacia atrás), `YYStrBuilder` {datos, capacidad, longitud},
  `ds_grid_get` devuelve `RValue*`, `g_GMLMathEpsilon` = 1e-10, los ids de instancia nuevos empiezan tras el mayor de las salas.
- Arreglos del desensamblado: 5 funciones `gml_*` descuadradas por el barrido lineal de `objdump` (`tools/mixta/redis.py`).
- **Resultado**: arranca; constructores (3955), `oMain_Create` completo (paletas, mapas de cadenas, mando, ini) en 55 ms;
  `rmInit` → `rmMenu`; se crea `oMainMenu`; **el logo de Playism se dibuja** (captura `work/mixta/s120.png`). Sin fallos en 600 frames.
- Falta para ver el título y el menú: superficies (render a textura) y shaders (paletas), escalado de la vista, audio por streams.

## M3 (en curso): título, menú y primera sala en PC (🖥️ 30-11-2026)
- **Superficies** en `gfx` (framebuffer: GL en PC, vitaGL en la Vita sin probar): pila de destinos, cámara por destino, inversión vertical al
  muestrearlas, `surface_getpixel` (lo usa el sistema de paletas), `draw_clear_alpha`, `draw_set_colour_write_enable`.
- **Orden de dibujo de GMS 1.4** con la lógica YYC: Pre Draw → sala (Draw Begin, Draw, Draw End) dentro de `application_surface`
  (320×240) → `application_surface` a la pantalla → Post Draw → Draw GUI. `oMain` compone el fotograma en su Post Draw.
- La ventana del juego es la pantalla: 960×544 sin estirar. El juego elige él mismo llenar el alto (725×544, centrado).
- Corregido por el camino:
  - pila del invitado alineada a 16 bytes (clang usa `movaps` en la pila);
  - `YYSetString` y los resultados de las integradas no liberan el valor anterior, como el motor original (liberar basura de
    la pila corrompía la instancia de `oMain`);
  - alfa de dibujo en `draw_sprite`/rectángulos/líneas/fondos;
  - tablas de salto PIC de Mac (`tools/mixta/jtfix.py`, 6 funciones; queda `scrChestStep`);
  - `font_add_sprite_ext`, `draw_background_tiled`, `room_goto_next`, `sign`, `irandom`, `abs`.
- **Resultado (capturas en `work/mixta/`)**: logo de Playism → **pantalla de título** → **menú de partidas** con texto →
  pantalla de controles → **`rmForest01` (primera sala jugable) igual que el original**, sin fallos en 3600 frames.
- Pendiente: shaders (paletas: Kaho no se ve), audio (streams de música, sonidos), mando de la Vita, anchura del espacio
  en las fuentes de sprite, `scrChestStep`, y después la Vita.

### Shaders, audio y mando (🖥️ PC, 30-11-2026)
- **Shaders**: los 9 del juego (`masking_shader`, auras, `shd_color_swapper_22` = paletas, `shd_overlay*`) se exportan de `SHDR` a
  `vsdata/shaders/N.{glv,glf,esv,esf}` (de momento con un script; falta en el conversor). En PC se compila el GLSL de escritorio con
  atributos `in_Position/in_Colour/in_TextureCoord` y `gm_Matrices[4]` = proyección × vista. Los 9 compilan. En la Vita habrá que usar
  la variante GLSL ES con vitaGL (sin probar).
- **Kaho invisible**: no era el shader. `YYGML_Variable_GetValue/SetValue(objeto, id, …)` reciben la **casilla sin desplazar** (no
  100000 + casilla); se leía la orientación del jugador como 0 y Kaho se dibujaba con `image_xscale = 0`. Corregido: Kaho aparece con su
  paleta.
- **Audio**: `audio_create_stream` registra los `music/*.oggx` (Ogg normales) como sonidos; `audio_play_sound_at` sin posición;
  `audio_sound_gain` por voz. El juego llama a reproducir y los archivos se abren sin error. **No verificado de oído.**
- **Mando**: `gamepad_button_check_pressed/released` con el estado del frame anterior. `main_vita.cpp` ya traduce los botones de la
  Vita a `gp_face1…`. El juego tiene modo «mando» en la pantalla de controles.
- Rendimiento orientativo en PC (no es la Vita): lógica 0,2 ms de media por frame en `rmForest01` (máx. 4 ms).

### Pruebas jugando en PC (🖥️ 30-11-2026)
`tools/mixta/partida.sh FRAMES DIR [CADA]`: partida automática desde cero (vacía `work/mixta/save`) que pasa diálogos y salta con `A`
mantenida, anda a la derecha, ataca (`S`), dispara (`D`) y rueda (`Q`); capturas y resumen de fallos. Diagnóstico por entorno:
`YYC_LOGFN`/`YYC_LOGOBJ`/`YYC_LOGN`/`YYC_LOGSKIP` (argumentos y resultado de una integrada), `YYC_LOGUNDEF`, `YYC_SLOTS=obj:casillas`,
`YYC_TRAZA=N`, `YYC_CUENTA`.

Encontrado y corregido:
- **Carteles del tutorial con «undefined»**: el código de creación de las instancias de sala (`gml_RoomCC_<sala>_<n>_Create`) no se
  enlazaba; el conversor perdía el número `n` al no haber bloque `CODE`. Ahora lo conserva y el puente lo enlaza.
- **Guardar y cargar**: el juego guarda con `json_encode` y carga con `json_decode`. El `json_decode` de Valdis era un sustituto
  vacío y `json_encode` no respetaba las listas y mapas anidados. Implementados los dos (con `ds_map_add_list`, `ds_map_add_map`,
  `ds_list_mark_as_map`). La partida guardada se carga en su sala y posición.
- Faltaban `random_range`, `action_kill_object` y las integradas `sprite_xoffset`/`sprite_yoffset`.

Resultado: menú → intro con diálogos → `rmForest01` (tutorial con texto, Kaho salta, dispara y ataca, «Progress saved!») →
**`rmForest02`**; guardar y volver a cargar funciona. Sin fallos ni caídas en partidas de 15 000 frames.
Sin aclarar: en `rmForest02` la partida automática deja a Kaho parada junto a un pilar (puede ser la secuencia fija de teclas o un
fallo de física; habrá que verlo con la comparación frente al original, M4, o jugando a mano).

## M5: en la Vita (✅ PCH-1101, 30-11 y 01-12-2026)
- VPK `MOMO00003` (`build/vita/vsvita.vpk`, 19 MB): runner + lógica traducida compilada para ARM (`-Os -marm`: en Thumb las funciones
  enormes dan «conditional branch out of range»; 44 min con 8 hilos). Datos en `ux0:data/momodora/` (`vsdata` del PC, `game/` con
  `music/`, `language/`, `*.ini`, y el ejecutable de Mac), subidos con `tools/mixta/subir_datos.sh`.
- Arreglos para la Vita: montón de newlib 130 MB (con 170 MB el proceso no llegaba a `main`); el ejecutable de Mac se lee por
  segmentos; FPSCR sin FZ/DN en el hilo principal; shaders GLSL ES (`.esv/.esf`); matriz propia para `gm_Matrices` (vitaGL no admite
  `gm_Matrices[4]` ni devuelve la matriz de GL); color de vértice en float para los shaders; ubicaciones de atributos consultadas.
- **Superficie dibujada sobre sí misma** (`surface_set_target(4); draw_surface(4, …)` con `shd_overlay`): en la GPU por baldosas la
  superficie no está en memoria hasta cerrar la escena; se leía el frame anterior y el tinte se acumulaba (todo amarillo/rojo).
  Ahora se copia antes a una superficie temporal.
- ✅ Visto en la consola: título, menú, pantalla de controles, `rmForest01` con Kaho, textos y tutorial.
- **Rendimiento medido** ✅ (CPU a 444 MHz, sin overclock), `rmForest01`, por frame [CPU-bound]: lógica 14,5 ms + dibujo 20,7 ms
  (eventos Draw traducidos + gfx) = ~35 ms → ~28 fps con el salto de dibujo. Espera de GPU 0,1 ms. Objetivo: 16,7 ms.
- Aclaración: aquellos ~28 fps eran pasos de lógica; el contador de la pantalla (frames presentados) marcaba **14**.
- **Optimización 1 (01-12-2026)** ✅ medido en la consola, misma sala y mismo reloj, sin perfilador:
  **lógica 4,5 ms + dibujo 7,5 ms = 12 ms/frame**, espera de vsync 4,3 ms, **60 fps presentados** (contador de la pantalla en 60,
  visto en la captura de la Vita). Cambios, medidos juntos (no por separado):
  - `gmem` (base de la memoria del invitado) declarada `const` en el código traducido: GCC la recargaba tras cada escritura
    (aliasing por `memcpy` + `-fno-strict-aliasing`). −15 % de instrucciones ARM en `oForestProp_Step`; seguramente lo que más pesa.
  - `-DXL_NOCHECK`: sin comprobación de límites en cada acceso a memoria (solo Vita; el PC la conserva para encontrar fallos).
  - `SAVE/LOAD` sin los 8 registros xmm (no se conservan entre llamadas en el ABI i386): 256 bytes menos por llamada al motor.
  - `CALLI`: la llamada más frecuente (`vtable[2]` = referencia a variable) va primero; instancia del bloque YYC por índice.
- Perfilador: en la Vita solo mide eventos de nivel exterior e integradas (el reloj es una llamada al sistema; cronometrar cada una de
  las ~8000 llamadas a la capa inflaba las cifras). Con perfilador: eventos 13,4 ms; los más caros oForestPropController_Draw 2,7,
  oForestProp_Step (×162) 2,5, oPlayer_Draw 2,1, oMain_Draw_77 1,3 ms.
- ⚠️ Solo medido en `rmForest01` con Kaho quieta tras el tutorial. Falta medir combate, salas con más enemigos y efectos.
- Arranque: ~8,8 s hasta la primera sala (6,8 s de tablas y constructores). Memoria libre de vitaGL: 146 MB.

## M4: huella frente al original (🖥️ 01-12-2026)
Detalle en [M4_HUELLA.md](M4_HUELLA.md). Resumen: con el mismo guion, el original de Linux (trazado con ptrace) y nuestra ruta mixta dan
la misma huella del jugador en `rmForest01`, salvo lo aleatorio. Se corrigieron 8 diferencias del motor de Valdis frente al de YoYo.

## Rendimiento en varias salas (✅ Vita, 01-12-2026, 444 MHz)
- Recorrido real (alguien jugando en la consola) y saltos de sala de depuración (`save/warp.txt`):
  - `rmForest01`, `02C`, `05B`: 58–62 pasos/s (lógica 3–6 ms, dibujo 4–9 ms).
  - `rmForest02/03/04`: **22–55 pasos/s** en tramos (lógica 7–11 ms, dibujo 16–35 ms). Por debajo de 60 **el juego va más lento**.
- Perfilador de dibujo por partes (`save/profdibujo`): casi todo el dibujo son **los eventos Draw del juego** (~8 ms); tiles, fondos,
  superficies y envío a la GPU suman ~2 ms. En PC, el mismo dibujo cuesta 0,9 ms (2500 vértices, 45 lotes).
- Por evento (`save/yycperfil`): `oMonkey_Draw_0` **~2 ms por mono** (el script `pal_swap_set` pide `shader_get_uniform`, `string`,
  `color_get_*` y `shader_set_uniform_f` ~40 veces por instancia), `oForestPropController_Draw` 2,7–3,9 ms, `oForestProp_Step` (×160–228)
  2,5–3,6 ms, `oPlayer_Draw` 2,1 ms, `oMain_Draw_77` 1,3 ms.
- Los eventos Draw **no se pueden saltar** sin romper el 1:1: algunos llaman a `random` y escriben variables (`oMonkey_Draw_0`). El salto de
  dibujo solo se ahorra la GPU, que aquí casi no cuesta.
- Arreglos en marcha (sin cambiar la lógica): caché de `shader_get_uniform` por programa, `string()` de enteros sin `snprintf`, sin `cos/sin`
  con rotación 0, lógica traducida con `-O2` en vez de `-Os`, caché de shaders compilados (el parón de ~5 s al entrar en la primera sala).

## Herramientas para revisar salas en la Vita (01-12-2026, adaptadas del runner de Valdis)
- **Menú TRUCOS: SELECT + L + R** (en Momodora, SELECT solo sigue siendo del juego; no hay menú MODS). Mientras está abierto, el juego queda en pausa.
  - *Modo dios*: `global.hp = global.maxhp` en cada frame (archivo `save/godmode`).
  - *Ir a sala*: Izquierda/Derecha cambia de sala (L/R de 10 en 10), Cruz viaja. Kaho conserva su posición (se mete dentro de los
    límites de la sala); si aparece en una pared, se elige otra. Salas de menú, prueba y descartadas no salen en la lista.
  - *Mostrar rendimiento*: fps, lógica y dibujo abajo a la derecha (archivo `save/showperf`).
- **Recorrido automático: `save/tour.txt`** (`FRAMES n` y una sala por línea). Tras 300 frames en una sala jugable salta a cada sala
  y escribe en el registro una línea `[recorrido]` por sala (pasos/s, frames perdidos, lógica y dibujo medio y máximo, instancias).
  Hay que quitar el archivo después: si existe, el recorrido se hace en cada arranque.
- Perfiladores: `save/profdibujo` (dibujo por partes), `save/yycperfil` (eventos e integradas más caros), `save/sinatajos` (desactiva los
  atajos nativos para comparar).

## Recorrido del bosque en la Vita (✅ 01-12-2026, 444 MHz, Kaho colocada en la entrada de cada sala)
- Arreglos de esta tanda: atajos nativos de `oForestProp_Step` y `oForestPropController_Draw` (huellas de estado y capturas idénticas a la
  versión traducida), caché de `shader_get_uniform`, `string()` de enteros rápido, sin `cos/sin` en sprites sin rotar, `tile_get_ids` real
  (antes `rmWinterForest01/02` se colgaban 33 s al crearse y quedaban rotas), y **los frames descartados esperan a su plazo** (antes
  `rmForest01B/10D/18` iban a 90 pasos/s: el juego 1,5 veces rápido).
- Resultado (29 salas medidas): **24 a 60 pasos/s sin frames perdidos**; `rmForest01B` y `10D` a 60 pasos/s con picos de dibujo;
  aún justas por lógica: `rmForest10` (lógica 9,7 ms, 15 % de frames sin dibujar), `rmForest11` (9,4 + 7,4 ms, 49 %), `rmForest12B`
  y `rmForest12D` (715 instancias, **52 pasos/s**: ahí el juego todavía va más lento).
- La caché de shaders compilados se desactivó (`vglGetShaderBinary` hacía caer el juego); queda el parón de ~5 s al cargar los shaders.
- `-O2` en la lógica traducida: `vita-elf-create` se cae (0xC0000374) con ese binario; se sigue con `-Os`.
- Pendiente visual: Kaho sale como un contorno rosa en las salas de nieve (cambio de paleta por shader).

## Salas pesadas del bosque (✅ Vita, 01-12-2026, tarde)
- Perfil por evento en `rmForest10/11/12B/12D`: `place_meeting` (hasta 174 llamadas/frame, ~7,6 us), `collision_line` (2,5 ms/frame en 11,
  monos), `event_inherited`, `oEnemyPoison` (x115), `oCentipedeLimb_Step` (x66), `oImp_Step`, `oMonkey_Step`, `oPlayer_Draw` (1,8 ms),
  `oMain_Draw_77` (1,4 ms).
- `collision_line`: descarte por caja del segmento antes de recorrerlo punto a punto (mismo resultado). Huella M4 igual.
- Colocacion de Kaho al saltar: desde 40 px del borde (a 16 px caia en la zona de salida y el juego la mandaba a la sala vecina).
- Medido: `rmForest11` 60 pasos/s (16 % sin dibujar), `12B` 59, `12D` 55, `rmForest10` 57 con picos de logica de 50-200 ms (por ver).
- **`vita-elf-create` (SDK 2026-08) se cae con 0xC0000374 segun el contenido del binario**: con el mismo descarte por distancia en
  `place_meeting` falla siempre; no depende del numero de reubicaciones (probado con 64 000 tras filtrar las relativas,
  `tools/vita_relfiltro.py`), ni de simbolos, ni de la disposicion (relleno de codigo). Ese descarte queda desactivado. Ideas: otra
  version de vita-toolchain (descarga: pedir permiso) o reproducir el fallo con un caso pequeno.
- `vita-agent fs upload` a una ruta ya usada falla a veces con "stale": subir siempre desde un nombre local nuevo y comprobar
  `"complete":true`; si no, se ejecuta lo que hubiera antes en la consola.

## Tirones y vita-elf-create (✅ Vita, 01-12-2026, noche)
- **vita-elf-create resuelto**: el runner se compila con `-fno-exceptions -fno-unwind-tables -fno-asynchronous-unwind-tables`
  (no usa excepciones). Fallaba a partir de ~4958 entradas `.ARM.exidx` (los que pasaban tenian 0x9ad0/0x9ae8 bytes, el que fallaba
  0x9af8); ahora 0x6d58. Con eso, `place_meeting` lleva su descarte por distancia (mismo resultado).
- **Cambio de sala**: el juego recorre el mapa con ~10 700 `ds_grid_get` en el primer frame de cada sala (75 ms en la Vita).
  IMPL propia de `YYGML_ds_grid_get` (sin adaptador generico): `oPlayer_Step_1` de entrada 12 -> 2,4 ms en PC; en la Vita los
  cambios de sala bajan de ~180 a 49-66 ms. `gengml.py` tiene la lista `NATIVOS` para no regenerar ese adaptador.
- **Shaders**: se compilan al arrancar (`momoPreloadShaders`, 4,9 s antes del menu) y no en la primera sala.
- **Menu principal**: `file_exists` de los recursos del juego en cache (el menu pregunta por las partidas en cada frame; 5-7 ms
  por consulta al disco en la Vita).
- Medido: `rmForest10` y `11` a 60 pasos/s (10-20 % de frames sin dibujar), `12B` 59 y `12D` 56; sus picos son cambios de sala
  (Kaho se va sola a la sala vecina desde la entrada elegida).
- Pendiente: atajo nativo de `oCentipedeLimb_Step` (x70, 2,9 ms/frame en la Vita), colores (ver con el usuario donde ocurre).

## Modo pruebas sin golpes (01-12-2026)
- Con el modo dios (menu TRUCOS o `save/godmode`), `gml_Script_playerHit` (F_beb00) y `gml_Script_playerHurt` (F_bc6e3) vuelven sin
  hacer nada: ni dano ni empujon. Van envueltas en el enlazado (`-Wl,--wrap=F_beb00 -Wl,--wrap=F_bc6e3`, `__wrap_` en yyc.cpp); sin
  modo dios se llama a la traducida tal cual (huella M4 igual). Si se regenera la logica traducida y cambian las direcciones, hay que
  actualizar esos nombres.
- Mediciones limpias (Kaho quieta en la entrada, sin cambios de sala): `rmForest10` 59 pasos/s (24 % sin dibujar), `11` 60 (11 %),
  `12B` 58 (32 %), `12D` 60 (0 %), **`rmForest15` 50 pasos/s (70 %, 717 instancias, logica 10,2 + dibujo 9,0 ms)**. Las cifras de
  "12D con 715 instancias" de antes eran en realidad de `rmForest15` (Kaho saltaba alli).

## Paletas de personajes y rmForest15 (01-12-2026, noche)
- **Causa de los colores desfasados**: el sistema de paletas del juego (`pal_swap_add_palette`, en `oMain_Create`) dibuja los sprites
  de paleta en una superficie y lee sus colores con `surface_getpixel`. En el primer frame las paginas de textura aun no estaban
  cargadas (carga en segundo plano) y esos dibujos se omitian: **todas las paletas quedaban a 0** y el shader `shd_color_swapper_22`
  cambiaba los pixeles negros por colores de sustitucion. Arreglo en `gfx.cpp`: dibujando en una superficie, la pagina se carga en el
  acto. Ahora las paletas leen sus colores reales (p. ej. 18 00 de). Huella M4 igual. Registro de depuracion: `VS_DEPURAR_PIXEL`.
- `place_meeting`/`instance_place` con 32 o mas instancias del objetivo usan la rejilla espacial de la fase de colisiones
  (`placeGridGet/placeGridQuery` en runtime.cpp). 370 huellas de estado identicas con y sin rejilla (`VS_SINREJILLA`).
- `rmForest15` (722 instancias): 49 pasos/s, logica 10,5 + dibujo 9,2 ms. Lo mas caro: `oEnemyPoison` (x80-88, Draw 1,7 + Step
  0,9 ms), `oMonkey_Draw` 1,7 ms por mono (cambio de paleta), `oPlayer_Draw` 1,8, `oMain_Draw_77` 1,35.
- Pendiente: en una captura de la Vita en `rmForest15` hay rayos amarillos muy brillantes y contornos naranjas que en PC no salen
  (sospecha: modo de mezcla aditivo que se queda puesto). Sin reproducir todavia.

## Mas atajos, huella ampliada y -O2 (01-12-2026, noche)
- **Huella de estado ampliada** (`stateHash`): ahora incluye escalas, angulo, alfa, mascara, visibilidad y las variables de usuario del
  invitado (`yycHashSlots`). Antes no las cubria: las verificaciones de atajos eran mas debiles de lo que parecian.
- Nuevos atajos nativos: `oEnemyPoison_Draw_0` y `oEnemyPoison_Step_0` (nubes de veneno, ~80 a la vez). La huella ampliada destapo un
  error en el Draw (`global[177]`, no `self[177]`): corregido. **Con los 4 atajos, 1120 huellas completas identicas** frente a la
  version traducida en rmForest02/03/15/12D/10 (`VS_SINATAJOS` / `VS_SINATAJO=nombre` para comparar). `VS_DUMPYY=frame` vuelca el
  estado de cada instancia (integradas y casillas) para localizar diferencias. `tools/mixta/anotar.py` anota el desensamblado de Mac
  (integradas, variables, cadenas y constantes).
- `pal_swap_set` (cambio de paleta) no se hace nativo: crea y copia listas y borra filas de cuadricula; replicarlo sin error es arriesgado.
- **Logica traducida con -O2** (biblioteca en `build/vita_o2`, `MOMO_GML_PREBUILT`; ~22 min). Con la correccion de .ARM.exidx,
  vita-elf-create ya no se cae.
- Medido en la Vita (modo dios): `rmForest15` 49 -> **55** pasos/s, `10` 60 (15 % sin dibujar), `11` 60 (5 %), `12B` 59, `12D` y `06` 60
  sin perder frames.

### Cofres que dan dinero sin parar (FALLO 12 en SmallChest*_Step)
- Causa: `scrChestStep` (F_267ea4) usa una tabla de saltos PIC cuya base se **recarga de la pila** (`mov eax,[eax+eax*4+0x..]`
  tras un `add`), un patron que `jtfix.py` no conocia. La funcion quedaba sin `switch`, el evento abortaba a medias cada frame y el
  cofre volvia a soltar dinero: 1182 monedas y 1 fps en la Vita.
- Arreglo: nuevo patron en `tools/mixta/jtfix.py`; `scrChestStep` pasa a `xl_jt.c` con `switch (sprite_index - 426)` de 14 casos.
  Copia de lo anterior en `work/mixta/gen_copia_jt/`.
- Comprobado: en PC hash identico al de antes en un recorrido sin cofres (0 de 395 distintos). En la Vita (`rmForest15B`, abriendo el
  cofre con Cuadrado): 0 FALLO, el contador sube a 28 y se queda ahi, 60 pasos/s (bajada puntual a 49-52 al abrirse).
  La cantidad 28 no esta comparada con el juego original.

## F1: recorrido de todas las salas buscando fallos de logica (02-12-2026)
- `tour.txt` acepta `TODAS` (las 241 salas del menu Ir a sala) y `DESDE n` (seguir desde la sala n).
  `tools/mixta/fallos_por_sala.py REGISTRO` resume FALLO y avisos por sala.
- PC, 243 salas con modo dios, 180 frames cada una: **0 FALLO**. Pero aparecieron 4 integradas que el runner no tenia y que
  devolvian `undefined` sin avisar mas que una vez:
  - `motion_set`: las nubes de veneno (`oEnemyPoison`) no se movian.
  - `lengthdir_x` / `lengthdir_y`: las patas del cienpies (`oCentipedeLimb`) no se colocaban.
  - `degtorad` (`rmCity15`).
  Copiadas del ejecutable de Mac (F_LengthDirX/Y, F_DegToRad, F_MotionSet): float, `cosf`/`sinf`, y lengthdir se queda con la parte
  entera si la fraccion es < 1e-4.
- Al arrancar, el registro lista ahora tambien las integradas de llamada directa (`YYGML_*`) que falten (`checkYYG`). Hoy: ninguna.
- **Asignar `hspeed`, `vspeed`, `speed` o `direction`** iba en double y sin redondeos. Ahora copia `CInstance::SetHspeed/SetVspeed/
  SetSpeed/SetDirection` y `Compute_Speed1` del original: float, `atan2f`, no hace nada si el valor no cambia, y cada resultado se
  redondea a entero si esta a menos de 1e-4. Unica diferencia: el original calcula la raiz con `rsqrtss` + un paso de Newton
  (puede variar en el ultimo bit); aqui `sqrtf`. M4 en `rmForest01`: `x`, `y`, `hspeed`, `vspeed` e `image_index` siguen identicos
  en los 5398 frames (los sprites distintos son la animacion de reposo aleatoria: el runner tambien siembra con la hora).
- `move_towards_point` copia ahora `F_MoveTowardsPoint` -> `Command_MoveTowards`: `SetHspeed(px - x)`, `SetVspeed(py - y)`,
  `SetSpeed(sp)`, todo en float. Recorrido de PC (243 salas, 90 frames): 0 FALLO.
- **Caida en la Vita en `rmCity10`** (volcado `psp2core-...-0x0002d33a79`): `surface_create` desde un Draw -> `glTexImage2D` ->
  `gpu_alloc_texture` -> `write_rgba8888`. Causa: el runner **reutilizaba numeros de superficie liberados**; en GMS 1.4
  (`GR_Surface_Create`) salen de un contador que solo sube. En `rmCity10`, `oDarknessFogFX` liberaba con el numero de su superficie
  de la sala anterior la superficie nueva del agua (`oWater`), y el dibujo seguia usandola. Arreglado en `momoSurfNew`; en PC el agua
  conserva su superficie hasta el fin de sala y su reflejo se ve. M4 igual.
- Volcados: `tools/vita_core.py` (secciones) y `tools/vita_core_pila.py` (pila -> funciones). El eboot se cargo en 0x8106a000, no en
  0x81000000: hay que restar el desplazamiento antes de addr2line.
- **Cuelgue de GPU en `rmChurch07`** (recorrido completo, volcado GPUCRASH): en curso.
  - Herramientas de diagnostico nuevas en `save/`: `gpudebug` (primera palabra = sala; anota cada evento Draw y cada integrada
    llamada dentro, con `glFinish` detras, en `save/gpudebug.log`), `sindibujo` (lista de objetos sin evento Draw), `sincopia`
    (dibujar una superficie sobre si misma sin la copia previa). Aviso: con `gpudebug` cada frame tarda mas que el anterior
    (2, 4, 6 s...) y parece un cuelgue sin serlo; sus resultados solo valen para saber que se llamo, no donde se cuelga.
  - Solo, `rmChurch06 -> rmChurch07` (400 frames cada una) no falla: 25 y 35 pasos/s (la logica, 22-33 ms, es lo caro).
  - Se repite (02-12, segunda vez): recorrido desde la sala 48 con 180 frames por sala -> cuelgue al entrar en `rmChurch07` (sala 29
    del recorrido). La memoria esta bien (VRAM libre ~64 MB, 7 texturas). El registro se escribe en segundo plano: las ultimas lineas
    antes de un cuelgue se pierden, asi que no dice en que dibujo. En PC el mismo recorrido no da nada raro.
  - `save/gfxcheck` (o `VS_GFXCHECK`): avisa (`[gfxraro]`) de vertices, coordenadas de textura, matriz o uniformes no finitos o enormes.
  - `gpudebug` ampliado: puntos de espera a la GPU (`[fase] espera gpu...` / `[ok]`) en el cambio de sala, fin de sala, Create,
    codigo de sala, Room Start, inicio del paso, cada fase del dibujo (fondos, grupos de tiles, dibujos por defecto) y cada
    `surface_create`/`surface_free`. Tres intentos en la Vita lo acotaron: **la GPU cae al crear la superficie 66** (320x240,
    `light_surface`), justo despues de crear la 65 igual sin problema. Antes del arreglo de rmCity10 los numeros se reutilizaban y
    nunca se llegaba tan lejos; empezando en `rmChurch06` tampoco. En vitaGL `glDeleteFramebuffers` si libera el hueco (256
    framebuffers de 104 bytes; el render target se purga en diferido), asi que la causa exacta dentro de vitaGL queda sin confirmar.
  - Primer intento (guardar hasta 8 superficies liberadas y reutilizarlas si coincide el tamano): **no basto**, las dos Vitas
    cayeron igual en la 66. El juego crea muchas superficies pequenas de tamanos distintos (17 de 2x15, 6 de 3x15...) y al
    llegar a la 66 ya se habian creado 46 framebuffers.
  - **Causa medida** con `save/surfstress N [modo]` (al arrancar crea y borra N superficies, espera a la GPU tras cada una y
    anota en el acto en `save/surfstress.log`): sin reutilizar, la segunda Vita se para en la vuelta 34 con **47 framebuffers
    creados** en la sesion; la primera, en la 34 tambien (la app quedo bloqueada; volcado en el hilo de audio). **vitaGL se
    cuelga tras crear ~47 framebuffers aunque se borren.**
  - Arreglo: **los framebuffers no se borran nunca**. Una superficie liberada se guarda entera (hasta 8, reutilizable tal cual
    si coincide el tamano); si no, su framebuffer se queda sin textura y se le engancha la de la siguiente superficie, sea del
    tamano que sea. PC: en `rmChurch07` van 9 framebuffers creados (antes 46); 243 salas, 0 FALLO. Con reutilizacion por tamano
    la primera Vita paso 200 vueltas de `surfstress` creando 1 solo framebuffer.
  - Enganchar texturas nuevas a framebuffers viejos: 40 enganches en un mismo frame colgaron (vitaGL purga lo borrado al cambiar
    de frame), pero 200 con una vuelta por frame (`surfstress 200 2 1`), tamanos distintos, pasaron sin caer creando 1 framebuffer.
  - **Verificado en la Vita (segunda, PCH-1010)**: recorrido desde la sala 48, 180 frames por sala, 10 minutos: 183 salas hasta
    `rmCastle25`, `rmChurch07` superada (49 pasos/s), 0 FALLO, sin cuelgues. Leccion general en `_VitaComun` (09).
- Las dos Vitas: mismo firmware real (3.65), mismos plugins salvo reVita e ioplus en la primera; PCH-1101 frente a PCH-1010.
  Fallaban en el mismo punto: no depende de la consola. Los volcados de la app en el hilo de audio aparecen cuando el hilo
  principal se queda bloqueado dentro de vitaGL.
- **rmChurch06 en la Vita**: 26 -> 36 pasos/s con el `collision_line` recortado (logica ~22 ms).
- **Archivos de prueba "apagados" que seguian activos**: `testExists` aceptaba `nombre_loquesea` y por tanto `godmode_off_...`,
  `gpudebug_off_...` y hasta `gpudebug_0125.log`. Ahora `_off_` y `_old_` no cuentan, y un nombre sin extension no casa con
  archivos que la tengan.
- **`rmChurch06` lenta (25 pasos/s en la Vita)**: en PC, `oPress_Step_0` (las 3 prensas) se lleva 1.4 de los 2.5 ms de eventos por
  frame. Cada prensa recorre un bucle que llama a `collision_line` (~450 veces por frame y prensa, 1359 en total) con segmentos
  cortos (17-65 pasos) contra `oSolid` (11 instancias) y otro objeto (1). `collision_line` usa ahora la rejilla espacial cuando el
  objetivo tiene >= 32 instancias (mismo orden y mismas pruebas; huella de `oPress_Step_0` identica con y sin `VS_SINREJILLA`), pero
  aqui no cambia nada (11 instancias). Lo que si cuenta: probar solo los puntos del segmento que pueden caer en la caja de la
  instancia (fuera de ella `pointInInstance` da falso; rango con un paso de margen). PC: `collision_line` 0.64 -> 0.22 ms/frame,
  `oPress_Step_0` 1.39 -> 1.02; huella identica. Siguiente: medir en la Vita con `yycperfil`.

## Rendimiento: prensas (`oPress_Step_0`) en las salas de la iglesia (02-12-2026)
- Recorrido de la segunda Vita ordenado por coste: la peor sala era `rmChurch14` (7 pasos/s, logica 131 ms), seguida de `rmExile13`,
  `rmChurch06` y `rmCity14` (esta por dibujo). En PC, `YYC_PERFIL` en `rmChurch14`: `oPress_Step_0` (26 prensas) 7.7 de 8.6 ms,
  con ~10 600 `collision_line` por frame. La integrada en si cuesta poco (~0.2 us); el resto es el codigo traducido de cada vuelta
  (lecturas de variables, operadores de `YYRValue`, puente de la llamada).
- El bucle (desensamblado de Mac) mide la prensa hacia abajo: `self[192]` de 0 a 240, dos `collision_line` por vuelta (contra 335 y
  contra el objeto 0), sale antes solo en un caso concreto y casi siempre da las 240 vueltas. Dentro del bucle no cambia nada salvo
  `self[192]` y, como mucho una vez, un sonido con `self[723] = 1`.
- Atajo (en `atajos_juego.inc`, fuera del repositorio): en la primera `collision_line` de una vuelta se simulan en C las vueltas
  siguientes con las mismas pruebas hasta la vuelta final (la que rompe, la que suena o la ultima), se deja `self[192]` en ella y la
  traducida sigue desde ahi. Infraestructura general en el repositorio: enganches de integradas segun quien llama
  (`hookLegacy` en `yyc.cpp`) y `momoLineCandidates`/`momoLineTest` en `fn_momo.cpp` (candidatas calculadas una vez para toda la
  zona de los segmentos, en el orden de `collision_line`).
- **Huellas de `oPress_Step_0` identicas** con y sin el atajo (`VS_SINATAJO=oPress_Step`): 20 696 en `rmChurch14` y 17 017 con
  `monkey` en `rmChurch06/14/12/08`, incluidas 946 con el sonido (`self[723] = 1`).
- PC: logica de `rmChurch14` 9.2 -> 1.8 ms. **Vita (segunda)**: `rmChurch14` 7 -> 20 pasos/s (simulando con `collision_line`) ->
  **50 pasos/s** con las candidatas precalculadas (logica 15.5 ms); `rmChurch06` 36 -> **60 pasos/s** (aun pierde 12 % de frames).
- Pendiente: el resto de `oPress_Step_0` traducido en `rmChurch14` (logica 15.5 ms); `rmExile13` y `rmCity14` (dibujo).

## Rendimiento: adornos del patio, cuadros malditos y draw_circle (02-12-2026, mediodia)
- Con el atajo de las prensas, `rmExile13` (4 prensas) ya va a 60 en la Vita (logica 23 -> 4.9 ms); `rmCity14`, `rmCells05B`,
  `rmChurch07` y `rmPaint03` tambien a 60 en la misma pasada.
- Las salas que siguen lentas lo son por dibujo, y en ellas "eventos draw" es casi todo (`save/profdibujo`). En PC esos eventos cuestan
  <1 ms: en la Vita pesa el codigo traducido de los Draw con muchas instancias y algunas integradas.
- `rmCourtyard`: `oCourtyardPropController_Draw_0` 12 ms/frame en la Vita (~190 adornos que giran, dos `draw_sprite_ext` y dos cambios
  de mezcla por adorno) y `oCourtyardProp_Step_0` 2.9 ms. El Step es instruccion por instruccion el de `oForestProp_Step_0` (mismas
  casillas, constantes y referencias PIC, comprobado con el desensamblado): mismo atajo. El Draw, atajo nuevo (como el del bosque).
  Con `--det 7` (semilla fija; sin ella los adornos nacen distintos en cada ejecucion): 152 064 huellas del Step identicas y 3 capturas
  identicas bit a bit con y sin los atajos. Vita: **36 -> 60 pasos/s** (dibujo 20 -> 10 ms; aun pierde ~40 % de frames).
- `rmChurch12`: `oEnemyCurse_Draw_0` (los "cuadros" malditos que lanzan las calaveras, ~140) 6.1 ms. Atajo nuevo (como el del veneno:
  mezcla aditiva, dibujo extra si `self[738] == 1`, mascara si `global[177] == 1`). Capturas identicas con y sin el atajo.
  Vita: **34 -> 44 pasos/s** (dibujo 21 -> 15 ms).
- `draw_circle`: los senos y cosenos de los 25 angulos en una tabla (mismos valores: misma expresion); en la Vita costaba ~38 us por
  circulo.
- `rmChurch12` no se desplaza en horizontal porque mide 320 px de ancho (una pantalla); la vista sigue a Kaho en las salas anchas.
- Lo que queda en `rmChurch12/13`, `rmCells18`: `oCurseSkull_Draw`, `oExplosiveBarrel_Draw`, `oJumpPad_Draw`, `oEnemyWisp_Draw`, ~0.8 ms
  por instancia en la Vita. Todos llaman a `pal_swap_set` (1804 instrucciones: listas, cuadriculas, `shader_set_uniform_f`), que sigue
  sin atajo por el riesgo; es el siguiente candidato grande.

## Rendimiento: pal_swap_set, uniformes repetidos e indices de listas (02-12-2026, tarde)
- `gml_Script_pal_swap_set` (cambio de paleta de Kaho, enemigos, barriles, saltadores...) es un script traducido que se llama
  directamente desde 34 funciones. Nueva infraestructura en `yyc.cpp`: se envuelve en el enlazado (`-Wl,--wrap=F_ca757`, como los
  del modo sin golpes) y un atajo del juego puede atender la llamada (`gHookCa757`); si no la atiende, la traducida.
- Atajo (en `atajos_juego.inc`, fuera del repositorio): el caso normal con las mismas integradas en el mismo orden (`shader_set` y
  ~40 `shader_set_uniform_f` por instancia). Antes de tocar nada comprueba tipos, listas, shader compilado y que la instancia no tenga
  cambios propios en la cuadricula de colores; si algo no cuadra, la traducida entera. En los recorridos de PC atiende el 100 % de
  las llamadas (4201 de 4201 en `rmChurch12`). Capturas con `--det 7` identicas bit a bit con y sin el atajo
  (`VS_SINATAJO=pal_swap_set`) en `rmChurch12`, `rmCells18` y `rmChurch13`.
- `ds_list_create`, `ds_map_create`, `ds_grid_create` (y `json_decode`) reutilizan el indice libre mas bajo, como GMS. Antes el vector
  solo crecia: `pal_swap_set` crea y destruye una lista en cada llamada (~10 por frame), asi que el vector crecia sin limite durante
  la partida. Al reutilizar un indice se borran sus marcas de anidado viejas (`json_encode`).
- `gfx::shaderUniformF`: si el uniforme del programa ya tiene ese valor, no se vacia el lote ni se llama a GL. Casi siempre son los
  mismos colores, y cada uniforme cortaba el lote de sprites.
- **Vita (segunda)**, mismo recorrido de 400 frames por sala, antes -> despues:
  `rmChurch12` 44 -> **60 pasos/s** (dibujo 15.4 -> 7.5 ms, perdidos 87 -> 1.5 %), `rmCells18` 40 -> **49** (dibujo 18.4 -> 14.4 ms),
  `rmChurch13` 52 -> **60** (0 perdidos), `rmCourtyard` 60 (perdidos 38 -> **0 %**).
- Pendiente entonces: `rmCells18` (dibujo 14.4 ms, 75 % de frames perdidos); hecho en el apartado siguiente.

## Rendimiento: puertas de niebla y cambios de mezcla repetidos (02-12-2026, tarde)
- `rmCells18`: `oFogGate_Draw_0` era el evento mas caro. Cada puerta hace `with (oFogGateFX)` sobre ~130 particulas y el script
  `drawFogGateFX` dibuja tres veces cada una (`draw_sprite_ext` con escalas `xs - k/2`, `xs - k` y `xs + k`, `k = self[298]`, alfa a la
  mitad), con `texture_set_interpolation` y mezcla aditiva alrededor. Atajo nuevo (fuera del repositorio), como el del bosque.
  Capturas con `--det 7` identicas bit a bit con y sin el atajo (`VS_SINATAJO=oFogGate`).
- `gfx::setBlend`/`setBlendExt`: si la mezcla no cambia, ni se vacia el lote ni se llama a GL. Los Draw del juego ponen
  `draw_set_blend_mode(1)` y `(0)` por instancia; en la Vita costaba ~26 us por llamada. El estado de mezcla solo se cambia por
  `applyBlend`, que ahora tambien se llama al iniciar (GL empieza con `ONE, ZERO`). Capturas identicas bit a bit con y sin el cambio en
  el menu, `rmForest01`, `rmCells18`, `rmChurch12` y `rmCourtyard`.
- `save/yycperfil` y `save/profdibujo` en la Vita valen tambien con sufijo (`yycperfil_0815`), como los demas archivos de prueba:
  vita-agent no deja volver a crear un nombre del que se movio otro. Cuidado: un perfilador olvidado activo cuesta ~4 pasos/s en
  `rmChurch12` (se vio en dos pasadas).
- **Vita (segunda)**, mismo recorrido sin perfiladores: `rmCells18` 49 -> **60 pasos/s** (perdidos 75 -> 11.5 %, dibujo 14.4 -> 7.9 ms);
  `rmChurch12` 60 (1.2 %), `rmChurch13` 60 (0 %), `rmCourtyard` 60 (0 %).
- Lo siguiente en `rmCells18` (perfil de la Vita): `oDarkerDarknessFogFX_Step_0` (script `lightnessStep`: circulos de luz en una
  superficie) 2.3 ms, `oMain_Draw_77` 1.7 ms, `oWater_Draw_0` 0.9 ms.

## Rendimiento: luces sobre la oscuridad y draw_circle de una vez (02-12-2026, tarde)
- `gml_Script_lightnessStep` (lo llama `oDarkerDarknessFogFX_Step_0`): sobre la superficie de oscuridad, por cada `parent_lightsource`
  tres circulos rellenos (radios 40, 45 y 48, alfa `image_alpha`, `-0.25` y `-0.5`) con mezcla resta. Atajo nuevo (fuera del
  repositorio) por el mismo envoltorio de enlazado que `pal_swap_set`; en `yyc.cpp` ahora es la macro `SCRIPT_WRAP(direccion)`
  (cada script necesita su `-Wl,--wrap=F_xxx`). Lee y comprueba todas las variables antes de dibujar; si la superficie no existe,
  la traducida (la crea). Capturas con `--det 7` identicas bit a bit con y sin el atajo (`VS_SINATAJO=lightnessStep`) en
  `rmCells18` y `rmChurch12`.
- `draw_circle` relleno: los 24 triangulos en una sola llamada a `gfx::tris` (antes un quad por triangulo con uno degenerado: los
  mismos triangulos en el mismo orden, la mitad de vertices). Con el HUD reducido, por piezas como antes. Capturas identicas.
- **Vita (segunda)**, mismo recorrido sin perfiladores: logica `rmCells18` 4.7 -> **3.6 ms**, `rmChurch13` 5.5 -> 4.2, `rmChurch12`
  5.7 -> 5.2; las cuatro salas a 60 pasos/s. `rmCells18` aun pierde 12 % de frames por picos sueltos (peor frame ~47 ms), no por la
  media (cpu 12 ms).

## Rendimiento: picos de `rmCells18` (02-12-2026, tarde)
- Con `perfverbose` en la Vita: el primer segundo tras entrar va a ~45 fps (carga: logica de 23-33 ms en algunos frames). Despues el
  frame queda al borde del presupuesto (logica ~5.2 + dibujo ~9.1 + espera de GPU ~2.1 = ~16.4 ms), y cualquier variacion lo pasa y
  salta el dibujo del siguiente.
- Atajo nuevo de `oWater_Draw_0` (fuera del repositorio; dos `draw_sprite_ext` por cada 16 px de ancho). Capturas con `--det 7`
  identicas con y sin (`VS_SINATAJO=oWater`). En la Vita esta activo (9 atajos) pero **no se nota**: `rmCells18` 12.2 % perdidos
  (antes 12 %), logica 3.7 ms, dibujo 8.0 ms. La CPU maxima del frame es 16.5 ms y aun asi se pierden frames: lo que queda es espera
  de GPU / sincronismo, no CPU. Para bajarlo habria que mirar el lado de la GPU (superficies de oscuridad y niebla a pantalla
  completa), no mas atajos.
- `UndergroundLamp_Draw_0` (5 instancias, ~0.8 ms) se dejo sin atajo: seis `draw_sprite_ext` con aritmetica de RValue y
  `sin`/`cos`; con la CPU ya por debajo del presupuesto no compensa el riesgo.
- `save/prof`, `profphase`, `proffases` y `perfverbose` en la Vita valen ahora tambien con sufijo, como `yycperfil`.
- Recorrido limpio (segunda Vita): `rmChurch12` 60 pasos/s (1.7 %), `rmCells18` 60 (12.2 %), `rmChurch13` 60 (0 %), `rmCourtyard` 60 (0 %).
- La camara que se queda fija en `rmCells18` es del juego: es una sala de jefe. Los recorridos de prueba ya no entran en ella.
- Diagnostico nuevo `save/frameslentos` (con sufijo): cada frame del recorrido de mas de 17,5 ms con el anterior; con `profdibujo`
  tambien las fases del dibujo del anterior. En `rmCells18` cada frame perdido es un salto de dibujo tras un frame con ~16.5 ms de
  CPU en el que la fase GUI tarda ~8.5 ms (de media 0.3): una espera (buffer de pantalla / GPU), no trabajo. Se probo a cronometrar
  `glDrawArrays` y los cambios de destino para descontar esa espera: no esta ahi (siempre 0) y cronometrar cada llamada con
  `std::chrono` en la Vita subio el dibujo de `rmCourtyard` de 9.8 a 11.2 ms (49 % de frames perdidos). Descartado y revertido.

## Rendimiento: wisps de rmChurch12 (02-12-2026, tarde)
- Recorridos de prueba en la Vita: solo `rmChurch12` (la de los cuadros, la que mas se ralentiza) y `rmCourtyard`; nunca `rmCells18`.
- Perfil (`yycperfil`) en `rmChurch12`: `oEnemyWisp_Draw_0` 4.6 ms/frame (~40 instancias), muy por delante de `oEnemyCurse_Step_0` (1.5).
  Atajo nuevo (fuera del repositorio): `image_xscale = self[13]`, dos `draw_sprite_ext` (el segundo desplazado por
  `floor(random(m) - m/2)` con `m = min(self[724], self[3])`, las mismas integradas `random` y `floor` en el mismo orden) y
  `debugDraw`, que solo dibuja con `global[177] > 0.5` (entonces la traducida). Capturas con `--det 7` identicas con y sin el atajo.
- **Vita (segunda)**, `rmChurch12` 600 frames: perdidos **23.3 -> 1.7 %**, dibujo 9.0 -> 7.6 ms, 60 pasos/s (la medida de antes llevaba
  `profdibujo` y `frameslentos` activos, que cuestan algo).
- `vita-elf-create` volvio a caerse (0xC0000374) con el atajo nuevo, con las mismas 0x6d58 entradas `.ARM.exidx`: depende de la
  disposicion. Resuelto subiendo `vs_pad_probe` (sin AOT) de 28672 a 32768.

## Rendimiento: lamparas y campanas de rmCourtyard (02-12-2026, tarde)
- Perfil en la Vita: sin un evento dominante; `oMain_Draw_77` (HUD) 1.5 ms, `stage2_lamp_Draw_0` (11) 0.9, `oBellFx_Draw_0` (20) 0.8.
- Dos atajos nuevos (fuera del repositorio): `oBellFx_Draw_0` (mezcla aditiva y un `draw_sprite_ext` con las integradas) y
  `stage2_lamp_Draw_0` (mezcla aditiva y tres `draw_sprite_ext`: halo 707 con escala `+ self[888]` y alfa / 4, el sprite y otro con
  escala `+ self[887]`). Capturas con `--det 7` identicas con y sin cada uno (`VS_SINATAJO=BellFx`, `=stage2_lamp`).
- **Vita (segunda)**, `rmCourtyard` 600 frames sin perfiladores: 0 % perdidos, CPU 12.6 ms de media (max 14.1), dibujo 8.7 ms.
  La medida anterior (7 %) llevaba `yycperfil` activo; la ultima limpia (p23, 400 frames) ya daba 0 % con 13.7/14.8 ms: la mejora
  real es ~1 ms de margen, no la caida de perdidos.

## Rendimiento: recorrido amplio y prensas de rmChurch14 (02-12-2026, tarde)
- Recorrido de 187 salas en la Vita (300 frames cada una), sin las 40 con jefe, disparador de jefe o puerta de niebla (detectadas en
  PC por los objetos de cada sala; los efectos con "Boss" en el nombre no cuentan). Sin fallos. Unica sala lenta de verdad:
  `rmChurch14` (54 pasos/s, logica 14.8 ms). 19 salas pierden 16-21 % de frames con solo 8-10 ms de CPU (muchas con niebla a pantalla
  completa): pendiente, no es logica.
- `rmChurch14`: `oPress_Step_0` x26 seguia en 14.6 ms con el atajo del bucle de `collision_line`. Mejora del atajo (fuera del
  repositorio): las dos salidas del bucle (romper, sonar) exigen la condicion C (`self[723] == 0` y `self[288]` impar); sin C el
  bucle siempre llega a la ultima vuelta y solo cuenta su primera `collision_line`, asi que se salta alli directamente (1 prueba en
  vez de ~480). Capturas con `--det 7` identicas a la traducida sin atajo (`VS_SINATAJO=oPress`).
- **Vita (segunda)**, `rmChurch14` 600 frames: **54 -> 60 pasos/s**, perdidos 50 -> 0.3 %, logica 14.8 -> 9.1 ms.
- Las ~19 salas con 16-21 % de perdidos y poca CPU (`rmCity01/02`...): no es logica ni un objeto concreto. En `rmCity01`/`02` (Vita, 600 frames)
  un frame de cada 6 tarda ~14,6 ms en dibujarse, ~10 ms de ellos en la fase de GUI; ningun objeto del Draw GUI (ni Begin/End) pasa de
  1,5 ms, asi que es espera a la GPU (el registro la marca GPU-bound, 10,3 ms de espera). El relleno de quads es pequeno: ~2,5 pantallas
  por frame (1,6-1,9 del Post Draw de `oMain`, 0,4 de `parallax_ob2`). Causa sin resolver; no es el relleno de pixeles de los sprites.

## Textos en blanco y menú de trucos ilegible en la Vita (02-12-2026, noche) ✅ visto en la Vita
- **Síntoma** (el usuario, jugando): sin letras en ningún sitio ("A:  S:" sin "Confirm"/"Cancel", cuadros de diálogo con garabatos) y el menú
  TRUCOS sin opciones legibles. Solo se veía el texto fijo del código (`v1.07`, `©2010-2021 Bombservice`, cifras).
- **Causa 1:** `ux0:data/momodora/game/` solo tenía `music/`; faltaba `language/*/sentences.msf` (los textos del juego, que lee el propio juego).
  Con una cadena vacía la fuente no tenía nada que dibujar. Diagnóstico con un registro temporal de cada cadena distinta (0 glifos sin
  mapear en la Vita, pero cadenas vacías). Arreglo: subir `language/` (11 idiomas, 468 KB) y `game.ini`; `tools/mixta/subir_datos.sh` ya los sube.
- **Causa 2:** los menús del runner (TRUCOS, MODS, contador) usan la fuente 0 del juego con escalas pensadas para la de Valdis (~40 px de
  alto); la de Momodora mide ~12 px y salían de 3–5 px. `overlayText` ahora escala la letra a la altura prevista cuando es Momodora.
- Capturas de la Vita (pausa con "EQUIPMENT", "A: Confirm  S: Cancel"; TRUCOS con "Modo dios", "Ir a sala", "Mostrar rendimiento", "Cerrar").
- **Campanas:** el golpe funciona en la Vita (suena, sale la ayuda y el aviso "Pray" al ponerse delante); lo que parecía fallo era el cuadro de
  texto en blanco. Falta comprobar que se guarda la partida (sin tocar la partida del usuario).
- **Pausa:** `instance_deactivate_all` no se respetaba (el mundo seguía corriendo con los sólidos invisibles y Kaho caía): ahora las
  instancias desactivadas no ejecutan eventos, ni se dibujan, ni aparecen en colisiones. Probado en PC (rmForest05, rmChurch12); en la Vita
  la pausa abre y cierra sin fallos, pero no se probó caminando después.
- Herramientas: `keys.txt` acepta botones del mando (`at F 265` = Start) y `pos SALA RETRASO X Y` (mueve a Kaho); `VS_BUSCAR=Objeto` lista
  las salas con ese objeto. Botones del agente: `L` y `R` (no `L1`/`R1`).

## Campanas que no guardaban: `event_inherited` en eventos de colisión (02-12-2026, noche) ✅ visto en la Vita
- Síntoma: golpear una campana (`oSaveBell`) no guardaba. `oSaveBell_Collision_4` empieza con `event_inherited` y solo sigue si
  `self.var#0x48 > 0`; esa casilla la pone `enemyHit`, que llama el `oEnemy_Collision_4` del padre (`oSaveBell` hereda de `oEnemy`).
- Causa: el runner ejecutaba los eventos de colisión con `call(e.code, …)` sin apilar el evento en `evStack`, y `event_inherited`
  (que busca el evento del padre con esa pila) volvía sin hacer nada. Los demás eventos sí pasaban por `fireEvent`, que la apila.
- Arreglo: `runtime.cpp` apila `{dueño, EV_COLLISION, objetivo}` alrededor de la llamada. En PC y en la Vita: tras el golpe,
  `[juego] Creating save file` ~11 frames después y el `slot1.sav` pasa a `rmForest05`. Afecta a todo evento de colisión que herede
  (enemigos, interruptores, palancas): conviene revisar el primer jefe (ciempiés) con esto.
- Herramientas de prueba nuevas: `save/logcol_XX` (texto: objeto; anota sus colisiones, como `VS_LOGCOL` en PC), `save/verinst_XX`
  (objeto cuyas instancias se anotan por frame, como `VS_VERINST`), y los botones del mando de `keys.txt` (256+N) ahora llegan en la
  Vita: la lectura del mando pisaba `gpBtn` antes de `inputBeginFrame`; `keysApplyPad` los reaplica tras leerlo.
- La partida del usuario se copió antes (`work/vita_save_copia/antes_campana/`) y se restauró después (verificada con `cmp`).

## Salas con "estela" del fondo (rmForest12B y similares) (02-12-2026, noche) ✅ visto en la Vita
- Síntoma: en salas sin fondo dibujado (cuevas negras como `rmForest12B`) lo que se movía dejaba rastro: columnas amarillas y
  naranjas que parecían fuego o humo, y la protagonista "desfasada".
- Causa: esas salas tienen `drawbg 0` (no dibujar color de fondo) pero `flags 3` (vistas + "Clear Display Buffer with Window
  Colour"). GMS 1.4 borra igualmente con el color de ventana (negro); el runner solo borraba con `drawbg`.
- Arreglo: `Game::clearWindow` (flag 2 sin el 4) y `gfx::clear(0)` al empezar cada vista. Diagnóstico: `VS_SALAINFO=sala`.

## Salas que esperaban a la GPU: escenas por frame de las superficies (03-12-2026) ✅ visto en la Vita
- **Diagnóstico** (Vita PCH-1010; `rmCity01/02`, `rmCity10B`, `rmGarden02`, 600 frames): normal 18–20 % perdidos con el dibujo a ~15 ms en
  1 de cada 6 frames; con `save/sindibujo` = `oMain:77` (nuevo formato `OBJETO:SUBTIPO`, solo el Post Draw) **0 % perdidos**, pero pantalla negra:
  ese evento es el que lleva `application_surface` a la pantalla. Dentro, `with (oWater)` copia un trozo de `application_surface` a la superficie
  del reflejo y luego se vuelve a dibujar en `application_surface`. `oWater` es el único objeto común a las 4 salas que no está en las rápidas.
- **Causa:** vitaGL crea los render targets de las superficies con 1 escena por frame (`vglSetupRenderTargetScenesNum`, por defecto 1, 1); la
  segunda escena del mismo frame sobre `application_surface` esperaba a que la GPU terminara la primera.
- **Arreglo:** `vglSetupRenderTargetScenesNum(1, 4)` antes de `vglInitExtended` (`save/escenasfbo` con 1..8 lo cambia; se anota `[gfx] escenas por
  frame`). Las 4 salas: 0 % perdidos, dibujo máx. 14,5–15,3 → 3,8–5,0 ms, imagen igual. Recorrido de 187 salas: >1 % perdidos 27 → 9, media 2,38 → 0,31 %.
- Herramienta: `tools/mixta/vita_medir.sh AGENTE ETIQUETA SEGUNDOS [instalar|no] LOCAL:NOMBRE...` (sube archivos de prueba, lanza, baja el
  registro y deja los archivos como `_off_ETIQUETA`). El agente no sube archivos vacíos: usar uno con contenido.
