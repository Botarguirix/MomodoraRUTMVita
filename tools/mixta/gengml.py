"""Genera la tabla de adaptadores para las funciones YYGML_* que llama la logica traducida: tipos de argumentos (del nombre
codificado de C++) y tipo de retorno (de lo que hace el llamador justo despues de la llamada).
Uso: gengml.py MACDB.pickle MOTOR_NECESARIO.tsv SALIDA.inc
Salida: lineas YYG(nombre_C, "nombre_gml", "argumentos", 'retorno')
  argumentos: S=CInstance* self  O=CInstance* other  i=int  u=unsigned  f=float  d=double  b=bool  r=const YYRValue&
              R=YYRValue& resultado  n=int argc  a=YYRValue** args  s=const char*
  retorno: v=nada i=int/bool en eax  x=real en la pila x87  q=devuelve el YYRValue& resultado (eax)  t=YYRValue por valor (sret)"""
import collections, pickle, re, sys

D = pickle.load(open(sys.argv[1], "rb"))
F, N, plt = D["funcs"], D["names"], D["plt"]
inv = {v: k for k, v in N.items()}
need = [l.split("\t")[0][1:] for l in open(sys.argv[2])]   # sin la E inicial
NATIVOS = {"__Z17YYGML_ds_grid_getiii"}   # con IMPL propia en yyc.cpp (no se genera adaptador)


def parse_args(m):
    """argumentos de un nombre codificado (Itanium): devuelve codigos de tipo"""
    subs, pos = [], [0]
    def typ():
        i = pos[0]
        c = m[i]
        if c in "PRK":
            pos[0] += 1; inner = typ()
            t = {"P": inner + "*", "R": inner + "&", "K": "const " + inner}[c]
            subs.append(t); return t
        if c.isdigit():
            j = i
            while m[j].isdigit(): j += 1
            L = int(m[i:j]); name = m[j:j + L]; pos[0] = j + L; subs.append(name); return name
        if c == "S":
            j = m.index("_", i); k = m[i + 1:j]; pos[0] = j + 1
            return subs[0 if k == "" else int(k, 36) + 1]
        pos[0] += 1
        return {"i": "int", "j": "unsigned", "f": "float", "d": "double", "b": "bool", "v": "void", "c": "char"}[c]
    out = []
    while pos[0] < len(m):
        out.append(typ())
    code, k = [], 0
    for t in out:
        if t == "CInstance*": code.append("S" if k == 0 else "O"); k += 1
        elif t == "const YYRValue&": code.append("r")
        elif t == "YYRValue&": code.append("R")
        elif t == "YYRValue**": code.append("a")
        elif t == "const char*": code.append("s")
        elif t in ("int", "unsigned", "float", "double", "bool"): code.append({"int": "i", "unsigned": "u", "float": "f", "double": "d", "bool": "b"}[t])
        elif t == "void": pass
        else: return None
    return "".join(code).replace("ia", "na")


def ret_kind(t):
    seen = collections.Counter()
    for st, ins in F.items():
        if "gml_" not in N.get(st, ""): continue
        for k, (a, n, op, x) in enumerate(ins):
            if op == "call" and x == f"{t:08x}" and k + 1 < len(ins):
                nop, nx = ins[k + 1][2], ins[k + 1][3]
                if nop.startswith("fst") or nop.startswith("fld") or nop == "fxch" or nop.startswith("fi"): seen["x"] += 1
                elif nop == "sub" and nx == "esp,0x4": seen["t"] += 1
                elif nop in ("test", "cmp", "movzx") and ("al" in nx or "eax" in nx): seen["i"] += 1
                elif "eax" in nx and nop in ("mov", "add", "lea", "push"): seen["i"] += 1
                else: seen["v"] += 1
    if not seen: return "v"
    if seen["x"]: return "x"
    if seen["t"]: return "t"
    return "i" if seen["i"] > seen["v"] / 4 else "v"


rows = []
for n in need:
    m = re.match(r"^__Z(\d+)YYGML_(\w+)$", n)
    if not m: continue
    L = int(m[1]); full = ("YYGML_" + m[2])[:0]
    nm = n[len("__Z") + len(m[1]):len("__Z") + len(m[1]) + L]   # YYGML_xxx
    args = parse_args(n[len("__Z") + len(m[1]) + L:])
    t = inv.get(n)
    r = ret_kind(t) if t is not None else "?"
    if args is not None and args.startswith("R") and "na" in args: r = "q"
    rows.append((n, nm[6:], args, r))
with open(sys.argv[3], "w") as o:
    o.write("// generado por tools/mixta/gengml.py a partir de las firmas del motor (no lleva nada del juego)\n")
    for n, g, a, r in rows:
        if n in NATIVOS: continue   # IMPL propia en runner/src/yyc.cpp (ruta rapida)
        o.write(f'YYG(E{n}, "{g}", "{a}", \'{r}\')\n')
print(len(rows), "funciones YYGML_*")
for n, g, a, r in rows: print(f"  {g:28s} {a!s:14s} {r}")
