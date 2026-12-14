# Momodora: Reverie Under the Moonlight PSVITA — Roadmap (lo que falta)

Actualizado: 2026-12-07 (salas lentas). Antes, 2026-12-06 (jefes: ver «Jefes y gatos» en «Estado y siguientes pasos (03-12-2026, noche)»). Antes, 2026-12-03. Antes, 2026-11-30 (día 1: viabilidad; dos pruebas de traducción ✅ en la Vita; coste por frame medido: traducir todo daría ~14 fps;
la build de Mac trae nombres; **ruta mixta (motor de Valdis + lógica traducida) probada en PC con éxito**; decisión pendiente del usuario)

Leyenda: ✅ verificado EN LA VITA · 🖥️ solo probado en PC · ⬜ pendiente · 🔶 avanzado, pero queda algo · ⚠️ estimación sin medir · ❌ descartado (ruta 1) · ➡️ sustituido por las fases F1–F6

**Las tres builds de Steam (Windows, Linux, Mac) son YYC**: sin bytecode, así que UndertaleModTool solo sirve para recursos.

**Dos rutas:**
1. **Traducción completa** (la inicial): el ejecutable x86 de Linux entero (juego + motor de YoYo) a C, con las 420 funciones de
   sistema reimplementadas. Medido en la primera sala (🖥️): ~6,3 M instrucciones x86 por frame → **~70 ms** a 500 MHz ⚠️ [CPU-bound]
   (~14 fps). Haría falta ~5× para 60 fps. El 98 % del coste es el motor de YoYo, no la lógica del juego.
2. **Ruta mixta** (**elegida el 30-11**): el **runner de Valdis** (nativo, 60 fps ✅ en Valdis) como motor y solo las 3955 funciones `gml_*`
   traducidas desde el ejecutable de **Mac**, que conserva todos los nombres. Lógica ~2 % del frame → CPU estimada ⚠️ 2–6 ms + motor.
   Prueba mínima en PC: 2 eventos sobre una capa YYC en C, **26/26 comprobaciones idénticas**; 99,9 % de las funciones traducibles.
   Detalle: [RUTA_MIXTA.md](RUTA_MIXTA.md). Cifras de la ruta 1: [VIABILIDAD.md](VIABILIDAD.md).

## Versión 1.1.0 / 1.1.1 (13-12-2026)

- 🖥️ Colisiones: si un objeto tiene evento con un hijo, no se ejecuta el del padre (arregla la vida de Arsonista, Lubella 2 y Choir).
- 🖥️ `gravity`, `gravity_direction` y `friction` (bombas de Lupiar en arco). 🖥️ Funciones de texto por caracteres UTF-8 (acentos, ñ).
- 🖥️ Logros se conservan (se leían antes de conocer la carpeta de guardado).
- 🖥️ Master Quest (x2–x4) y Randomizer de enemigos normales en MENU MODS.
- ✅ Boss Rush en la Vita con la build nueva: 11 jefes sin pérdida de fotogramas relevante (0–1,2 %). ⬜ Sin medir en la Vita: muerte de la Reina (atajo: 1 de 6 partículas) y los modos nuevos.

## Convertidor en PC (1.0.1, 08-12-2026)

- `CONVERTIR.bat` genera VPK y datos desde la copia del usuario. Probado en un clon limpio en PC; ese VPK sin atajos, sin probar en la Vita.

## Versión 0.7.0, publicada como v1.0 (08-12-2026)

- El menú TRUCOS pasa a **MENU MODS**: fuera modo dios e ir a sala; maná y personajes no estaban visibles. Los archivos
  `godmode`, `infmana` y `unlockchars` solo cuentan durante una prueba automática (`monkey`, `bossrush.txt` o `tour.txt`).
- Fuentes: original, 4 del sistema y 15 SIL OFL 1.1 en `app0:fuentes` (y las `.ttf` de `ux0:data/momodora/fuentes/`).

## Jefes y cuelgue de Lubella (08-12-2026)

- **Cuelgue en `rmCity10`** ✅ en la Vita: GXM admite 48 render targets vivos y crear el 49 falla (`0x805b0027`); vitaGL no mira el error y se
  cae en el siguiente `glClear`. Los ojos de Lubella perdían dos superficies en cada cambio de sala. Ahora se liberan las superficies sin dueño
  de salas anteriores y hay un tope de 44. 60 apariciones seguidas sin caer (antes, unas 20). Diagnóstico: `VS_SURFTRACE` en PC, `fbos` en `[memoria]`.
- 145 salas en la Vita (300 frames cada una): todas a 60 pasos/s, 0 FALLO.
- Jefes en la Vita (1 500 frames, frames perdidos): `oArsonistBoss` 10,7 %, `oChoirBoss` 4,1 %; `oKnightMiniboss`, `oFennelBoss`, `oLupiarBoss`,
  `oQueenBoss1/2`, `oEdeaBoss`, `oBossMonkey`, `oMagBoss`, `oSilkBoss`, `oBossMoka` y `oLubella` por debajo del 1 %.
- `oMosquitoBoss` (3 000 frames, tres pasadas cada vez): 3,0 / 1,5 / 6,2 % → 0,4 / 0,6 / 0,5 %. Solo 1 de cada 4 particulas conserva su luz y con
  mas de 40 se quitan dos de cada tres (no es 1:1 a proposito). El "segundo lento" al entrar en `rmCells18` no existe: eran tramos del registro cortados
  al cambiar de sala (1 frame de carga de 23 ms; 3 frames en ~70 ms). Las lineas `[perf]` ahora dicen cuantos frames miden.
  Medido tambien sin el reflejo del agua (0,6 / 0,4 %) y con las barreras del jefe (0,4 / 0,6 %): sin diferencia apreciable.
  Con el mismo recorte, en pasadas posteriores: 0,6 y 1,0 %. Pruebas: `save/brquita` (objeto a quitar) y `save/brcontrol` (deja el controlador de la sala).
- `oMinibossEro`: 51,5 % → 1–11 % (mínimo 33 → 56 fps) con dibujo directo de fuegos y estelas y menos estelas (no es 1:1 a propósito; los atajos
  van fuera del repositorio).
- `oArsonistBoss`: 10,7 % → 0–0,9 % (tres combates), con el humo simplificado.
- `oChoirBoss`: 0,1 % en dos combates de 3 000 frames sin terminar. No se compara con el 4,1 % de antes: aquella prueba cruzaba el combate con la
  presentación de la sala y un segundo jefe (ahora se quita `<jefe>Trigger`). Muerte incluida (5 500 frames):
  0–2,6 % en tres combates, dos hasta vencerlo, con el peor segundo a 55–58 fps (antes 39–50). Se limitan las luces sobre la oscuridad y los iconos
  de logros se cargan antes de jugar.
- Al golpear, con muchas hojas o chispas vivas se crean menos (salvo con "Hojas al golpear: Original").
- `rmWinterForest04`: las 640 hierbas dependen de la opción de gráficos; con `gfx=3` son ~98 instancias y 0 % perdidos en la Vita.
- Ideas de otros ports por probar: enviar el dibujo desde otro núcleo, tope general de partículas.

## Salas lentas (07-12-2026)

