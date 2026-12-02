"""Prueba minima de la ruta mixta: traduce funciones gml_* del ejecutable de Mac a C con xlat.py (sin modificarlo).
Las llamadas al motor de YoYo salen como IMP_<nombre>(c); las implementa la capa YYC (yyc_capa.c).
Uso: xlmac.py MACDB.pickle CAPA.c OUT.inc NOMBRE_SIMBOLO...
Lo generado deriva del juego: solo en work/."""
import os, pickle, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import xlat  # noqa: E402

db, capa, out, roots = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
D = pickle.load(open(db, "rb"))
funcs, stubs, names = D["funcs"], D["plt"], D["names"]
inv = {v: k for k, v in names.items()}
isg = lambda a: "gml_" in names.get(a, "")
cname = lambda n: "E" + re.sub(r"[^A-Za-z0-9_]", "_", n)

# todo lo que no es gml_* (motor y bibliotecas) se trata como "importada"
plt = {a: cname(n) for a, n in stubs.items()}
for a in funcs:
    if not isg(a):
        plt[a] = cname(names.get(a, f"x{a:x}"))
xlat.TRAP_IMPORTS = {cname(n) for n in ("__Unwind_Resume", "___clang_call_terminate", "___stack_chk_fail",
                                         "___cxa_rethrow", "___cxa_throw", "_abort")}
xlat.NATIVE_IMPORTS = set(plt.values())


def prep(ins):
    """'call <siguiente>' (truco PIC de clang) -> push de la direccion siguiente."""
    o = []
    for a, n, op, x in ins:
        if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) == a + n:
            o.append((a, n, "push", f"0x{a + n:x}"))
        else:
            o.append((a, n, op, x))
    return o


gfun = {a: prep(ins) for a, ins in funcs.items() if isg(a)}
starts = [inv[r] for r in roots]
F, todo = {}, list(starts)
while todo:
    s = todo.pop()
    if s in F:
        continue
    F[s] = xlat.Func(s, gfun[s], gfun, plt)
    if F[s].err:
        sys.exit(f"{names[s]}: no traducible: {F[s].err}")
    todo += list(F[s].calls)
need = set()
for f in F.values():
    for a, n, op, x in f.ins:
        if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) in plt and \
                plt[int(x, 16)] not in xlat.TRAP_IMPORTS:
            i = f.ins.index((a, n, op, x))
            if i in f.reach:
                need.add(plt[int(x, 16)])
have = set(re.findall(r"^IMPL\((E\w+)", open(capa).read(), re.M))
code = ["/* generado por xlmac.py: deriva del juego, solo local */"]
code += [f"void IMP_{n}(CPU *c);" for n in sorted(need)]
code += [f"void IMP_{n}(CPU *c) {{ (void)c; falta(\"{n}\"); }}" for n in sorted(need - have)]
code += [f"static void F_{s:x}(CPU *c);" for s in sorted(F)]
code += [F[s].emit() for s in sorted(F)]
code.append(f"#define XL_N {len(F)}")
code.append("static const uint32_t XL_ADDR[] = {" + ",".join(f"0x{s:x}u" for s in sorted(F)) + "};")
code.append("static void (*const XL_FN[])(CPU *) = {" + ",".join(f"F_{s:x}" for s in sorted(F)) + "};")
code.append("static const struct { const char *name; void (*fn)(CPU *); } XL_ROOTS[] = {" +
            ",".join(f'{{"{r}", F_{inv[r]:x}}}' for r in roots) + ", {0, 0}};")
gv = sorted(a for a, n in names.items() if n.startswith("_g_VAR_"))
gf = sorted(a for a, n in names.items() if n.startswith("_g_FUNC_"))
code.append(f"#define XL_NGVAR {len(gv)}")
code.append("static const uint32_t XL_GVAR[] = {" + ",".join(f"0x{a:x}u" for a in gv) + "};")
code.append(f"#define XL_NGFUNC {len(gf)}")
code.append("static const uint32_t XL_GFUNC[] = {" + ",".join(f"0x{a:x}u" for a in gf) + "};")
for s in ("_g_pGlobal", "__ZN13SYYStackTrace8s_pStartE", "_g_GMLMathEpsilon"):
    code.append(f"#define SYM_{re.sub(r'[^A-Za-z0-9]', '_', s).strip('_')} 0x{inv[s]:x}u")
open(out, "w").write("\n".join(code) + "\n")
print(f"funciones {len(F)}; instrucciones {sum(len(f.reach) for f in F.values())}; "
      f"llamadas al motor distintas {len(need)}; sin implementar {len(need - have)}")
for n in sorted(need - have):
    print("   falta", n)
