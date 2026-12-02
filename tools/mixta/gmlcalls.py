"""Lista en orden las llamadas al motor de una funcion gml_* del ejecutable de Mac, con el nombre de las integradas
por indice (g_FUNC_*), las variables integradas por nombre (g_VAR_*) y las casillas de variables propias.
Uso: gmlcalls.py MACDB.pickle MACHO NOMBRE_GML [NOMBRE_GML...]   (p. ej. gml_Object_oMain_Draw_0)"""
import pickle, re, struct, sys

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
gstruct = {a: n for a, n in N.items() if n.startswith("_g_VAR_") or n.startswith("_g_FUNC_")}
for q in sys.argv[3:]:
    cand = [a for a, n in N.items() if re.match(rf"^__Z\d+{q}P9CInstance", n) and a in F]
    if not cand: print("no encontrado:", q); continue
    s = cand[0]; ins = F[s]; print("==", q)
    pic, reg = {}, {}
    pending = []
    for i, (a, n, op, x) in enumerate(ins):
        if op == "call" and x == f"{a + n:08x}" and i + 1 < len(ins) and ins[i + 1][2] == "pop":
            pic[ins[i + 1][3]] = a + n; continue
        m = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})([+-]0x[0-9a-f]+)\]$", x)
        if op == "mov" and m and m[2] != "ebp" and pic:
            base = next(iter(pic.values()))   # la base PIC de la funcion, aunque el registro se haya recargado de la pila
            p = u32(base + int(m[3], 16))
            if p in gstruct: reg[m[1]] = gstruct[p]; continue
        m = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})\+0x4\]$", x)
        if op == "mov" and m and m[2] in reg:
            pending.append(reg[m[2]]); continue
        m = re.match(r"^DWORD PTR \[esp\+0x4\],(0x[0-9a-f]+)$", x)
        if op == "mov" and m and i + 1 < len(ins) and ins[i + 1][2] == "call" and not re.match(r"^[0-9a-f]{8}$", ins[i + 1][3]):
            pending.append(f"var#{int(m[1], 16):#x}")
        if op == "call":
            if re.match(r"^[0-9a-f]{8}$", x):
                t = int(x, 16); nm = plt.get(t) or N.get(t, hex(t))
                if "FREE_RValue" in nm or "Unwind" in nm: pending = []; continue
                nm = re.sub(r"^__Z\d+", "", nm)
                print(f"  {a:x} {nm[:60]:60s} {' '.join(p.replace('_g_FUNC_', 'fn:').replace('_g_VAR_', 'v:') for p in pending)}")
            elif pending:
                print(f"  {a:x} (virtual) {' '.join(pending)}")
            pending = []
