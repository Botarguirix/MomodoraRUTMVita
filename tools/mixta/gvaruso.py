"""Como usa el codigo gml_* las estructuras g_VAR_* (acceso por nombre): funcion del motor que recibe el numero y primer
argumento inmediato si lo hay (p. ej. -5 = global). Sirve para saber que nombres son globales.
Uso: gvaruso.py MACDB.pickle MACHO SALIDA.tsv"""
import collections, pickle, re, struct, sys

D = pickle.load(open(sys.argv[1], "rb"))
F, N, plt = D["funcs"], D["names"], D["plt"]
b = open(sys.argv[2], "rb").read()
segs = [(va, fo, fs) for va, fo, fs, vs, nm in D["segs"]]
def rd(a, n):
    for va, fo, fs in segs:
        if va <= a < va + fs: return b[fo + a - va: fo + a - va + n]
    return b"\0" * n
u32 = lambda a: struct.unpack("<I", rd(a, 4))[0]
def cs(a): s = rd(a, 80); return s[:s.find(b"\0")].decode("latin1")
gv = {a: cs(u32(a)) for a, n in N.items() if n.startswith("_g_VAR_")}
use = collections.defaultdict(collections.Counter)
for s, ins in F.items():
    if "gml_" not in N.get(s, "") or "GLOBAL" in N.get(s, ""): continue
    pic, slot, idreg = {}, {}, {}
    pending = []
    for i, (a, n, op, x) in enumerate(ins):
        if op == "call" and x == f"{a + n:08x}" and i + 1 < len(ins) and ins[i + 1][2] == "pop":
            pic[ins[i + 1][3]] = a + n; continue
        m = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})([+-]0x[0-9a-f]+)\]$", x)
        if op == "mov" and m and m[2] in pic:
            p = u32(pic[m[2]] + int(m[3], 16))
            if p in gv: slot[m[1]] = gv[p]; continue
        m = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})\+0x4\]$", x)
        if op == "mov" and m and m[2] in slot:
            pending.append((slot[m[2]], i)); continue
        if op == "call" and pending:
            t = int(x, 16) if re.match(r"^[0-9a-f]{8}$", x) else None
            callee = (plt.get(t) or N.get(t, hex(t))) if t else "indirecta"
            # primer argumento inmediato
            imm = None
            for j in range(max(0, i - 12), i):
                mm = re.match(r"^DWORD PTR \[esp\],(0x[0-9a-f]+)$", ins[j][3])
                if ins[j][2] == "mov" and mm: imm = int(mm[1], 16)
            for nm, _ in pending:
                use[nm][(re.sub(r"^__Z\d+", "", callee)[:40], imm if imm is None else (imm - (1 << 32) if imm >> 31 else imm))] += 1
            pending = []
with open(sys.argv[3], "w") as o:
    for nm in sorted(use):
        o.write(nm + "\t" + "; ".join(f"{k[0]}({k[1]})x{v}" for k, v in use[nm].most_common()) + "\n")
tot = collections.Counter()
for nm in use:
    for k, v in use[nm].items(): tot[k] += v
print("nombres usados por nombre:", len(use))
for k, v in tot.most_common(15): print(v, k)
