"""Reparte el coste propio del ejecutable entre funciones gml_* (lista de linuxgml.py) y el motor.
Uso: cgreparto.py LISTA.tsv VOLCADO... -> por volcado: frames, gml/frame, motor/frame y las gml mas caras"""
import collections, os, re, sys
gml = {int(l.split("\t")[0], 16): l.split("\t")[1].strip() for l in open(sys.argv[1])}
for p in sys.argv[2:]:
    per, names, ob, fn, cfn, skip, sw = collections.Counter(), {}, "?", "?", "", False, 0
    for line in open(p, errors="replace"):
        if line.startswith("ob="):
            m = re.match(r"ob=\((\d+)\)(?: (.*))?", line.strip())
            if m:
                if m[2]: names[m[1]] = os.path.basename(m[2])
                ob = names.get(m[1], m[1])
            else: ob = os.path.basename(line[3:].strip())
        elif line.startswith("cob="):
            m = re.match(r"cob=\((\d+)\) (.*)", line.strip())
            if m: names[m[1]] = os.path.basename(m[2])
        elif line.startswith("fn="): fn = line[3:].strip()
        elif line.startswith("cfn="): cfn = line[4:].strip()
        elif line.startswith("calls="):
            skip = True
            if cfn.endswith("glXSwapBuffers"): sw += int(line[6:].split()[0])
        elif line[:1].isdigit() or line[:1] in "+-*":
            if skip: skip = False; continue
            q = line.split()
            if len(q) >= 2 and ob.startswith("MomodoraRUtM"): per[fn] += int(q[1])
    def addr(f):
        m = re.match(r"0x([0-9a-f]+)", f); return int(m[1], 16) if m else None
    g = {f: v for f, v in per.items() if addr(f) in gml}
    G = sum(g.values()); T = sum(per.values())
    print(f"{os.path.basename(p)}: frames {sw}  gml/frame {G/sw:,.0f} ({100*G/T:.1f} %)  motor/frame {(T-G)/sw:,.0f}")
    for f, v in sorted(g.items(), key=lambda x: -x[1])[:6]:
        print(f"    {gml[addr(f)]:45s} {v/sw:>10,.0f}/frame")
