"""Corrige en la base de datos de Mac las funciones cuyo desensamblado lineal quedo descuadrado (la primera instruccion no
empieza en la direccion del simbolo): las vuelve a desensamblar por separado. Despues genera C solo de las gml_* corregidas
(xl_extra.c) y quita sus sustitutos de xl_faltan.c.
Uso: redis.py MACDB.pickle MACHO DIR_GEN"""
import os, pickle, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import xlat  # noqa: E402

db, macho, gen = sys.argv[1:4]
D = pickle.load(open(db, "rb"))
F, N, stubs = D["funcs"], D["names"], D["plt"]
tx = D["sects"]["__text"]; taddr, tsize, toff = tx[0], tx[1], tx[2]
b = open(macho, "rb").read()
starts = sorted(F)
bad = [s for s in starts if F[s] and F[s][0][0] != s]
print("funciones descuadradas:", len(bad))
line = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)$")
for s in bad:
    i = starts.index(s); e = starts[i + 1] if i + 1 < len(starts) else taddr + tsize
    tmp = tempfile.NamedTemporaryFile(delete=False); tmp.write(b[toff + s - taddr: toff + e - taddr]); tmp.close()
    out = subprocess.run(["objdump", "-D", "-b", "binary", "-m", "i386", "-M", "intel", f"--adjust-vma={s:#x}", tmp.name],
                         capture_output=True, text=True).stdout
    ins = []
    for l in out.splitlines():
        m = line.match(l)
        if not m: continue
        text = m[3].split("<")[0].split("#")[0].strip()
        op, _, args = text.partition(" "); args = args.strip()
        if op == "call" or op == "jmp" or (op.startswith("j") and len(op) <= 4):
            args = re.sub(r"^0x([0-9a-f]+)$", lambda mm: f"{int(mm[1], 16):08x}", args)
        if op in ("rep", "repz", "repnz", "lock", "repe", "repne"):
            op2, _, args = args.partition(" "); op, args = op + " " + op2, args.strip()
        ins.append((int(m[1], 16), len(m[2].split()), op, args))
    F[s] = ins
    print("  ", N.get(s), len(ins), "instrucciones")
pickle.dump(D, open(db, "wb"))
# C de las gml_* corregidas
isg = lambda a: "gml_" in N.get(a, "")
cname = lambda n: "E" + re.sub(r"[^A-Za-z0-9_]", "_", n)
plt = {a: cname(n) for a, n in stubs.items()}
for a in F:
    if not isg(a): plt[a] = cname(N.get(a, f"x{a:x}"))
xlat.TRAP_IMPORTS = {cname(n) for n in ("__Unwind_Resume", "___clang_call_terminate", "___stack_chk_fail", "___cxa_rethrow", "___cxa_throw", "_abort")}
xlat.NATIVE_IMPORTS = set(plt.values())
prep = lambda ins: [(a, n, "push", f"0x{a + n:x}") if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) == a + n else (a, n, op, x) for a, n, op, x in ins]
g = {a: prep(i) for a, i in F.items() if isg(a)}
code, fixed = ['#include "xl_decl.h"'], []
for s in bad:
    if not isg(s): continue
    f = xlat.Func(s, g[s], g, plt)
    if f.err: print("   sigue sin traducir:", N[s], f.err); continue
    code.append(f.emit().replace(f"static void F_{s:x}", f"void F_{s:x}", 1)); fixed.append(s)
open(os.path.join(gen, "xl_extra.c"), "w").write("\n".join(code) + "\n")
fl = open(os.path.join(gen, "xl_faltan.c")).read().splitlines()
fl = [l for l in fl if not any(l.startswith(f"void F_{s:x}(") for s in fixed)]
open(os.path.join(gen, "xl_faltan.c"), "w").write("\n".join(fl) + "\n")
print("traducidas ahora:", len(fixed))
