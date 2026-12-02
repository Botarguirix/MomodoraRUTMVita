"""Cuantas funciones gml_* del ejecutable de Mac traduce xlat.py tal cual, y que funciones del motor necesitan.
Uso: cobertura.py MACDB.pickle SALIDA_MOTOR.tsv"""
import collections, os, pickle, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import xlat  # noqa: E402
D = pickle.load(open(sys.argv[1], "rb"))
funcs, stubs, names = D["funcs"], D["plt"], D["names"]
isg = lambda a: "gml_" in names.get(a, "")
cname = lambda n: "E" + re.sub(r"[^A-Za-z0-9_]", "_", n)
plt = {a: cname(n) for a, n in stubs.items()}
for a in funcs:
    if not isg(a):
        plt[a] = cname(names.get(a, f"x{a:x}"))
xlat.TRAP_IMPORTS = {cname(n) for n in ("__Unwind_Resume", "___clang_call_terminate", "___stack_chk_fail")}
xlat.NATIVE_IMPORTS = set(plt.values())
def prep(ins):
    return [(a, n, "push", f"0x{a + n:x}") if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) == a + n
            else (a, n, op, x) for a, n, op, x in ins]
g = {a: prep(i) for a, i in funcs.items() if isg(a)}
ok, err, ins_ok, ins_all, need = 0, collections.Counter(), 0, 0, collections.Counter()
for s, ins in g.items():
    f = xlat.Func(s, ins, g, plt)
    ins_all += len(ins)
    if f.err:
        err[re.sub(r"[0-9a-f]{6,}", "X", f.err)[:60]] += 1
        continue
    ok += 1; ins_ok += len(f.reach)
    for i in f.reach:
        a, n, op, x = ins[i]
        if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) in plt and plt[int(x, 16)] not in xlat.TRAP_IMPORTS:
            need[plt[int(x, 16)]] += 1
print(f"funciones gml_* {len(g)}; traducibles tal cual {ok} ({100 * ok / len(g):.1f} %)")
print("motivos de rechazo:", err.most_common(12))
print("funciones del motor llamadas desde codigo alcanzable:", len(need))
with open(sys.argv[2], "w") as o:
    for k, v in need.most_common(): o.write(f"{k}\t{v}\n")
