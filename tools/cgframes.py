"""Suma instrucciones (Ir) por objeto en cada volcado de callgrind (uno por frame).
Uso: cgframes.py DIR_CON_callgrind.out.*  -> una linea por frame y resumen"""
import glob, os, re, statistics, sys


def parse(path):
    ob_names, fl_cur, ob_cur = {}, None, "?"
    per = {}
    skip_next = False
    for line in open(path, errors="replace"):
        if line.startswith("ob="):
            m = re.match(r"ob=\((\d+)\)(?: (.*))?", line.strip())
            if m:
                if m[2]:
                    ob_names[m[1]] = os.path.basename(m[2])
                ob_cur = ob_names.get(m[1], m[1])
            else:
                ob_cur = os.path.basename(line[3:].strip())
            continue
        if line.startswith(("cob=", "cfi=", "cfl=", "cfn=")):
            m = re.match(r"cob=\((\d+)\) (.*)", line.strip())
            if m:
                ob_names[m[1]] = os.path.basename(m[2])
            continue
        if line.startswith("calls="):
            skip_next = True      # la linea siguiente es coste inclusivo de la llamada
            continue
        if line[:1].isdigit() or line[:1] in "+-*":
            if skip_next:
                skip_next = False
                continue
            parts = line.split()
            if len(parts) >= 2:
                per[ob_cur] = per.get(ob_cur, 0) + int(parts[1])
    return per


files = sorted(glob.glob(os.path.join(sys.argv[1], "callgrind.out.*")),
               key=lambda p: int(p.rsplit(".", 1)[1]) if p.rsplit(".", 1)[1].isdigit() else 0)
game, libs = [], []
for f in files:
    per = parse(f)
    g = sum(v for k, v in per.items() if k.startswith("MomodoraRUtM"))
    l = sum(v for k, v in per.items() if re.match(r"lib(c|m|stdc\+\+|gcc_s|pthread)[.-]", k))
    rest = sum(per.values()) - g - l
    game.append(g)
    libs.append(l)
    if len(sys.argv) > 2:
        print(f"{os.path.basename(f)} juego {g:>11,} libc/libm/libstdc++ {l:>11,} resto(GL, X11...) {rest:>12,}")
if game:
    body = game[3:] or game
    lb = libs[3:] or libs
    print(f"frames {len(game)}  instrucciones x86 del JUEGO por frame: mediana {statistics.median(body):,.0f}  "
          f"p90 {sorted(body)[int(len(body) * .9)]:,}  max {max(body):,}")
    print(f"libc/libm/libstdc++ por frame: mediana {statistics.median(lb):,.0f}  max {max(lb):,}")