Vita, recorrido sin perfilador, frames perdidos (antes: 300 frames; ahora: 900): `rmCastle29` 50,5 → 0 %, `rmWinterForest02` 6,0 → 0 %,
`rmWinterForest03` 18,6 → 2,0 %, `rmWinterForest04` 49,8 → 9,0 % (CPU media 17,2 → 14,5 ms; es la mas cargada: 640 adornos de hierba).
- Motor: los sprites y circulos enteros fuera de la camara o con alfa 0 no se dibujan (`VS_SINRECORTE` para comparar), descarte rapido de
  choques contra pocos objetivos (`VS_SINDESCARTE`), una sola pasada de alarmas, y Step directo de los adornos (`gPasoLote`).
- Atajos (fuera del repositorio): la hierba a mas de 96 px de la vista solo cuenta pasos (`VS_HIERBATODA`: toda), lamparas, luces y `oMiniFridaScanner`.
- PC: huellas identicas a la logica sin atajos en 7 salas con Kaho al azar (hierba entera, efectos originales); con el recorte de hierba, capturas
  identicas. Moka y Lubella, sin cambios.
- Pendiente: en `rmWinterForest04` la fase de choques media ~2,1 ms antes de la ultima mejora, que apenas bajo la media; falta repetir el perfil.

## Estado y siguientes pasos (03-12-2026, noche: lo que reportó el usuario jugando)

- **Escaleras de Karst City (`rmCity02`)** ✅ en PC: la colisión precisa (`PtXf::test`) dejaba fuera la última columna y la última fila
  de cada máscara (`px > r` con centros de píxel): la esquina de cada escalón no chocaba, Kaho subía un frame tarde y en la unión de dos
  tramos se quedaba clavada o caía. Con la partida del usuario, el original (Linux, M4) y el runner suben igual (519 frames idénticos y la
  misma salida a `rmCity01`). Regresión M4 de `rmForest01`: x/y/hsp/vsp idénticos. ✅ Probado por el usuario en la Vita (06-12).
- **Edea («jefe ciempiés», `rmForest17`)** ✅ en PC: no era colisión. Edea es el único objeto del juego que usa *paths* de GameMaker y el
  runner no los tenía (`path_start` vacío, el chunk PATH sin leer): se quedaba en su sitio y solo atacaba. Ahora: `vsdata/paths.bin`
  (`convert_vsd.cpp` o `tools/mixta/exportar_paths.py`; lo sube `subir_datos.sh`), variables `path_*`, `path_start`/`path_end` y el
  avance por paso (CPath de GMS 1.4: curva suavizada, acciones al final, evento Other 8). Con una partida sin el evento 14 que arranca en
  `rmForest17`, el runner y el original muestran la misma pelea (mismas posiciones y Kaho muere en el mismo frame sin tocar nada).
- **Huella de la pelea con Edea (M4):** `huella_orig.py` traza además otro objeto con `M4_OBJ2=gml_Object_X_Step_0` (`huella2.txt`).
  Edea (`oEdeaBoss`) y su cuerpo (`oPPBody`) siguen el path del original a la centésima, curva incluida, hasta que eligen ataque: sus
  scripts (`edea_2..4`) usan `random`/`irandom` y las dos partes siembran con el reloj, así que a partir de ahí cada pasada es distinta
  (en el runner Kaho recibía un golpe en una pasada y en otra no). Para comparar combates 1:1 hace falta fijar la semilla en los dos
  lados (en el original, interceptando `randomize` desde el trazador).
- **`pointInInstance`** (`position_meeting`, `collision_point`/`line`): caja de `left` a `right + 1` como `CInstance::Collision_Point`
  del original. Queda distinto del original: el original redondea punto e instancia con `lrint`, rota con el signo contrario, y su
  `collision_line` recorta el segmento a la caja y recorre la máscara (`PreciseCollisionLine`) en vez de muestrear puntos. En Momodora
  `collision_line` solo lo usan las prensas y un esqueleto, y `collision_point` nadie; las paredes de Kaho van por `place_meeting`.
- **Paredes atravesables:** ✅ ya no se atraviesa nada (usuario en la Vita, 06-12); era la misma causa que las escaleras.
- **TRUCOS:** la fuente original del juego es la mejor; se deja así y al final del proyecto se quita la opción de fuente.
- **Calidad gráfica (opción `gfx` del juego, variable global 76):** la leen `oMain_Draw_77` (shaders de color por zona y el reflejo del
  agua, que copia `application_surface`) y varias partículas. Medido en la Vita (recorrido de 900 frames, mismo VPK, solo cambia
  `gfx` en `config.ini`): `rmForest15` 16,0 % → 15,3 % perdidos, `rmWinterForest03` 26,4 → 27,3 %, `rmChurch14` 0 → 0 %; CPU
  media igual (15,1/15,0; 15,4/15,7; 12,8/12,8 ms). En esas salas lo que pesa es la lógica (~8 ms), no lo que quita Low: poner Low por
  defecto no arregla los fps. Falta saber en qué sala vio el usuario la mejora. `rmCity02`, `rmChurch12` y `rmCourtyard` ya van a 60 en
  High (0 / 2,1 / 0 % perdidos).
- **Partida de la Vita cambiada (tarde del 03-12):** `slot1.sav` avanzó (+4 min, eventos 58/175, objeto 6 equipado; la anterior está en
  `save/respaldo/2`). Con ella `rmForest15` tiene ~230 instancias en vez de ~720 y las cifras de arriba ya no se pueden comparar. Mismo
  recorrido con la partida nueva: `rmForest15` **0,0 %** perdidos, `rmWinterForest03` 2,7–8,9 % (varía entre pasadas), `rmChurch14` 0 %;
  sin ningún atajo nativo: 0,1 % / 31,6 %.
- **Atajos de partículas** (`stage1_particle`, `stage1_background_particle`, `forest_leaf_particle` Draw; fuera del repositorio): idénticos
  en PC (capturas y huellas), pero en la Vita sin ganancia apreciable (2,7 % sin ellos frente a 8,9 % con ellos en `rmWinterForest03`,
  dentro del ruido). Se dejan desactivados.
- **`vita-elf-create` vuelve a caerse (0xC0000374)** con cambios pequeños y sin relación (un atajo, unas líneas en `main_vita.cpp`), con el
  mismo `.ARM.exidx` (0x6d58) y aunque se filtren las reubicaciones relativas (`vita_relfiltro.py`: sigue cayéndose). Es corrupción de
  memoria de la herramienta según el contenido del binario. Se esquiva cambiando la forma del código; arreglo de verdad: otra versión de
  vita-toolchain (descarga: pedir permiso al usuario).
  04-12-2026: compilada la ultima vita-toolchain (ae84811, en `work/vita-toolchain`, fuera del repositorio; libelf 0.8.13 y
  libyaml a mano con MSYS2). Desde la version del SDK (c527abce) no hay arreglos de memoria en `vita-elf-create` y da la misma
  salida byte a byte. El fallo ya no se reproduce con el codigo actual (ni con los cronometros por script ni con tablas de
  desenrollado), asi que `build/vita` usa una variante con bytes de guarda tras cada bloque de memoria
  (`-DVITA_ELF_CREATE=.../vita-elf-create-guard.exe`, `work/vita-toolchain/guardmalloc.c`): si vuelve a pasar, el registro de
  compilacion dice que bloque se desborda y desde donde se reservo (`[guard]`).
  06-12-2026: con la variante de guarda sale un error claro (`Cannot allocate 3944 bytes ... segment 1 overlaps`) y luego se cae: sus datos
  van entre el código y los datos, alineados a 64 KB, y si el código acaba justo antes de ese límite no caben. Arreglado con
  `-Wl,--defsym=__sce_headroom=0x2000` (lo admite el script de enlazado del SDK). Es probable que fuera también la causa de las caídas
  anteriores; no comprobado.
