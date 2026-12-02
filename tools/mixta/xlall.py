"""Hito M1 de la ruta mixta: traduce TODAS las funciones gml_* (y sus constructores) del ejecutable de Mac a C, en muchos archivos.
Uso: xlall.py MACDB.pickle CAPA.c DIR_SALIDA [INSTRUCCIONES_POR_ARCHIVO]
Salida: xl_decl.h (prototipos), xl_NNN.c (funciones), xl_tabla.c (direccion -> funcion, nombre -> funcion), xl_faltan.c.
Lo generado deriva del juego: solo en work/."""
import os, pickle, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import xlat  # noqa: E402

db, capa, out = sys.argv[1], sys.argv[2], sys.argv[3]
per_file = int(sys.argv[4]) if len(sys.argv) > 4 else 12000
os.makedirs(out, exist_ok=True)
D = pickle.load(open(db, "rb"))
funcs, stubs, names = D["funcs"], D["plt"], D["names"]
isg = lambda a: "gml_" in names.get(a, "")
cname = lambda n: "E" + re.sub(r"[^A-Za-z0-9_]", "_", n)
plt = {a: cname(n) for a, n in stubs.items()}
for a in funcs:
    if not isg(a):
        plt[a] = cname(names.get(a, f"x{a:x}"))
xlat.TRAP_IMPORTS = {cname(n) for n in ("__Unwind_Resume", "___clang_call_terminate", "___stack_chk_fail",
                                         "___cxa_rethrow", "___cxa_throw", "_abort")}
xlat.NATIVE_IMPORTS = set(plt.values())


def prep(ins):
    return [(a, n, "push", f"0x{a + n:x}") if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) == a + n
            else (a, n, op, x) for a, n, op, x in ins]


g = {a: prep(i) for a, i in funcs.items() if isg(a)}
F, bad, need, ninstr = {}, [], set(), 0
for s in sorted(g):
    f = xlat.Func(s, g[s], g, plt)
    if f.err:
        bad.append(s)
        continue
    F[s] = f
    ninstr += len(f.reach)
    for i in f.reach:
        a, n, op, x = f.ins[i]
        if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) in plt and plt[int(x, 16)] not in xlat.TRAP_IMPORTS:
            need.add(plt[int(x, 16)])
allfn = sorted(set(F) | set(bad))
have = set(re.findall(r"^IMPL\((E\w+)", open(capa).read(), re.M))
decl = ["/* generado por xlall.py: deriva del juego, solo local */", "#pragma once", '#include "xlrt_mac.h"',
        "void falta(const char *n);"]
decl += [f"void IMP_{n}(CPU *c);" for n in sorted(need)]
decl += [f"void F_{s:x}(CPU *c);" for s in allfn]
open(os.path.join(out, "xl_decl.h"), "w").write("\n".join(decl) + "\n")
# funciones en archivos de ~per_file instrucciones
nfile, cur, size = 0, [], 0
def flush():
    global nfile, cur, size
    if not cur: return
    body = ['#include "xl_decl.h"'] + [F[s].emit().replace(f"static void F_{s:x}", f"void F_{s:x}", 1) for s in cur]
    open(os.path.join(out, f"xl_{nfile:03d}.c"), "w").write("\n".join(body) + "\n")
    nfile, cur, size = nfile + 1, [], 0
for s in sorted(F):
    cur.append(s); size += len(F[s].reach)
    if size >= per_file: flush()
flush()
fal = ['#include "xl_decl.h"']
fal += [f'void F_{s:x}(CPU *c) {{ (void)c; falta("{names[s]} (no traducible)"); }}' for s in bad]
fal += [f'void IMP_{n}(CPU *c) {{ (void)c; falta("{n}"); }}' for n in sorted(need - have)]
open(os.path.join(out, "xl_faltan.c"), "w").write("\n".join(fal) + "\n")
tab = ['#include "xl_decl.h"', f"const int XL_N = {len(allfn)};",
       "const uint32_t XL_ADDR[] = {" + ",".join(f"0x{s:x}u" for s in allfn) + "};",
       "void (*const XL_FN[])(CPU *) = {" + ",".join(f"F_{s:x}" for s in allfn) + "};",
       "const char *const XL_NAME[] = {" + ",".join(f'"{names[s]}"' for s in allfn) + "};"]
open(os.path.join(out, "xl_tabla.c"), "w").write("\n".join(tab) + "\n")
print(f"funciones {len(allfn)} (sin traducir {len(bad)}); instrucciones traducidas {ninstr}; archivos {nfile}; "
      f"funciones del motor {len(need)} (sin implementar {len(need - have)})")
