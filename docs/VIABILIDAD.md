# Momodora: Reverie Under the Moonlight → PS Vita · Viabilidad (30-11-2026)

## Copia analizada (build de Windows)
- Steam App 428550, depot 428551, buildid 7613706.
- `MomodoraRUtM.exe` SHA-256 `A1865AA166E63C482CBE3188F0F8C729AEBCAC8AB2949CB4B42F7E1EE33B2AEF`.
- `steam_api.dll` con firma válida de Valve. El `.exe` no tiene sección `.bind` (SteamStub).
- `data.win` incrustado en el offset 9417748 (27 479 926 bytes), copiado a `work/data/`.

## Medido en el PC
| Dato | Valor |
|---|---|
| Motor | GameMaker Studio 1.x, bytecode 15, **YYC** (`CODE`, `VARI`, `FUNC` vacíos) |
| Lógica | x86 de 32 bits en `.text` (~7,8 MiB). Hay nombres `gml_*` (2669 de objeto, 506 de script, 778 de sala) |
| Recursos | 815 objetos, 273 salas, 931 sprites, 209 sonidos, 6 fuentes, 1 path |
| Vista | 320×240 en 273 salas, 60 pasos/s |
| Texturas | 10 páginas, máx. 2048×2048, 77,0 MiB en RGBA |
| Audio | 15,0 MiB incrustado + 25 pistas en `music/` (38,5 MB) |
| Shaders | 9, con fuente GLSL ES |
| Por sala | máx. 127 instancias colocadas, 2160 tiles |

Nada de esto se ha probado en la Vita.

## Bloqueo
Sin bytecode no sirven el runner propio de Valdis (intérprete/AOT) ni YoYo Loader (su tabla: PC YYC = No).
No es un problema de potencia: los recursos son holgados para la Vita.

## Rutas
1. **Comprobar las builds oficiales de Linux (depot 428552) y macOS (428553).** Si alguna usa bytecode: runner propio. Sin comprobar.
2. Recompilación estática x86 → C → ARM, con runtime propio. 1:1 en principio, trabajo grande, resultado incierto; el VPK no se podría compartir.
3. Reescribir la lógica a mano: no garantiza 1:1.

## Gráficos
vitaGL (el origen es GL ES/D3D9 2D; no es Vulkan, así que vkvita no aplica).
Escalado: 2× = 640×480 (píxel exacto) o 725×544 (llena el alto, píxeles desiguales).

## Pendiente de decidir
- 30 o 60 fps (recomendado 60: es el ritmo original).
- Filtro «Togsvik»: una búsqueda no encontró nada con ese nombre; no se implementa sin saber qué es.

## Build de Linux (depot 428552), revisada
- `assets/game.unx` SHA-256 `22600FB54914DC20F3E8FBD2B52DF1AE380D7B1719AEEFCC76534BF20643C91D`; ejecutable `194F6A7108D07759379EECA56FD463A069A3D31B9A769B980F8992A26E2F3938`.
- **También YYC** (`CODE`/`VARI`/`FUNC` vacíos). Ruta 1 descartada para Linux. macOS (428553) sin comprobar.
- ELF x86 de 32 bits, `.text` 12,96 MB. Sin `.symtab`; hay nombres `gml_*` como texto (2671 de objeto, 506 de script).
- `.eh_frame_hdr` describe 13 587 funciones: sirve para delimitarlas.
- `.dynsym`: 420 funciones importadas (libc, OpenGL, OpenAL, X11...).

### Ruta propuesta (sin probar)
Recompilar estáticamente el ejecutable de Linux entero (runtime de GameMaker incluido) a C → ARM y
reimplementar en la Vita solo las funciones importadas que se usen. Evita escribir un motor GameMaker.
Riesgos: saltos indirectos, FPU/SSE, excepciones C++, hilos y, sobre todo, coste de CPU en el Cortex-A9.
Primera prueba antes de comprometerse: recompilar una parte representativa y medir en la Vita.
El código generado es derivado del juego: ni al repositorio ni a un VPK compartido.

## Prueba de traducción (30-11-2026)
- `objdump` sobre el ELF de Linux: 2,81 M instrucciones x86 en 13 586 funciones; 159 mnemónicos (100 cubren el 99,99 %); 6,8 % SSE, 1,0 % x87; llamadas indirectas 1,0 %, saltos indirectos 0,1 %.
- 4 funciones hoja (vector, matriz, punto en triángulo, rejilla; 407 instrucciones) traducidas automáticamente a C (`tools/poc.py`).
- 🖥️ Original x86 frente a traducción en PC: **20 000 casos, 0 diferencias de bytes** (incluye NaN, infinitos, denormales).
- VPK de medida `build/poc/b/momopoc.vpk` (TITLEID MOMO00001) listo. ⚠️ Sin medir en la Vita: la .34 no responde por red (ni ping ni puertos 1337/8847/8848).
- Falta: llamadas entre funciones, saltos indirectos, x87, excepciones, funciones importadas; y el coste real en el Cortex-A9.

