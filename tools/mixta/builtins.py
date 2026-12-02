"""Variables integradas del motor de YoYo, en orden de registro (= su numero), leidas de INITIALIZE_Variable_BuiltIn
y de InitYoYoBuiltInVariables del ejecutable de Mac. Tambien calcula la casilla de cada variable propia del juego
(posicion en g_Vars sin contar integradas).
Uso: builtins.py MACDB.pickle MACHO SALIDA_INTEGRADAS.tsv SALIDA_CASILLAS.tsv"""
import pickle, re, struct, sys

D = pickle.load(open(sys.argv[1], "rb"))
F, N, plt = D["funcs"], D["names"], D["plt"]
inv = {v: k for k, v in N.items()}
b = open(sys.argv[2], "rb").read()
segs = [(va, fo, fs) for va, fo, fs, vs, nm in D["segs"]]
def rd(a, n):
    for va, fo, fs in segs:
        if va <= a < va + fs: return b[fo + a - va: fo + a - va + n]
    return b"\0" * n
def cs(a): s = rd(a, 80); return s[:s.find(b"\0")].decode("latin1")
u32 = lambda a: struct.unpack("<I", rd(a, 4))[0]
add = inv["__Z20Variable_BuiltIn_AddPKcPFbP9CInstanceiP6RValueES6_b"]
names = []
callers = [st for st, ins in F.items() if any(op == "call" and x == f"{add:08x}" for a, n, op, x in ins)]
print("funciones que registran:", [N.get(st) for st in callers])
order = [inv["__Z18InitLocalVariablesv"], 0xb08930, inv["__Z24InitYoYoBuiltInVariablesv"]]
order += [st for st in callers if st not in order]
for st in order:
    ins = F[st]
    pic, regs, arg0 = {}, {}, None
    for i, (a, n, op, x) in enumerate(ins):
        if op == "call" and x == f"{a + n:08x}" and i + 1 < len(ins) and ins[i + 1][2] == "pop":
            pic[ins[i + 1][3]] = a + n
        m = re.match(r"^(e[a-z]{2}),\[(e[a-z]{2})([+-]0x[0-9a-f]+)\]$", x)
        if op == "lea" and m and m[2] in pic:
            regs[m[1]] = pic[m[2]] + int(m[3], 16)
        m = re.match(r"^DWORD PTR \[esp\],(e[a-z]{2})$", x)
        if op == "mov" and m:
            arg0 = regs.get(m[1])
        if op == "call" and x == f"{add:08x}":
            names.append(cs(arg0) if arg0 else "?")
            arg0 = None
open(sys.argv[3], "w").write("".join(f"{i}\t{n}\n" for i, n in enumerate(names)))
print("integradas:", len(names), "desconocidas:", names.count("?"), names[:12])
# casillas de las variables propias
gv = {}
for a, n in N.items():
    if n.startswith("_g_VAR_"): gv[a] = n
lst, a = [], 0xecd28c
while u32(a) in gv: lst.append(cs(u32(u32(a)))); a += 4
bset = set(names)
slot, out = 0, []
for n in lst:
    if n in bset: continue
    out.append(f"{slot}\t{n}\n"); slot += 1
open(sys.argv[4], "w").write("".join(out))
print("g_Vars:", len(lst), "integradas en g_Vars:", sum(n in bset for n in lst), "casillas propias:", slot)
