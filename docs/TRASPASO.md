# Momodora PSVITA — traspaso entre sesiones

Lo que una sesión nueva necesita saber para seguir. Estado y cifras: [ROADMAP.md](ROADMAP.md); ruta y pruebas: [VIABILIDAD.md](VIABILIDAD.md).
Conocimiento común de ports: `D:\Proyectos\_VitaComun\conocimiento\00_INDICE.md` (solo se **añaden** experiencias generales).

## Separación de proyectos
- Todo lo de Momodora vive en `D:\Proyectos\GameMaker\MomodoraVita`. No se modifica nada de ValdisStoryVita ni de otros proyectos.
- De Valdis solo se **usa** (sin cambiarlo) UndertaleModTool CLI en `ValdisStoryVita\tools\utmt_cli`.
- `work/` y `build/` tienen material derivado del juego: nunca a un repositorio ni a un VPK compartido.

## Reglas del encargo
Preguntar 30/60 fps (pendiente; recomendado 60). Relojes 500/222 MHz avisando de que el overclock lo pone el usuario
(calor y desgaste). < 381 MiB de RAM (DMR) y < 112 MiB de VRAM, informados en cada build. Audio < 1 ms por frame.
Registros con causa (`[CPU-bound]`…). No decir "funciona" sin verlo en la Vita. Diagnosticar antes de arreglar.

## Consola y agente
- Vita objetivo: la PCH-1101 (IP en `_VitaComun\LOCAL_ESTE_PC.md`, cambia con DHCP).
- Agente: configuración propia `~/vita-agent-config-momodora` y lanzador `~/wsl-agent-momodora.sh` (copia de la de NeoScavenger,
  que sigue intacta). Comprobar IP y `foreground` con `system snapshot` antes de instalar o lanzar.
- Lanzar una app cierra VitaShell y su FTP: subir con `fs upload` del agente; crear antes la carpeta con `fs mkdir`.
- TITLEID de pruebas: `MOMO00001` (prueba 1), `MOMO00002` (prueba 2). Datos en `ux0:data/momopoc/` y `ux0:data/momoxl/`.

## Medida en WSL
- Juego de Linux en `~/momo` con las bibliotecas sustitutas de `tools/stubs/` y `steam_appid.txt`.
- `tools/medir_partida3.sh MINUTOS` (callgrind sin contar hasta la partida, unos 20-25 min; OpenAL a `/dev/null` con `tools/alsoft_medida.conf`, sin eso los hilos de música giran en bucle). En partida: `tools/cg_ventana.sh 300` y `tools/cgventana.py /tmp/cg5`; funciones calientes con `tools/cgtop.py`.
- La ventana del juego mide 960×720 y la pantalla Xvfb 320×240: las capturas de `piloto3` solo ven el noveno central. Vista completa: `tools/xmosaico.py :99 salida.png`.
- Las órdenes `pkill -f patrón` se matan a sí mismas si el patrón está en su propia línea: usar scripts.
