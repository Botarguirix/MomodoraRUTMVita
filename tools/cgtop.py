"""Funciones del ejecutable con mas coste propio en un volcado. Uso: cgtop.py FICHERO [N]"""
import collections, os, re, sys
per, names, ob, fn, skip = collections.Counter(), {}, "?", "?", False
for line in open(sys.argv[1], errors="replace"):
    if line.startswith("ob="):
        m = re.match(r"ob=\((\d+)\)(?: (.*))?", line.strip())
        if m:
            if m[2]: names[m[1]] = os.path.basename(m[2])
            ob = names.get(m[1], m[1])
        else:
            ob = os.path.basename(line[3:].strip())
    elif line.startswith("cob="):
        m = re.match(r"cob=\((\d+)\) (.*)", line.strip())
        if m: names[m[1]] = os.path.basename(m[2])
    elif line.startswith("fn="):
        fn = line[3:].strip()
    elif line.startswith("calls="):
        skip = True
    elif line[:1].isdigit() or line[:1] in "+-*":
        if skip:
            skip = False; continue
        p = line.split()
        if len(p) >= 2 and ob.startswith("MomodoraRUtM"):
            per[fn] += int(p[1])
tot = sum(per.values())
print(f"total ejecutable {tot:,}  funciones con coste {len(per)}")
acc = 0
for k, v in per.most_common(int(sys.argv[2]) if len(sys.argv) > 2 else 25):
    acc += v
    print(f"{k:30s} {v:>14,} {100*v/tot:5.1f}%  acum {100*acc/tot:5.1f}%")
