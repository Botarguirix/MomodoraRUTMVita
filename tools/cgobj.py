"""Instrucciones por objeto (ejecutable, libc..., GL) en volcados de callgrind del hilo principal (-01).
Uso: cgobj.py DIR DESDE HASTA   -> una linea por volcado con coste y resumen (solo volcados > 1000 instr.)"""
import collections, os, re, statistics, sys


def parse(p):
    per, names, ob, skip = collections.Counter(), {}, "?", False
    for line in open(p, errors="replace"):
        if line.startswith("ob="):
            m = re.match(r"ob=\((\d+)\)(?: (.*))?", line.strip())
            if m:
                if m[2]:
                    names[m[1]] = os.path.basename(m[2])
                ob = names.get(m[1], m[1])
            else:
                ob = os.path.basename(line[3:].strip())
        elif line.startswith("cob="):
            m = re.match(r"cob=\((\d+)\) (.*)", line.strip())
            if m:
                names[m[1]] = os.path.basename(m[2])
        elif line.startswith("calls="):
            skip = True
        elif line[:1].isdigit() or line[:1] in "+-*":
            if skip:
                skip = False
                continue
            parts = line.split()
            if len(parts) >= 2:
                per[ob] += int(parts[1])
    return per


d, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
pid = [f.split(".")[2] for f in os.listdir(d) if f.endswith("-01")][0]
rows = []
for n in range(a, b + 1):
    p = os.path.join(d, f"callgrind.out.{pid}.{n}-01")
    if not os.path.exists(p):
        continue
    per = parse(p)
    if sum(per.values()) < 1000:
        continue
    g = sum(v for k, v in per.items() if k.startswith("MomodoraRUtM"))
    lib = sum(v for k, v in per.items() if re.match(r"lib(c|m|stdc\+\+|gcc_s)[.-]", k))
    gl = sum(per.values()) - g - lib
    rows.append((n, g, lib, gl))
for r in rows[-5:]:
    print(f"volcado {r[0]}: juego {r[1]:,}  libc/libm/libstdc++ {r[2]:,}  GL/X11/Mesa {r[3]:,}")
if rows:
    G = [r[1] for r in rows]
    L = [r[2] for r in rows]
    print(f"frames {len(rows)}: JUEGO mediana {statistics.median(G):,.0f} p90 {sorted(G)[int(len(G) * .9)]:,} max {max(G):,}"
          f" | libc/libm/libstdc++ mediana {statistics.median(L):,.0f} max {max(L):,}")
