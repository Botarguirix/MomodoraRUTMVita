"""Icono y LiveArea PERSONALES a partir de imagenes propias del usuario.

Escribe en runner/vita/sce_sys_personal/ (ignorado por git: puede llevar arte del juego, solo para el VPK personal); CMake las
mete en el VPK si existen. Recorta cada imagen al tamano que pide la Vita y la guarda como PNG de 8 bits con paleta de 256.
El boton Iniciar (280x158) tapa el centro del fondo: (280,171)-(560,329). La LiveArea solo cambia en una instalacion limpia.

Uso:  python -I tools/make_livearea_personal.py <pic0> <fondo> <boton> <icono | juego.exe>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'runner', 'vita', 'sce_sys_personal')


def save_indexed(img, path):
    q = img.convert('RGB').quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    pal = q.getpalette()[:768]
    q.putpalette(pal + [0] * (768 - len(pal)))   # paleta completa: PNG de 8 bits (si no, error 0x8010113D)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    q.save(path, optimize=True)
    r = Image.open(path)
    assert r.mode == 'P' and len(r.getpalette()) == 768, path


def cover(img, w, h, fx=0.5, fy=0.5, res=Image.LANCZOS):
    k = max(w / img.width, h / img.height)
    s = img.resize((round(img.width * k), round(img.height * k)), res)
    x = min(max(0, round(s.width * fx - w / 2)), s.width - w)
    y = min(max(0, round(s.height * fy - h / 2)), s.height - h)
    return s.crop((x, y, x + w, y + h))


def icono(ruta):
    if not ruta.lower().endswith('.exe'):
        return cover(Image.open(ruta).convert('RGB'), 128, 128)
    from extract_exe_icon import biggest_icon
    ic = Image.new('RGBA', (128, 128), (6, 14, 26, 255))
    ic.alpha_composite(biggest_icon(ruta).convert('RGBA').resize((128, 128), Image.NEAREST))   # pixel art
    return ic


def main(pic0, fondo, boton, ico):
    save_indexed(cover(Image.open(pic0).convert('RGB'), 960, 544), os.path.join(OUT, 'pic0.png'))
    save_indexed(cover(Image.open(fondo).convert('RGB'), 840, 500), os.path.join(OUT, 'livearea', 'contents', 'bg.png'))
    save_indexed(cover(Image.open(boton).convert('RGB'), 280, 158), os.path.join(OUT, 'livearea', 'contents', 'startup.png'))
    save_indexed(icono(ico), os.path.join(OUT, 'icon0.png'))
    print('escrito en', os.path.normpath(OUT))


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
