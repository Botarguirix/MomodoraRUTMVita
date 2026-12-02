"""Tablas de salto (switch) con el formato PIC de clang/Mac en funciones gml_*:
    mov r,[base+i*4+desp] ; add r,base ; jmp r      (las entradas son distancias desde la base PIC)
Reescribe la carga como 'jmp DWORD PTR [i*4+TABLA]' sobre una tabla absoluta sintetica que entiende xlat.py, traduce de
nuevo esas funciones a xl_jt.c y quita sus versiones anteriores de los xl_NNN.c (que hay que recompilar).
Uso: jtfix.py MACDB.pickle MACHO DIR_GEN"""
import glob, os, pickle, re, struct, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import xlat  # noqa: E402

db, macho, gen = sys.argv[1:4]
D = pickle.load(open(db, "rb"))
F, N, stubs = D["funcs"], D["names"], D["plt"]
b = open(macho, "rb").read()
segs = [(va, fo, fs) for va, fo, fs, vs, nm in D["segs"]]
def rd32(a):
    for va, fo, fs in segs:
        if va <= a < va + fs: return struct.unpack_from("<i", b, fo + a - va)[0]
    return None
isg = lambda a: "gml_" in N.get(a, "")
starts = sorted(F)
SYN_BASE = 0x7f000000
syn = bytearray()
fixes = {}
for s in starts:
    if not isg(s): continue
    ins = F[s]
    pic = None
    for i, (a, n, op, x) in enumerate(ins):
        if op == "call" and x == f"{a + n:08x}" and i + 1 < len(ins) and ins[i + 1][2] == "pop": pic = a + n; break
    end = starts[starts.index(s) + 1] if starts.index(s) + 1 < len(starts) else s + 0x100000
    addrs = {a for a, _, _, _ in ins}
    new = list(ins); changed = False
    for i in range(2, len(ins)):
        a, n, op, x = ins[i]
        if op != "jmp" or not re.match(r"^e[a-z]{2}$", x): continue
        m = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})\+(e[a-z]{2})\*4\+(0x[0-9a-f]+)\]$", ins[i - 2][3]) if ins[i - 2][2] == "mov" else None
        m2 = None
        if not m:   # puede haber un mov intermedio (mov esi,ecx)
            for j in range(i - 1, max(0, i - 5), -1):
                mm = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})\+(e[a-z]{2})\*4\+(0x[0-9a-f]+)\]$", ins[j][3])
                if ins[j][2] == "mov" and mm and mm[1] == x: m = mm; m2 = j; break
        else: m2 = i - 2
        if not m and ins[i - 1][2] == "add":   # base PIC recargada de la pila y sumada desde memoria (scrChestStep):
            # mov r,[ebp-X] ; add r,DWORD PTR [r+i*4+desp] ; jmp r
            mm = re.match(r"^(e[a-z]{2}),DWORD PTR \[(e[a-z]{2})\+(e[a-z]{2})\*4\+(0x[0-9a-f]+)\]$", ins[i - 1][3])
            if mm and mm[1] == x and mm[2] == x: m = mm; m2 = i - 1
        if not m or pic is None: print("patron no reconocido en", N[s], hex(a)); continue
        idx, off = m[3], int(m[4], 16)
        targets = []
        for k in range(4096):
            e = rd32(pic + off + 4 * k)
            if e is None: break
            t = (pic + e) & 0xffffffff
            if t not in addrs or not (s <= t < end): break
            targets.append(t)
        if not targets: print("tabla vacia en", N[s], hex(a)); continue
        tab = SYN_BASE + len(syn)
        for t in targets: syn += struct.pack("<I", t)
        la, ln, _, _ = ins[m2]
        new[m2] = (la, ln, "jmp", f"DWORD PTR [{idx}*4+{tab:#x}]")
        fixes.setdefault(s, []).append((len(targets), tab, idx))
        changed = True
    if changed: F[s] = new
print("funciones con tablas:", len(fixes), {N[s]: v for s, v in fixes.items()})
# xlat: tabla sintetica y recuento de casos (no busca 'cmp' hacia atras)
counts = {tab: n for v in fixes.values() for n, tab, _ in v}
xlat.WBASE, xlat.WEND = SYN_BASE, SYN_BASE + len(syn) + 16
xlat.IMAGE = bytes(syn) + b"\0" * 16
def jt(ins, i, idx):
    m = re.match(r"^DWORD PTR (?:ds:)?\[(e[a-z]{2})\*4\+(0x[0-9a-f]+)\]$", ins[i][3])
    if not m or int(m[2], 16) not in counts: return None
    tab, n = int(m[2], 16), counts[int(m[2], 16)]
    ts = list(struct.unpack_from(f"<{n}I", xlat.IMAGE, tab - SYN_BASE))
    return ts if all(t in idx for t in ts) else None
xlat.jump_table = jt
cname = lambda n: "E" + re.sub(r"[^A-Za-z0-9_]", "_", n)
plt = {a: cname(n) for a, n in stubs.items()}
for a in F:
    if not isg(a): plt[a] = cname(N.get(a, f"x{a:x}"))
xlat.TRAP_IMPORTS = {cname(n) for n in ("__Unwind_Resume", "___clang_call_terminate", "___stack_chk_fail", "___cxa_rethrow", "___cxa_throw", "_abort")}
xlat.NATIVE_IMPORTS = set(plt.values())
prep = lambda ins: [(a, n, "push", f"0x{a + n:x}") if op == "call" and re.match(r"^[0-9a-f]{8}$", x) and int(x, 16) == a + n else (a, n, op, x) for a, n, op, x in ins]
g = {a: prep(i) for a, i in F.items() if isg(a)}
code = ['#include "xl_decl.h"']
done = []
for s in fixes:
    f = xlat.Func(s, g[s], g, plt)
    if f.err: print("  no traducible:", N[s], f.err); continue
    if f.indirect: print("  aviso: sigue con saltos indirectos:", N[s], f.indirect)
    code.append(f.emit().replace(f"static void F_{s:x}", f"void F_{s:x}", 1)); done.append(s)
open(os.path.join(gen, "xl_jt.c"), "w").write("\n".join(code) + "\n")
# quitar las versiones anteriores
touched = []
for fn in sorted(glob.glob(os.path.join(gen, "xl_[0-9][0-9][0-9].c"))) + [os.path.join(gen, "xl_extra.c")]:
    t = open(fn).read(); orig = t
    for s in done:
        h = f"void F_{s:x}(CPU *c) {{"
        if h in t:
            i = t.index(h); j = t.index("\n}\n", i) + 3; t = t[:i] + t[j:]
    if t != orig: open(fn, "w").write(t); touched.append(os.path.basename(fn))
print("traducidas de nuevo:", len(done), "archivos a recompilar:", touched)