- **Prueba de estrés de enemigos en la Vita** (`save/stress.txt` de Valdis, con `godmode`; `work/m4/vita_cfg/estres*.sh` respalda y
  restaura las partidas): en `rmForest02` con Kaho pulsando al azar (`monkey`, hay combate) el límite es **~16–20 enemigos** a 60; con 32+
  se pierde la mitad de los frames o más (lógica 10–12 ms). **Sin combate, 40 enemigos van a 60 sin perder frames** (lógica 6,5 ms): lo
  caro es pelear (`oPlayer_Step_1` al atacar pasa de 4 ms, efectos de golpe, dagas de los imps), no el número de enemigos.
- `place_meeting` medido en la Vita (`save/pmstat`): ~0,5 ms por frame en total, no los 2,4 ms del perfilador general (cronometrar cada
  integrada lo infla). Excepción: contra `oPoison`, 70–180 µs por llamada (pendiente).
- **Capa y motor más rápidos** (huellas idénticas en PC con el banco repetible `work/m4/bench_estres.sh`): ordenación por objeto con
  cubetas en `orderedAlive`, el diagnóstico `[raro]` sin reordenar en cada frame, y en la Vita la capa sin comprobar límites (como la
  lógica traducida). Estrés sin combate en la Vita: lógica con 16 enemigos 3,7 → 3,2 ms, con 40 enemigos 6,5 → 5,6 ms (−8 a −14 %).
- **Combate** (03-12-2026). Cronómetro inclusivo por script en PC (`YYC_PERFIL`, `[yycperfil] scripts`; envoltorios `--wrap`): lo que
  crece con los enemigos es su física, `stepPhysics` (~140 µs por llamada en la Vita) y `stepGravity` (~42 µs); al morir sueltan
  monedas (`oMoney`), que usan la misma física. Atajos nativos (en `atajos_juego.inc`, local) de `platformMeeting` (la mitad del coste de
  `stepPhysics`) y `stepGravity` (con `approach` en nativo), cada uno con su modo de comparación (`VS_PMTCOMP`, `VS_SGCOMP`: 0
  diferencias en >50 000 llamadas) y huellas idénticas en los tres bancos (combate, sin combate, `rmChurch14` con plataformas). PC
  en combate: lógica 0,68 → 0,53 ms. Vita con 36–40 enemigos en combate: lógica 8,2–9,9 → 7,3 ms y frames perdidos 18–41 % → 8–10 %;
  el límite pasa a ser el dibujo. El modo `monkey` a veces saca a Kaho de la sala (ruido en las medidas).
  Después, `stepPhysics` entero en nativo (rampas, `with (oPlatform)`, entrada y salida del agua; `VS_SPHCOMP`: 0 diferencias en
  80 000 llamadas; huellas idénticas en los tres bancos): 4–5 veces más barato en PC. Vita sin combate: lógica con 40 enemigos
  5,6 → 4,6 ms, con 16 3,2 → 2,7 ms; en combate, con 20–28 enemigos 5,9–6,2 → 4,5–4,8 ms. Desensamblado legible con
  `work/m4/dis_*.txt` (`tools/m4/macdis.py` + `tools/m4/yyclift.py`; la salida deriva del juego: solo en work/). Pendiente: `oPlayer_Step_1` (1–3 ms por frame en la Vita, picos de 10 ms al atacar, sin un script dominante: es su propio
  código), `oFxProjectile_Draw` (~0,11 ms cada uno). En la Vita, los cronómetros por script vuelven a tirar vita-elf-create: solo en PC.
  **Veneno (04-12-2026)**: los picos de 4–10 ms de `oPlayer_Step_1` eran `place_meeting(…, oPoison)` (Kaho y cada enemigo, ~15
  llamadas por frame): al desvanecerse, `oEnemyPoison` pasa a la máscara `sNothing` (32×32, precisa y sin ningún píxel) y cada
  cruce de cajas se probaba píxel a píxel entero sin chocar (56–411 µs por llamada en la Vita, hasta ~3 ms por frame). Ahora cada
  máscara guarda la caja de sus píxeles puestos (`Mask::bounds`) y `PtXf::rowRange` solo prueba ahí; una máscara vacía no choca
  nunca. Mismo resultado (`VS_COLCHECK` sin diferencias, huellas idénticas). En la Vita: 4–28 µs por llamada; sin perfilador y con
  combate, 32 enemigos 0 % de frames perdidos (antes 8,2 %), 36 enemigos 6,8 % (antes 24,6 %), lógica 4,6–5,8 ms (antes 6,6–8,2).
  `oPlayer_Step_1` sigue en ~1,0–1,5 ms: ~10 000 instrucciones x86 por frame repartidas por todo el evento (517 KB de ARM), sin una
  parte dominante; abaratarlo exigiría portar el evento entero.
  **Jefes y gatos (04-12-2026, capturas del usuario):** (1) Moka/Lubella en `rmCity10` a 15–20 fps: las barreras (`oFogGate`)
  dibujan cada una TODAS las particulas `oFogGateFX` (~900) tres veces: 4 puertas = ~11 000 sprites por frame. El atajo
  `natFogGateDraw` graba los quads de la primera puerta (`gfx::quadRecord`) y las demas los repiten (`gfx::quadReplay`): en PC
  capturas y huellas identicas con y sin repetir (`VS_SINCACHEFOG`; en la Vita `save/sincachefog`). Vita, Moka con la partida de
  `work/m4/saves`: 18 → 35 fps, dibujo 42 → 17,6 ms, logica 13,6 → 10 ms. Despues: `oFogGateFX_Step` y `oFogGate_Step` nativos
  (huellas identicas, el original guarda el id creado en `self[0x57]`); la primera puerta solo graba (`quadRecord(.., true)`,
  `gfx::quadsRecord` sin pasar por el lote) y todas dibujan de una vez desde un VBO subido una vez por frame (en PC por el lote:
  dibujar desde otro arreglo salia mal con el driver). Vita: barreras 42 → 4,2 ms, **56–58 fps** en las fases normales.
  TRUCOS > "Barreras de jefe" (Original exacto / Una pasada / Ligeras / Solidas, `mods.ini fog=`): ahorran <=1,5 ms.
  Orbes y bombas (05-12): atajos nativos de `MokaOrb1` (Draw, Step), `MokaBomb_Step`, `oFxDarkExplosion` (Create, Step) y
  `oEnemyCurse_Step`, con huellas identicas en PC. Las bombas se fuerzan con `VS_BRCREA` o `save/brcrea` ("DT:OBJETO:N:CADA",
  crea instancias junto al jugador en el Boss Rush de prueba). `VS_HASHDUMP=frame` vuelca la huella de cada instancia. Vita:
  orbes 29 → 44–47 fps, frame de explosion 30–85 → ~22 ms, bombas con orbes 33–40 → 40–45 fps. TRUCOS > "Orbes de jefe"
  (Original / Agrupados, `mods.ini orbes=`): capas normales y brillos en dos tandas, lotes 85 → 20, orbes 46–51 fps; solo cambia
  como se pisan dos orbes solapados. Coste por instancia (05-12, huellas y capturas identicas en PC): seno/coseno del ultimo
  angulo guardado por instancia y `fmod` solo fuera de [0, 360); los eventos de dibujo especiales buscan el evento por objeto y no
  por instancia; `gfx::quad` calcula el alfa una vez y escribe los 6 vertices de golpe; `oFxDarkExplosion_Step` toca los campos
  de la instancia directamente. El HUD dibujaba cada frame la superficie de la pantalla sobre si misma en su sitio (sin efecto):
  ahora se omite (`VS_SINAUTOCOPIANULA` para comparar), y las integradas ya no crean un `std::string` por llamada. Vita: el bache
  de la pelea con muchas instancias (tras "Ending at"; no es la muerte de Moka) 24–27 → 40 fps; estres de ~1000 explosiones
  39 → 42–45; `oMain_Draw_77` 1,99 → 1,80 ms. Falta para 60 estables: el dibujo en calma ya es ~10,5 ms (barreras 4,3),
  `oMain_Draw_77` 1,8 ms (traducido, ~3200 lineas: portarlo no compensa), `oPlayer_Step_1` 1,2 ms; Lubella pierde
  14,6 % de frames y el caballero 2,0 %. Grabar las barreras (~3,0 ms) no baja leyendo la casilla una vez por particula (06-12).
  **Recorte por camara (06-12):** 2 de cada 3 particulas de las barreras caian fuera de la pantalla; ya no se graban
  (`gfx::cameraRect`, `VS_SINRECORTEFOG` para comparar; huellas y capturas identicas en PC). Vita: Lubella (444 MHz) barreras
  2,6 → 1,1 ms y frames perdidos 14,6 → 2,4 %; Moka (casi toda a 500 MHz) 4,9 → 2,1 ms y 34,9 → 15,7 %. Quedaban tirones
  de logica de 40-50 ms con Moka.
  **Tirones de Moka (06-12):** al estallar las bombas se crean ~950 `oFxDarkExplosion` en un frame; cada instancia reservaba una
  tabla dispersa de 3 KB y las listas por objeto se rehacian con cada bomba. Ahora las variables van compactas por objeto y las
  altas se anaden a las listas. PC: ese frame 3,6 → 1,6 ms, huellas identicas. Vita: logica maxima 47,6 → 23-26 ms (dos pasadas;
  la de antes casi toda a 500 MHz). Otro tiron aparte: una pagina de textura se leia de la tarjeta en plena pelea (dibujo 41-109 ms); las 10
  paginas (20 MB) se cargan al arrancar (`gfx::preloadAll`) y el dibujo maximo queda en 21 ms. El registro anota `[tiron]` si la
  logica de un paso pasa de 25 ms. Sin resolver: Moka sigue perdiendo frames (19-24 % en estas dos pasadas; la pelea es
  aleatoria) y la pasada de Lubella con `preloadAll` no dejo registro.
  **Barreras "Minimas" (06-12, idea del usuario; por defecto, `mods.ini barreras=4`):** una particula viva por celda en vez de cinco, ninguna
  fuera de la vista y un dibujo por particula en vez de 3 x puertas. PC con Moka: 918 → 73 instancias, logica 0,48 → 0,27 ms, dibujo
  1,04 → 0,75 ms. Con Original, huellas identicas. Vita: barreras ~2,2 → 0,27 ms; Moka 18-24 → 2,8 % de frames perdidos (cpu media 12,7-13,5 → 9,3 ms, una pasada); Lubella 1,6-2,4 → 3,2 %, sin mejora (pelea aleatoria). `oFogGate2` (otra barrera) no esta cubierta.
  **Hojas al golpear (06-12, idea del usuario):** cada golpe acertado creaba 9 `oFxLeaf` y 27 `oTween`. Vita: 0,33 ms por hoja y frame
  (dibujo 0,19 + tres animadores 0,14). TRUCOS "Hojas al golpear": Original (9), Menos (4, por defecto), Minimas (2); con Original,
  huellas identicas en PC. `jump_leaf` se dibuja igual de caro (~0,25 ms cada una): pendiente abaratar `pal_swap`. Ojo: el perfilador de dibujo (`save/profdibujo`) infla mucho el coste por instancia (~9 us de mas cada una). (2) Gatos "manchados" en `rmChurch17`: `pal_swap` compara
  con umbral 5e-8 y en la Vita se compilaba en `mediump`; con `highp` (solo ese shader) los gatos salen como en PC (visto en la
  Vita). El gato morado con manchas naranjas tambien sale en PC: es su paleta. (3) Caballero (`rmChurch14`): logica y dibujo
  ~15 ms cada uno con barreras + hojas `oFxLeaf`; sin reproducir aun en PC (el modo monkey no llega a pelear).
  `tools/mixta/vita_medir.sh` sube copias con nombre unico (el agente daba por hecha una subida repetida sin escribirla).