## Medido en la Vita (30-11-2026, PCH-1101, CPU 333 MHz sin overclock)
- ✅ Las 4 funciones traducidas: **20 000 casos, 0 diferencias de bytes** frente al x86 original (VPK `momopoc-06`).
- Hallazgo: la Vita arranca con FPSCR 0x03000000 (FZ: denormales a cero; DN: NaN por defecto). Con eso fallaban 3037 casos.
  Solución: FPSCR sin FZ/DN en los hilos que ejecuten código traducido, `-fno-tree-vectorize` (NEON siempre es FZ)
  y reglas de NaN de SSE en un camino frío (`x86nan`: primer operando NaN, luego el segundo, si no 0xFFC00000).
- Tiempos por llamada, un núcleo, traducción sin optimizar [CPU-bound]: matscale 0,56 µs (51 instr. x86, ~5,6 ciclos/instr.),
  pointtri 1,12 µs, gridfill 3,08 µs, meshcenter 13,3 µs (bucle).
- El código YYC parece compilado sin optimizar (todo pasa por la pila): margen para optimizar la traducción.
- ⚠️ Aún no se sabe cuántas instrucciones x86 ejecuta el juego por frame: es lo que decide si llega a 30/60 fps.

## Prueba 2: llamadas, memoria global, double y x87 (30-11-2026)
- `tools/x86db.py` (base de datos del desensamblado), `tools/xlat.py` (traductor), `tools/xlrt.h` + `xlcore.c` (runtime),
  arnés nativo x86 sin libc que carga la imagen del ELF en sus direcciones reales (generado por `xlat.py gen`).
- Cobertura con lo implementado: **62,6 % de las instrucciones** traducibles (11 179 de 13 586 funciones); lo que falta es
  casi todo llamadas a la libc/libstdc++ (`new`/`delete`, `fmod`, `strlen`, `memcpy`...), que el runtime de la Vita implementará.
- Llamadas indirectas por tabla dirección→función; `switch` leyendo la tabla de saltos de la imagen; landing pads de excepciones
  fuera del flujo normal (no se traducen; `_Unwind_Resume` = fallo).
- x87: solo mueve valores devueltos (25 898 `fstp`, 425 `fld`): anillo de 8 registros, exacto.
- 🖥️ PC, 300 raíces (699 funciones, 30 121 instrucciones), 3000 casos con memoria aleatoria: **841 casos válidos idénticos
  (registros, x87 y hash de 5,9 MB de memoria escribible), 0 distintos**. El resto falla en ambos lados (punteros basura).
- Error del arnés encontrado y corregido: una función lee su dirección de retorno y el original escribía en la memoria del arnés.

## Siguiente: coste por frame (pendiente de permiso)
Ejecutar la build de Linux en WSL bajo valgrind (callgrind) con Xvfb para contar instrucciones x86 por frame en salas reales.
Necesita paquetes i386 (libc, libstdc++, Mesa, OpenAL, X11, curl), xvfb y valgrind vía `apt` (contraseña de sudo del usuario),
y un sustituto de `libssl/libcrypto 1.0.0` (Ubuntu 26.04 ya no los trae). Steam: probar primero sin cliente.

## Build de macOS (depot 428553), revisada (30-11-2026)
- Descargada por el usuario con `download_depot 428550 428553` (52 archivos; queda en la carpeta `content` de Steam).
- `game.ios` (27 488 466 bytes): **también YYC** (`CODE`, `VARI`, `FUNC` = 0). Las tres plataformas de Steam son YYC: no hay bytecode.
- `MomodoraRUtM.app/Contents/MacOS/MomodoraRUtM`: Mach-O i386 **con tabla de símbolos completa** (44 351 símbolos definidos):
  - 3955 funciones `gml_*` con nombre y tipo C++ (`gml_Object_oPlayer_Create_0(CInstance*, CInstance*)`,
    `gml_Script_approach(CInstance*, CInstance*, YYRValue&, int, YYRValue**)`), las mismas que en Linux.
  - Todo el motor de YoYo con nombre: `F_*` (funciones GML integradas), `GV_*` (variables integradas), `GET_RValue`, `Graphics::*`, `SoundHardware::*`...
  - Lista en `work/mac/simbolos.tsv` (`tools/macsyms.py`). Derivado del juego: no se publica.
- Sirve para: saber qué hace cada función del motor (emparejando Linux ↔ Mac) y qué funciones del motor llama la lógica, con sus firmas.

## Reparto del coste: lógica del juego frente a motor (🖥️ primera sala, 30-11-2026)
- Funciones `gml_*` del ELF de Linux localizadas por su tabla nombre → función (`tools/linuxgml.py` → `work/linux_gml.tsv`, 3957).
- Coste **propio** de las funciones `gml_*`: 0,09–0,17 M instrucciones por frame (**~2 %**). El resto (5,4–6,9 M) es motor de YoYo
  (incluidas las ayudas que la lógica llama para leer variables, dibujar, etc.). `tools/cgreparto.py`.
- La más cara de la lógica: `gml_Script_pal_swap_set` (0,04–0,11 M/frame).
- `0x08b78d50` (~3,4 M por frame, 55–62 % del ejecutable) la llama el propio motor (`0x08b81850` ← `0x08b3fc8b`), no la lógica. Sin identificar.
- El coste inclusivo de la lógica no se pudo separar: arrastra el dibujo por software de Mesa (los eventos Draw acaban en OpenGL).
