"""Regenera work/mixta/gen/xl_faltan.c: sustitutos para funciones del motor que la capa (runner/src/yyc.cpp + yyc_gml.inc)
aun no implementa, y para las funciones gml_* no traducibles. Uso: faltan.py DIR_GEN YYC.cpp YYC_GML.inc"""
import re, sys
gen, cpp, inc = sys.argv[1:4]
need = re.findall(r"^void IMP_(E\w+)\(CPU \*c\);", open(f"{gen}/xl_decl.h").read(), re.M)
have = set(re.findall(r"^IMPL\((E\w+)\)", open(cpp).read(), re.M)) | set(re.findall(r"^YYG\((E\w+),", open(inc).read(), re.M))
old = [l for l in open(f"{gen}/xl_faltan.c").read().splitlines() if l.startswith("void F_")]
out = ['#include "xl_decl.h"'] + old + [f'void IMP_{n}(CPU *c) {{ (void)c; falta("{n}"); }}' for n in need if n not in have]
open(f"{gen}/xl_faltan.c", "w").write("\n".join(out) + "\n")
print("funciones del motor:", len(need), "implementadas:", len([n for n in need if n in have]), "sustitutos:", len([n for n in need if n not in have]))
for n in need:
    if n not in have: print("  falta", n)
extra = sorted(have - set(need))
if extra: print("implementadas que no se usan (nombre mal escrito?):", extra)