- `vita-agent fs upload` desde una ruta local ya subida antes devuelve 0 sin dejar el archivo: subir desde una copia nueva en `/tmp` y
  comprobar con `fs list` (lo hacen `work/m4/vita_cfg/medir_*.sh`).

## Estado y siguientes pasos (03-12-2026)

- **F3: resueltas las ~19 salas que esperaban a la GPU** ✅ (Vita PCH-1010). Causa: el Post Draw de `oMain` copia
  `application_surface` al reflejo de `oWater` y vuelve a dibujar en ella; vitaGL da por defecto 1 escena por frame a los render targets
  de superficies y la segunda escena esperaba a la GPU (~10 ms). Arreglo: `vglSetupRenderTargetScenesNum(1, 4)` (`save/escenasfbo` lo cambia).
  Prueba previa: sin ese Post Draw 0 % perdidos (pantalla negra); con el arreglo y el Post Draw, 0 % y la imagen igual.
- **Recorrido amplio** (187 salas, 300 frames, VPK limpio) frente al del 02-12: salas con >1 % perdidos **27 → 9**, perdidos medios
  **2,38 % → 0,31 %**, salas por debajo de 60 pasos/s **1 → 0**, sin fallos. Ejemplos: `rmCity01` 20,9 → 0 %, `rmForest18` 19,9 → 0 %,
  `rmCells03` 19,9 → 0 %, `rmExile17` 19,3 → 0 % (dibujo máx. ~15 → ~4–5 ms).
- **Quedan (CPU):** `rmChurch14` 24,6 % (lógica 8,9 ms con el atajo; al límite, en 600 frames dio 0,3 %), `rmForest15` 7,6 % (710
  instancias, lógica 8 ms), `rmPaint12B` 7,0 % (lógica 10,1), `rmExile20` 5,3 % (picos de lógica de 13 ms), `rmPaint22` 4,0 %,
  `rmForest12B` 3,0 %, `rmForest10`, `rmCastle08B`, `rmGarden06B` (< 2 %).
- **Atajos nativos nuevos (fuera del repositorio), recorrido de 4 salas × 600 frames en la Vita:** `oBigPress_Step` (bucle de
  `collision_line`) deja `rmPaint12B` **15,8 % → 0 %** (lógica 10,4 → 2,1 ms); `updateMap` + `scrMapAchievement` (se redibuja el mapa
  entero en cada cambio de casilla: ~32 ms, un tirón de 1–2 frames en todo el juego) deja `rmPaint22` **4,7 % → 0,2 %** (lógica máx.
  33,1 → 9,6 ms). Ambos idénticos en PC (hashes, captura; `updateMap` además superficie, contador y rejilla con el mapa entero marcado).
