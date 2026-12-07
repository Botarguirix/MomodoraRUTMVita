"""Exporta los shaders (chunk SHDR) de game.ios / data.win a vsdata/shaders/N.{esv,esf,glv,glf}: GLSL ES para la Vita y GLSL de
escritorio para PC. Uso: python -I tools/mixta/exportar_shaders.py GAME_IOS VSDATA_DIR
Lo generado deriva del juego: solo uso personal."""
import os, struct, sys

d = open(sys.argv[1], "rb").read()
assert d[:4] == b"FORM", "no es un archivo FORM de GameMaker"
out = os.path.join(sys.argv[2], "shaders")
os.makedirs(out, exist_ok=True)
u32 = lambda p: struct.unpack_from("<I", d, p)[0]
o, ch = 8, {}
while o + 8 <= len(d):
    ch[d[o:o + 4].decode("latin-1")] = o + 8; o += 8 + u32(o + 4)
b = ch["SHDR"]
n = u32(b)
for k in range(n):
    p = u32(b + 4 + 4 * k)   # nombre, tipo, GLSL ES vertice/fragmento, GLSL vertice/fragmento, ...
    for i, ext in enumerate(("esv", "esf", "glv", "glf")):
        q = u32(p + 8 + 4 * i)
        with open(os.path.join(out, f"{k}.{ext}"), "wb") as f:
            f.write(d[q:d.index(b"\0", q)])
print(n, "shaders en", out)
