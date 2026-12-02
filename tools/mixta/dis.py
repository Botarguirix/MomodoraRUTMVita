"""Desensambla funciones del Mach-O de Mac por nombre (con nombres en las llamadas y quien las llama).
Uso: dis.py MACDB.pickle NOMBRE [NOMBRE...]   (NOMBRE exacto o subcadena unica; --callers para listar quien llama)"""
import pickle, re, sys

D = pickle.load(open(sys.argv[1], "rb"))
F, N, plt = D["funcs"], D["names"], D["plt"]
inv = {v: k for k, v in N.items()}
callers = "--callers" in sys.argv
for q in [a for a in sys.argv[2:] if not a.startswith("--")]:
    s = inv.get(q)
    if s is None:
        m = [n for n in inv if q in n and inv[n] in F]
        if len(m) != 1:
            print("no unico:", q, m[:10]); continue
        s = inv[m[0]]
    print(f"== {N[s]} @ {s:x}")
    for a, n, op, x in F[s]:
        nm = ""
        if op == "call" and re.match(r"^[0-9a-f]{8}$", x):
            t = int(x, 16); nm = plt.get(t) or N.get(t, "")
        print(f"  {a:x} {op} {x} {nm}")
    if callers:
        tgt = f"{s:08x}"
        for st, ins in F.items():
            for a, n, op, x in ins:
                if op == "call" and x == tgt:
                    print("  <- llamada desde", N.get(st), hex(a))