- `stepPhysicsProjectile` (avance píxel a píxel de flechas y proyectiles, también los de Kaho): los picos de `rmExile20` eran
  ráfagas de flechas de trampa cada 200 frames (~0,7 ms por flecha). `rmExile20` **6,3 % → 1,2 %** (lógica media/máx.
  3,8/13,7 → 2,8/7,9 ms). PC: hashes y captura iguales; 8000 llamadas reales y 5600 casos preparados (sobre enemigos, 40 px,
  s43 = s44 = 1; 4225 con choque) idénticos a la traducida desde el mismo estado.
- **Runtime:** en cada fase del paso (Begin/Step/End, alarmas, teclado, fuera de sala, colisiones) se saltan las instancias cuyo
  objeto no tiene el evento sin leer la instancia (lista contigua de objetos por frame, máscara de alarmas por objeto). Hashes
  idénticos en PC (5 salas × 260). `rmForest15` **22–27 % → 21 %** (lógica 8,6 → 8,2 ms; alarmas 522 → 384 µs, End Step 184 → 111).
- **Sigue:** `rmForest15` 21 %, CPU 15,3 ms (lógica 8,2 + dibujo 7,0). Lo que queda está repartido; lo más caro corre en todas las salas:
  `oMain_Draw_77` (Post Draw, superficie de luz) 1,5 ms, `oPlayer_Step_1` (Begin Step: casi toda la fase de 1,5 ms) 1,3 ms,
  `oImp_Step`/`oMain_Step` ~0,55 ms, `parallax_ob_Draw` 0,44 ms; eventos de dibujo 4,4–5,3 ms en total.
- **Herramientas:** `tools/mixta/muestras.py` (resuelve `--sample` del runner de PC a funciones gml); en la Vita, un número dentro de
  `save/yycperfil` es el umbral de «evento lento» en µs.
- **Medido en la Vita (cronómetro de scripts, ya retirado):** de `oMain_Draw_77`, `mainDrawHUD` se lleva 0,9 ms (~40 llamadas de dibujo:
  textos, sprites, mezcla; cada una cuesta por el vaciado de lote de vitaGL); de `oPlayer_Step_1` los scripts suman ~0,4 ms y el resto
  es el cuerpo del propio evento (2300 llamadas). No hay un atajo barato: el resto de F3 queda como mejora menor.
- **F2 revisado (Vita frente a PC):** `rmForest15` sin rayos ni estela (se fue con el borrado de las salas sin fondo, 3af6ae1); Kaho
  normal en `rmWinterForest01` y `03`. La figura roja de `rmWinterForest01` es `oHellBarrier` (barrera del juego, confirmado por el
  usuario) y el rosa del `oJumpPad` es su color propio (paleta 0 de `oLightingController`, igual en PC). Sin fallos visuales abiertos.
- Nuevo para F3: `rmWinterForest03` 16,5 % perdidos en la Vita (lógica 8,1 + dibujo 7,4 ms, 613 instancias).
- **F5 (en remoto, Vita PCH-1010):** al volver del reposo el sistema deja los relojes por defecto (CPU 333 MHz): el bucle los comprueba
  cada segundo y los vuelve a poner. Probado con `save/relojprueba` (baja a 333/111 en el frame 600): `[energia] relojes restaurados
  (CPU 333 -> 444, GPU 111 -> 222)`. **Respaldo de partidas** al arrancar en `save/respaldo/1..3` (`slot*.sav` y `.ini`), solo si
  cambiaron: comprobado (copia con los mismos tamaños; el segundo arranque, «sin cambios»). El ritmo de frames ya se recupera solo tras
  una parada (> 50 ms de retraso). **Falta del usuario:** reposo real con el botón PS (la herramienta remota no puede suspender).
- `rmWinterForest03` (16,5 %): coste repartido (`oTween` x14, `oFxLeaf_Draw` 0,17 ms por hoja por el cambio de paleta y mezcla,
  `oHMovingPlat`, `oSmallLady`, `oBakgirl`); sin atajo barato.
- **Siguiente:** reposo real y sesión larga (usuario); F4 (huella en combate y guardar/cargar); (visuales); F5 (suspender/reanudar). Al final del
  proyecto, probar en las dos Vitas (PCH-1010 y PCH-1101).
- **Controles:** mapeo del usuario (5.1). **TRUCOS:** fuente y tamaño del texto al momento (la original se ve borrosa); pendiente de que
  el usuario elija en la Vita.

## Estado y siguientes pasos (02-12-2026, tarde)

- **F1 ✅ (sin jefes):** recorrido de 187 salas (las 40 con jefe, disparador de jefe o niebla se excluyen a propósito) en la Vita, sin fallos.
- **F3 en curso:** resueltas `rmChurch12` (23 % → 1.7 % perdidos), `rmCourtyard` (0 %) y `rmChurch14` (100 % → 0.3 %, 46 → 60 pasos/s) con
  atajos nativos (fuera del repositorio). **Falta:** ~19 salas (`rmCity01/02/10B/11/16B/21/22`, `rmGarden02`, `rmForest18`...) con 16–21 % de
  frames perdidos y solo 8–10 ms de CPU. Es espera a la GPU (~10 ms; el relleno de quads es solo ~2,5 pantallas). Causa sin resolver.
- **Siguiente:** (1) medir el Post Draw de `oMain` activado/desactivado en `rmCity01`; (2) repetir el recorrido amplio con el VPK limpio y
  dejar la tabla antes/después; (3) jugar a mano y reportar (F5); (4) las salas con jefe, solo si el usuario lo pide y con copia de la partida.
- **Regla:** no entrar en salas de jefe en los recorridos de la Vita.

## Estado y siguientes pasos (01-12-2026, noche)

Hecho: M1–M3 🖥️, M4 en `rmForest01` 🖥️ (idéntico salvo lo aleatorio), M5 ✅ (bosque recorrido en la Vita a 444 MHz: casi todas
las salas a 60 pasos/s; `rmForest15` 55), menú TRUCOS/recorrido/modo dios ✅, paletas ✅, tablas `switch` de Mac (incluido el cofre) ✅.

| Fase | Qué | Cómo se comprueba |
|---|---|---|
| **F1 Fallos de lógica en todo el juego** | Recorrido de las 273 salas en la Vita buscando `FALLO`/`FALTA` en el registro (el cofre solo salió jugando); revisar `rmWinterForest01/02_Create` | Registro sin FALLO, una línea por sala. **02-12:** PC 243 salas 0 FALLO; Vita 183 salas seguidas (48 → rmCastle25) 0 FALLO tras arreglar el cuelgue de GPU por framebuffers; faltan las salas 184-194 y las 0-47 de un tirón **07-12 (otra Vita, gráficos «bajo»):** 52 de las salas que faltaban, 0 FALLO y 0 frames perdidos; sin recorrer `rmCastle32`–`36`, `rmForest10B` y `rmForest17`. Lubella en llamas (`rmCity10`): 21–47 → 57–58 fps. Ojo al comparar: `gfx=3` en `config.ini` quita la hierba de `rmWinterForest02`–`04` (742 → 86 instancias en la 04). |
| **F2 Fallos visuales** | ✅ 03-12: revisados `rmForest15` y las salas de invierno, sin fallos (ver arriba). Pendiente lo que salga jugando | Capturas de la Vita frente a PC |
| **F3 Rendimiento resto de zonas** | Medir las zonas fuera del bosque; `rmForest15` 55 → 60 (`oPlayer/oMonkey_Draw` por `pal_swap_set`, `oMonkey_Step`, `oMain_Draw_77`), atajo de `oCentipedeLimb_Step` | `[recorrido]` a 60 pasos/s sin frames perdidos |
| **F4 Fidelidad M4 ampliada** | Huella frente al original en salas con enemigos, jefes, guardar/cargar; mismo generador aleatorio | Huellas idénticas |
| **F5 Jugable de principio a fin** | Suspender/reanudar, respaldo de partidas, opciones de escalado, sesión larga (memoria) | Partida a mano del usuario (7.x) |
| **F6 Entrega personal** | ✅ LiveArea con imágenes del usuario (06-12, vista en la Vita; `tools/make_livearea_personal.py`; solo cambia en instalación limpia). Quedan quitar TRUCOS, licencias y VPK final | VPK instalado y respaldado |

