#!/bin/bash
T=/mnt/d/Proyectos/MomodoraVita/tools; W=/mnt/d/Proyectos/MomodoraVita/work
for p in $(pgrep -f "python3 -I $T/piloto"); do kill "$p"; done
setsid python3 -I $T/piloto.py :99 $W/firmas.json /tmp/cg3 /tmp/piloto.log 300 > /tmp/piloto.out 2>&1 &
sleep 15; tail -3 /tmp/piloto.log; cat /tmp/piloto.out
ps -o rss=,etime= -p "$(pgrep -f "python3 -I $T/piloto" | head -1)"
