"""Funciones del Mach-O de Mac que leen o escriben unas direcciones de datos (resolviendo el truco PIC call/pop de clang).
Uso: refs.py MACDB.pickle DIR_HEX [DIR_HEX...]"""
import pickle, re, sys

D = pickle.load(open(sys.argv[1], "rb"))
F, N = D["funcs"], D["names"]
targets = {int(x, 16) for x in sys.argv[2:]}
for s, ins in F.items():
    pic = {}
    for i, (a, n, op, x) in enumerate(ins):
        if op == "call" and x == f"{a + n:08x}" and i + 1 < len(ins) and ins[i + 1][2] == "pop":
            pic[ins[i + 1][3]] = a + n
        for m in re.finditer(r"\[(e[a-z]{2})([+-]0x[0-9a-f]+)\]", x):
            if m[1] in pic:
                t = pic[m[1]] + int(m[2], 16)
                if t in targets:
                    print(f"{N.get(s, hex(s))} @ {a:x}: {op} {x}  -> {t:#x}")
        m = re.search(r"ds:(0x[0-9a-f]+)", x)
        if m and int(m[1], 16) in targets:
            print(f"{N.get(s, hex(s))} @ {a:x}: {op} {x}")