Del usuario: jugar y reportar en lista; overclock con PSVshell si se quiere medir a 500 MHz.

## Qué falta (resumen, 30-11, histórico)

### A. Ahora: ruta mixta (elegida el 30-11)

| Punto | Estado |
|---|---|
| M1 Traducir y compilar todas las `gml_*` | 🖥️ 7906 funciones (1,54 M instrucciones) en 119 archivos; compilan sin errores en 13 min. Código: 103 MiB con `-O1` → ~45 MiB con `-Os` sin comprobaciones ⚠️; hay que reducirlo más en el traductor (SAVE/LOAD de registros, banderas) |
| M2 Puente runner ↔ lógica | 🖥️ **El runner ejecuta la lógica traducida**: arranque completo, `rmInit` → `rmMenu`, se crea el menú y se dibuja el logo de Playism (sin fallos en 600 frames). Puente `runner/src/yyc.cpp` + ~150 integradas nuevas (`fn_momo.cpp`) |
| M3 Título y primera sala en PC | 🖥️ Probado jugando (automático): menú → intro → `rmForest01` → `rmForest02`, carteles del tutorial, ataques, guardar y cargar. Pendiente: Kaho parada junto a un pilar en `rmForest02` con la partida automática (sin aclarar si es fallo) |
| M5 Vita | ✅ **Funciona en la PCH-1101**: título, menú, controles y primera sala con Kaho, shaders y textos. ✅ Medido a 444 MHz: antes 35 ms/frame (14 fps en pantalla); **tras la optimización 1: lógica 4,5 + dibujo 7,5 = 12 ms/frame, 60 fps en pantalla** (rmForest01, visto en la consola). Siguiente: medir combate y otras salas; M4 comparación 1:1 |
| M4 Huella frente al original | 🖥️ **Hecho en `rmForest01`** ([M4_HUELLA.md](M4_HUELLA.md)): el original de Linux sin modificar, trazado con ptrace, y nuestro runner con el mismo guion. Menú, intro y diálogos idénticos bit a bit (2410 frames, todas las variables del jugador); `x`, `y`, `image_index` y velocidades idénticos en los 5398 frames; solo difiere lo aleatorio (el juego siembra con la hora). 8 diferencias del motor corregidas (floats en la instancia, corte de paso y eventos con cambio de sala pendiente, alarmas, `xprevious`, ids). Falta: salas con enemigos, guardar/cargar, mismo generador aleatorio |
| 2.11 Tablas `switch` de Mac | ✅ Hecho (01-12, incluido el cofre). Antes: ~11 funciones `gml_*` usan saltos por tabla con formato PIC de Mac: soportarlas en el traductor |
| 2.1 Entorno para medir | 🖥️ Instalado (paquetes i386, Xvfb, valgrind con x86-32). El juego llega a la primera sala de juego en WSL |
| 2.3 Instrucciones x86 por frame | 🖥️ Primera sala: 5,5–7,0 M del juego por frame (media 6,3 M) + ~1,05 M de libc/libm/libstdc++. Falta una sala con enemigos |
| 2.4 Estimación en la Vita | ⚠️ ~62–79 ms por frame a 500 MHz solo en código traducido [CPU-bound]; objetivo 16,7 ms (60) / 33,3 ms (30) |
| 2.5 Decisión | ✅ Decidido el 30-11: **ruta mixta**. Opciones que había: optimizar la traducción, 30 fps, sustituir partes del motor por código nativo o parar |
| 2.6 Función caliente | ❌ (ruta 1) Identificar 0x08b78d50 (motor, 1 de cada 2 frames, ~7 M instr. por llamada) emparejándola con el ejecutable de Mac, que tiene nombres |
| 2.8 Lógica frente a motor | 🖥️ Coste propio de las 3955 funciones `gml_*`: ~2 % del frame; el resto es motor de YoYo. macOS también es YYC, pero con símbolos |
| 2.9 Ruta mixta (estudio) | 🖥️ Inventario hecho: la lógica usa 263 funciones integradas (Valdis tiene 79, faltan 184) y ~100 ayudas del motor; hace falta una capa compatible con YYC. CPU estimada ⚠️ 2–6 ms + motor. Ver [RUTA_MIXTA.md](RUTA_MIXTA.md). **Prueba mínima: 2 eventos traducidos desde Mac sobre una capa YYC en C, 26/26 comprobaciones idénticas**; 99,9 % de las funciones `gml_*` traducibles tal cual |

### B. Lo puede hacer Claude solo (PC + agente)

| Punto | Qué |
|---|---|
| Ruta mixta: capa YYC | `RValue`, cadenas y arrays con contador, instancias con tabla virtual, `with`, llamadas legacy, 97 funciones del motor |
| Ruta mixta: integradas | 184 funciones GML que el runner de Valdis no tiene (superficies y shaders incluidos, por `pal_swap`) |
| Ruta mixta: runner | Copia del runner de Valdis en esta carpeta; despacho de eventos a funciones traducidas; leer `game.unx` |
| 2.6 Función caliente (ruta 1) | Identificar `0x08b78d50` con los nombres de Mac (solo si se sigue con la traducción completa) |
| 1.x / 3.x (ruta 1) | libc en el runtime, casos raros del traductor, traducción completa, capa de sistema (OpenGL, OpenAL, X11) |

### C. Necesita al usuario

| Punto | Qué hacer |
|---|---|
| 0.11 Frame objetivo | Elegir **30 o 60 fps** (recomendado 60, el ritmo original; con la ruta mixta parece alcanzable ⚠️) |
| 6.1 Relojes | Subir a 500/222 MHz con PSVshell cuando haya algo que medir (calor y desgaste) |
| 5.6 Filtro «Togsvik» | Pasar un enlace: no se encontró nada con ese nombre |
| 7.x Pruebas a mano | Jugar y reportar en lista cuando sea jugable |

### D. Ideas para después

| Punto | Estado |
|---|---|
| 8.3 Menú de trucos con las herramientas de prueba | ✅ Menú TRUCOS (01-12); en F6 se quita de la versión final |
| 8.4 Pantalla completa con escalado no entero | ➡️ F5 (opciones de escalado) |

### E. Riesgos abiertos

