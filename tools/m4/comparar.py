"""M4: compara dos huellas (nuestro runner y el original) linea a linea tras buscar el desfase que mejor las alinea.
Uso: python -I comparar.py HUELLA_RUNNER HUELLA_ORIGINAL [DESDE_INDICE_RUNNER]"""
import sys

def lee(p):
    r = []
    for ln in open(p):
        w = ln.split()
        r.append(dict(n=int(w[0]), x=float(w[2]), y=float(w[4]), spr=int(w[6]), img=float(w[8]), hsp=float(w[10]), vsp=float(w[12]), sala=w[14]))
    return r

A, B = lee(sys.argv[1]), lee(sys.argv[2])
desde = int(sys.argv[3]) if len(sys.argv) > 3 else 0
f32 = lambda v: float(__import__("struct").unpack("<f", __import__("struct").pack("<f", v))[0])
igual = lambda a, b: f32(a["x"]) == f32(b["x"]) and f32(a["y"]) == f32(b["y"]) and a["spr"] == b["spr"]
mejor = None
for s in range(-30, 31):
    m = n = 0
    for i in range(desde, len(A)):
        j = i + s
        if 0 <= j < len(B): n += 1; m += igual(A[i], B[j])
    if n and (mejor is None or m > mejor[1]): mejor = (s, m, n)
s, m, n = mejor
print(f"desfase {s} (indice original = indice runner {s:+d}); x, y y sprite iguales en {m} de {n} frames ({100 * m / n:.1f} %)")
campos = ["x", "y", "spr", "img", "hsp", "vsp"]
dif = {c: 0 for c in campos}; primeras = []
for i in range(desde, len(A)):
    j = i + s
    if not 0 <= j < len(B): continue
    a, b = A[i], B[j]
    malos = [c for c in campos if (f32(a[c]) != f32(b[c]) if isinstance(a[c], float) else a[c] != b[c])]
    for c in malos: dif[c] += 1
    if malos and len(primeras) < 25: primeras.append((i, j, malos, a, b))
print("frames con diferencia por campo:", dif)
for i, j, malos, a, b in primeras:
    print(f"  runner {i} / original {j}: " + ", ".join(f"{c} {a[c]:.9g} vs {b[c]:.9g}" for c in malos))
