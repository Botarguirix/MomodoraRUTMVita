"""Coste por frame de una ventana de recuento (cg_ventana.sh): instrucciones del hilo principal por objeto,
divididas entre las llamadas a glXSwapBuffers de la ventana (= frames = pasos del juego).
Uso: cgventana.py DIR [N_VOLCADO]   (sin N: todos los volcados del hilo principal)"""
import collections, os, re, sys


def parse(p):
    per, names, ob, skip, cfn, swaps = collections.Counter(), {}, "?", False, "", 0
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
        elif line.startswith("cfn="):
            cfn = line[4:].strip()
        elif line.startswith("calls="):
            skip = True
            if cfn.endswith("glXSwapBuffers"):
                swaps += int(line[6:].split()[0])
        elif line[:1].isdigit() or line[:1] in "+-*":
            if skip:
                skip = False
                continue
            parts = line.split()
            if len(parts) >= 2:
                per[ob] += int(parts[1])
    return per, swaps


d = sys.argv[1]
fs = sorted((f for f in os.listdir(d) if f.endswith("-01")), key=lambda f: int(f.split(".")[3].split("-")[0]))
if len(sys.argv) > 2:
    fs = [f for f in fs if f.split(".")[3].split("-")[0] == sys.argv[2]]
for f in fs:
    per, sw = parse(os.path.join(d, f))
    tot = sum(per.values())
    g = sum(v for k, v in per.items() if k.startswith("MomodoraRUtM"))
    lib = sum(v for k, v in per.items() if re.match(r"lib(c|m|stdc\+\+|gcc_s)[.-]", k))
    print(f"{f}: frames {sw}  total {tot:,}")
    if sw:
        print(f"  por frame: JUEGO {g / sw:,.0f}  libc/libm/libstdc++ {lib / sw:,.0f}  resto (GL/Mesa/X11/OpenAL) {(tot - g - lib) / sw:,.0f}")
    for k, v in per.most_common(8):
        print(f"    {k:40s} {v:>16,}")