| Riesgo | Por qué importa |
|---|---|
| CPU [CPU-bound] | **Medido**: ~6,3 M instrucciones x86 por frame en la primera sala → ~70 ms a 500 MHz con la traducción actual ⚠️. Sin optimizar no llega ni a 30 fps. Con la ruta mixta: ⚠️ 2–6 ms de lógica + motor nativo, sin medir en la Vita |
| Fidelidad 1:1 (ruta mixta) | El motor de Valdis solo se validó con Valdis; Momodora puede depender de detalles de YoYo (orden de eventos, colisiones, `with`) |
| Excepciones de C++ | 4556 llamadas a `_Unwind_Resume`. Hoy se omiten los bloques de error; si el juego lanza excepciones en uso normal, hay que emularlas |
| Matemáticas de libm | `sinf`, `cosf`... de glibc y newlib pueden diferir en el último bit: hay que portar las de glibc para ser 1:1 |
| Shaders | 9 GLSL ES de GameMaker: vitaGL los compila en la consola (necesita `libshacccg.suprx`) |
| Publicación | El VPK lleva código derivado del juego: **solo uso personal**. Para compartir haría falta repartir el traductor y que cada uno genere el suyo desde su copia |

---

## 0. Verificado en la consola (vita-agent: instalar, lanzar, leer resultados)

| # | Qué | Dato medido | Estado |
|---|---|---|---|
| 0.1 | Copia legal | Steam App 428550 (Windows buildid 7613706 y depot Linux 428552); firmas válidas, sin SteamStub | 🖥️ |
| 0.2 | Motor | GameMaker Studio 1.x, bytecode 15, YYC; 273 salas, 815 objetos, vista 320×240 a 60 pasos/s | 🖥️ |
| 0.3 | Recursos | 77 MiB de texturas RGBA, 15 MiB de audio incrustado + 38,5 MB de música, 9 shaders | 🖥️ |
| 0.4 | Vita objetivo | PCH-1101 (dirección en `LOCAL_ESTE_PC.md`), agente con configuración propia; CapUnlocker, DMR, PSVshell y kubridge cargados | ✅ |
| 0.5 | Prueba 1: 4 funciones aisladas | 20 000 casos, **0 diferencias de bytes** frente al x86 | ✅ |
| 0.6 | Modo de la FPU | La Vita arranca con FPSCR 0x03000000 (FZ + DN): hay que quitarlo y no usar NEON en el código traducido | ✅ |
| 0.7 | Coste de la traducción | ~5,6 ciclos por instrucción x86 a 333 MHz (sin optimizar, un núcleo) [CPU-bound] | ✅ |
| 0.8 | Prueba 2: llamadas, memoria global, `double`, x87 | 3000 casos con 699 funciones: **841 válidos idénticos, 0 distintos**, igual que en PC (104 ms por caso, casi todo restaurar/comparar 5,9 MB) | ✅ |
| 0.9 | Cobertura del traductor | 62,6 % de las instrucciones; 11 179 de 13 586 funciones | 🖥️ |
| 0.10 | Memoria | Sin medir: aún no hay juego corriendo | ➡️ |
| 0.11 | Frame objetivo | Sin elegir | ➡️ |

---

## 1. Traductor x86 → C · alcanzable: **todo el ejecutable traducible y compilado para la Vita**

> **Descartado el 30-11 (ruta 1, traducción completa).** Se conserva como histórico: la ruta mixta no lo necesita.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 1.1 | Funciones importadas en el runtime | ❌ | Las que más bloquean: `new`/`delete`, `fmod`, `strlen`, `strcmp`, `memset`, `memcpy`, `lrint`, `floor`. Heap del invitado propio |
| 1.2 | Llamadas a direcciones que no son inicio de función | ❌ | 166 funciones; probablemente funciones que faltan en `.eh_frame` |
| 1.3 | Operandos `data16` y de segmento | ❌ | ~120 funciones |
| 1.4 | Excepciones de C++ | ❌ | Primero medir si se lanzan en uso normal (punto 2) |
| 1.5 | TLS (`gs:`) y constructores estáticos | ❌ | `.init_array` con ~4000 entradas: ejecutarlas al arrancar |
| 1.6 | Banco de comparación con imports | ❌ | El arnés nativo actual no tiene libc |
| 1.7 | Traducción completa | ❌ | 2,8 M instrucciones; vigilar tamaño del binario y tiempo de compilación (la prueba de 30 000 tardó 5 min) |
| 1.8 | Optimizar el código generado | ❌ | Quitar banderas muertas, comprobaciones de límites en modo publicación, registros en vez de pila |

## 2. Coste por frame · alcanzable: **decisión con números (sí / 30 fps / no)**

> **Descartado el 30-11 (ruta 1, traducción completa).** Se conserva como histórico: la ruta mixta no lo necesita.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 2.1 | Entorno en WSL | 🖥️ | Instalado con `tools/wsl_instalar_medida.sh`. Juego copiado a `~/momo` con `steam_appid.txt` (método de Valve para desarrollo; Steam sigue sin abrirse y el juego continúa) |
| 2.2 | Bibliotecas sustitutas | 🖥️ | `tools/stubs/`: OpenSSL 1.0 vacía, `libcurl` con `CURL_OPENSSL_3` (sin red) y `libXxf86vm` con un modo de 1280×720 (Xvfb no tiene VidMode y el juego se caía) |
| 2.3 | Contar instrucciones por frame | 🖥️ | Ver tabla 2.3 abajo. `tools/medir_partida3.sh` (callgrind sin contar hasta la partida, OpenAL al backend `wave` → `/dev/null`) + `tools/cg_ventana.sh SEG` + `tools/cgventana.py`. Carga: ~17 000/frame; logo: ~1,05 M/frame |
| 2.4 | Estimar fps en la Vita | ⚠️ | Primera sala, 500 MHz, traducción sin optimizar: **~70 ms por frame (62–79)** [CPU-bound] solo en código traducido, ≈ 14 fps. Sin contar libc nativa (~1 M instr. x86 → ~2–4 ms ⚠️) ni el coste de CPU de vitaGL |
| 2.5 | Decidir | ✅ | Decidido el 30-11: **ruta mixta** (ver arriba) |
| 2.6 | Identificar la función caliente | ❌ | `0x08b78d50` (llamada desde `0x08b81850` ← `0x08b3fc8b`): 22 % del coste propio, ~60 % con lo que llama; 90 llamadas en 182 frames. Sin nombre `gml_*` cerca: probablemente del motor |
| 2.7 | Sala con enemigos y combate | ❌ | La primera sala es tutorial; falta medir una sala más cargada |

### 2.3 Medido en la primera sala de juego (🖥️ WSL, 30-11)

Confirmado con capturas (mosaico de la ventana de 960×720: marcador, Kaho, tutorial «Left/Right/Up/Down: Movement»). Tres tramos
de 300 s con el recuento activado; frames = llamadas a `glXSwapBuffers` del hilo principal (= pasos del juego).

| Tramo | Frames | Ejecutable por frame | libc/libm/libstdc++ por frame | Vita 500 MHz (× 5,6 ciclos) ⚠️ | Vita 333 MHz ⚠️ |
|---|---|---|---|---|---|
| 1 | 182 | 5,55 M | 0,84 M | 62 ms | 93 ms |
| 2 | 96 | 6,72 M | 1,13 M | 75 ms | 113 ms |
| 3 | 128 | 7,02 M | 1,29 M | 79 ms | 118 ms |
| **Media** | 406 | **6,29 M** | **1,05 M** | **70 ms** | **106 ms** |

- Concentración: 8 funciones = 62 % del coste propio del ejecutable; 30 funciones = 80 %. Las más llamadas son accesores diminutos
  (`0x0890dd70` 49 000 llamadas por frame), típicos de código sin optimizar: inlining y registros en vez de pila (1.8) los abaratan mucho.
