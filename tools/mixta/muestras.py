# Resuelve el volcado de --sample de vsrunner (direccion relativa a la base del exe, cuenta) a funciones.
# Uso: python tools/mixta/muestras.py build/pc/vsrunner.exe MUESTRAS [simbolos.tsv] [N]
#   Las funciones traducidas F_xxx se nombran con simbolos.tsv (direccion de Mac -> simbolo) si se da.
import bisect, collections, re, subprocess, sys
exe, mfile = sys.argv[1], sys.argv[2]
tsv = sys.argv[3] if len(sys.argv) > 3 else None
top = int(sys.argv[4]) if len(sys.argv) > 4 else 40
syms = []
for l in subprocess.run(["nm", "-n", "-C", exe], capture_output=True, text=True).stdout.splitlines():
    p = l.split(" ", 2)
    if len(p) == 3 and p[0] and p[1] in "tT": syms.append((int(p[0], 16), p[2]))
syms.sort(); addrs = [a for a, _ in syms]
base = 0x140000000
mac = {}
if tsv:
    for l in open(tsv, encoding="utf-8", errors="replace"):
        p = l.rstrip("\n").split("\t")
        if len(p) >= 3: mac[int(p[0], 16)] = p[2]
def nombre(n):
    m = re.fullmatch(r"(?:__wrap_)?F_([0-9a-f]+)", n)
    if m and int(m.group(1), 16) in mac:
        s = mac[int(m.group(1), 16)]
        g = re.search(r"(gml_[A-Za-z0-9_]+?)P9CInstance", s)
        return (g.group(1) if g else s) + " [" + n + "]"
    return n
cnt = collections.Counter(); total = 0
for l in open(mfile):
    a, n = l.split(); a = int(a, 16) + base; n = int(n); total += n
    i = bisect.bisect_right(addrs, a) - 1
    fuera = i < 0 or i == len(syms) - 1 or syms[i][1] in ("register_frame_ctor", "__CTOR_LIST__")
    cnt["(fuera del exe: sistema, controladores, espera)" if fuera else syms[i][1]] += n
print(f"{total} muestras")
for n, c in cnt.most_common(top):
    print(f"{100.0 * c / total:6.2f}%  {c:7d}  {nombre(n)[:150]}")
