"""M4: compara las variables de usuario del jugador (vars.txt) frame a frame entre nuestro runner y el original.
Las casillas son las del codigo YYC (mismas en Mac y Linux). Los reales se comparan en double exacto.
Uso: python -I comparar_vars.py VARS_RUNNER VARS_ORIGINAL [DESFASE] [NOMBRES.tsv]"""
import sys
from collections import Counter

def lee(p):
    r = []
    for ln in open(p):
        w = ln.split()
        r.append(dict(kv.split("=", 1) for kv in w[1:]))
    return r

A, B = lee(sys.argv[1]), lee(sys.argv[2])
s = int(sys.argv[3]) if len(sys.argv) > 3 else 0
nom = {}
if len(sys.argv) > 4:
    for ln in open(sys.argv[4]):
        k, n = ln.split()[:2]; nom[k] = n
N = lambda k: f"{k}({nom[k]})" if k in nom else k
porCasilla = Counter(); primera = {}; framesDist = 0; n = 0
for i in range(len(A)):
    j = i + s
    if not 0 <= j < len(B): continue
    n += 1; a, b = A[i], B[j]; malo = False
    for k in set(a) | set(b):
        va, vb = a.get(k), b.get(k)
        if va == vb: continue
        if va is None and vb in ("0", "s:"): continue   # sin crear en el runner y a cero en el original
        porCasilla[k] += 1; malo = True
        primera.setdefault(k, (i, va, vb))
    framesDist += malo
print(f"{n} frames comparados; frames con alguna variable distinta: {framesDist}; casillas distintas alguna vez: {len(porCasilla)}")
for k, c in sorted(porCasilla.items(), key=lambda t: primera[t[0]][0])[:40]:
    i, va, vb = primera[k]
    print(f"  casilla {N(k)}: {c} frames; primera en {i}: runner {va} / original {vb}")