- `0x08b78d50` con lo que llama: ~3,4 M de los 5,5 M por frame del tramo 1. Si se reescribe en nativo o se optimiza, el resto queda en ~2,1 M (~24 ms ⚠️).
- Otros hilos (en la Vita irían a otros núcleos): música Ogg Vorbis dentro del ejecutable, ~15,7 M instr. x86 por segundo real
  (traducida ≈ 18 % de un núcleo a 500 MHz ⚠️; mejor con un decodificador nativo); mezclador de OpenAL (se sustituye).
- Error del entorno corregido: sin dispositivo de audio los hilos de música reintentaban en bucle y el hilo principal casi no avanzaba.

## 3. Capa de sistema (lo que el juego pide a Linux) · alcanzable: **el juego arranca en la Vita**

> **Descartado el 30-11 (ruta 1, traducción completa).** Se conserva como histórico: la ruta mixta no lo necesita.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 3.1 | libc, pthread, archivos | ❌ | Rutas a `ux0:data/momodora/`; lectura con `sceIoRead` en bloques grandes |
| 3.2 | OpenGL → vitaGL | ❌ | 101 funciones `gl*` (fijas clásicas + shaders + framebuffers, todas en vitaGL) y 9 `glX*`; contexto a 960×544 |
| 3.3 | OpenAL → audio | ❌ | 37 funciones `al*`/`alc*`; mezclador sin bloqueos, < 1 ms por frame, música `.oggx` en streaming |
| 3.4 | X11, Xrandr, Xxf86vm | ❌ | 64 funciones `X*`; sustitutos; teclado → mando (A saltar, S cuerpo a cuerpo, D distancia, Q rodar, W objeto, E cambiar, Tab mapa, Mayús menú) |
| 3.5 | Steam, curl, ssl | ✅ | Sustitutos, sin red. **06-12:** los 9 logros del juego se guardan en `save/logros.ini` y se ven en la pausa (pestaña del trofeo). Pantalla vista en la Vita; concesión probada en PC (final y mapa), falta ver uno ganado jugando |
| 3.6 | Datos del juego | ❌ | `game.unx` y música desde la copia del usuario; comprobar huella |

## 4. Primer arranque · alcanzable: **pantalla de título en la Vita, con captura**

> **Descartado el 30-11 (ruta 1, traducción completa).** Se conserva como histórico: la ruta mixta no lo necesita.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 4.1 | Constructores y arranque del motor | ❌ | |
| 4.2 | Carga de `game.unx` | ❌ | Medir tiempo y pico de RAM |
| 4.3 | Título visible | ❌ | Captura con el agente |

## 5. Jugable · alcanzable: **una partida de principio a fin**

> **Sustituido por las fases F1–F6 (ruta mixta).** Las tareas vivas están allí; aquí queda la lista original como referencia.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 5.1 | Controles | ✅ | **06-12, pedido por el usuario:** L esquivar, R arco, círculo cambiar de objeto, cruz saltar, cuadrado golpear, triángulo usar objeto, SELECT (mantener) mapa, START menú; círculo sigue cancelando en los menús (`momoMandos`, debugtour.cpp; visto en la Vita con botones programados, salvo cambiar de objeto y mapa). Solo quedan dos tipos, Mando (lo anterior) y Mando (alt.), parecido al alternativo del juego: L esquivar, R cambiar de objeto, círculo arco; en partida nueva, círculo en la pantalla del mando vuelve al título (el original no deja; 🖥️); el tipo Teclado se quitó (`momoTipo`). La pantalla de controles del juego (solo iconos sueltos y textos, sin dibujo de mando) se sustituye por una ficha de la PS Vita si el VPK lleva `controles.png` (personal, no va en el repositorio), con el tipo elegido arriba (`controles_txt.png`: los textos de las acciones); los iconos de Xbox y de teclado se cambian por los de PlayStation que ya trae el juego (`momoIconos`). **Botones a elegir (06-12):** △ en la ficha o *Customize keys* en Ajustes (el menú original es para teclado y con mando no se podía salir); se guardan en `mods.ini` (`mando1`, `mando2`), y los carteles y la ficha siguen la elección. Iconos L y R en vez de L1 y R1. Antes (03-12): L/R físicos = L2/R2 (LT/RT), panel trasero = L1/R1 (LB/RB; MODS → «Panel trasero»: apagado, solo arriba o entero). Con `input mode=1` el juego usa RB, LB y LT (no RT) |
| 5.2 | Escalado 320×240 → 960×544 | ➡️ | 2× exacto (640×480) o 725×544 lleno; elegible en opciones |
| 5.3 | Guardar y cargar | ➡️ | Partidas en `ux0:data`; respaldo antes de cada instalación |
| 5.4 | Audio y música | ➡️ | |
| 5.5 | Shaders | ➡️ | Precisión `lowp`/`mediump`/`highp` según uso |
| 5.6 | Filtro «Togsvik» | ➡️ | Solo cuando se sepa qué es y si encaja en la GPU por teselas |
| 5.7 | Suspender y reanudar | ➡️ | |

## 6. Rendimiento · alcanzable: **frame bloqueado en el objetivo elegido**

> **Sustituido por las fases F1–F6 (ruta mixta).** Las tareas vivas están allí; aquí queda la lista original como referencia.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 6.1 | Relojes 500/222 MHz | ➡️ | Los sube el usuario con PSVshell (calor y desgaste) |
| 6.2 | Núcleos | ➡️ | La lógica del juego es de un hilo; audio, carga y E/S a otros núcleos; informar carga por núcleo |
| 6.3 | Memoria | ➡️ | < 381 MiB de RAM (DMR) y < 112 MiB de VRAM, informado en cada build |
| 6.4 | Bloqueo del frame | ➡️ | Por vcount, sin ritmos intermedios |
| 6.5 | Delta time | ➡️ | El juego va por pasos fijos a 60: comprobar qué pasa si se dibuja a 30 |
| 6.6 | Registro con causa | ➡️ | `[CPU-bound]`, `[GPU-bound]`, `[RAM-bound]`... en cada línea de rendimiento |

## 7. Pruebas · alcanzable: **todo el juego recorrido sin fallos ni lentitud**

> **Sustituido por las fases F1–F6 (ruta mixta).** Las tareas vivas están allí; aquí queda la lista original como referencia.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 7.1 | Huellas deterministas | ➡️ | Original x86 frente a traducción con la misma entrada |
| 7.2 | Recorrido de las 273 salas | ➡️ | Una línea por sala con fps y memoria |
| 7.3 | Sesión larga (≥ 60 min) | ➡️ | Fugas de memoria |
| 7.4 | Campaña a mano | ➡️ | Usuario: reportar en lista (7.x.1, 7.x.2…) |

## 8. Entrega · alcanzable: **VPK personal instalado y respaldado**

> **Sustituido por las fases F1–F6 (ruta mixta).** Las tareas vivas están allí; aquí queda la lista original como referencia.

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 8.1 | VPK personal | ➡️ | Lleva código derivado: **no se comparte** |
| 8.2 | LiveArea | ➡️ | PNG de 8 bits con paleta (ver guía común) |
| 8.3 | Menú de trucos | ➡️ | Con las herramientas de prueba |
| 8.4 | Licencias | ➡️ | vitaGL (LGPL/GPL) y lo que se use, antes de cualquier reparto |
