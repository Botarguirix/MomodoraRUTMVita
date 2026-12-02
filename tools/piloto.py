"""Piloto para la medida bajo callgrind: reconoce pantallas por firma (32x18 gris) y pulsa teclas.
Uso: python3 -I piloto.py :99 firmas.json DIR_CALLGRIND LOG [frames_de_juego]
Escribe en LOG cada cambio de pantalla con el numero de volcado de callgrind en ese momento."""
import ctypes, json, os, sys, time

disp, firmas, cgdir, logp = sys.argv[1:5]
FRAMES_JUEGO = int(sys.argv[5]) if len(sys.argv) > 5 else 400
x = ctypes.CDLL("libX11.so.6")
t = ctypes.CDLL("libXtst.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XGetImage.restype = ctypes.c_void_p
x.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                        ctypes.c_ulong, ctypes.c_int]

x.XStringToKeysym.restype = ctypes.c_ulong
x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
t.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
x.XFlush.argtypes = [ctypes.c_void_p]


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
                ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


d = x.XOpenDisplay(disp.encode())
root = x.XDefaultRootWindow(d)
REF = json.load(open(firmas))


def firma():
    p = x.XGetImage(d, root, 0, 0, 1280, 720, 0xFFFFFFFF, 2)
    img = ctypes.cast(p, ctypes.POINTER(XImage)).contents
    raw = ctypes.string_at(img.data, img.bytes_per_line * 720)
    out = []
    for by in range(18):
        for bx in range(32):
            s = 0
            for yy in range(by * 40 + 5, by * 40 + 40, 10):
                for xx in range(bx * 40 + 5, bx * 40 + 40, 10):
                    o = yy * img.bytes_per_line + 4 * xx
                    s += (raw[o] * 114 + raw[o + 1] * 587 + raw[o + 2] * 299) // 1000
            out.append(s // 16)
    x.XFree(ctypes.c_void_p(img.data))
    x.XFree(ctypes.c_void_p(p))
    return out


def pulsa(k, ms):
    code = x.XKeysymToKeycode(d, x.XStringToKeysym(k.encode()))
    t.XTestFakeKeyEvent(d, code, 1, 0)
    x.XFlush(d)
    time.sleep(ms / 1000)
    t.XTestFakeKeyEvent(d, code, 0, 0)
    x.XFlush(d)


def volcados():
    return sum(1 for f in os.listdir(cgdir) if f.endswith("-01"))


def log(s):
    with open(logp, "a") as f:
        f.write(f"{time.strftime('%H:%M:%S')} volcado {volcados()} {s}\n")


ACCION = {"titulo": "Return", "archivos": "a", "archivo_start": "a", "controles": "a", "dificultad": "a"}
HOLD = 5000           # bajo callgrind un frame tarda ~2 s: mantener la tecla varios frames
ultimo, inicio_juego = None, None
log("piloto en marcha")
while True:
    f = firma()
    dist = {n: sum(abs(a - b) for a, b in zip(f, r)) / len(f) for n, r in REF.items()}
    n, dv = min(dist.items(), key=lambda kv: kv[1])
    if dv > 25 or sum(f) / len(f) < 3:
        n = "otra"
    if n != ultimo:
        log(f"pantalla {n} (distancia {dv:.1f})")
        ultimo = n
    if n in ACCION:
        pulsa(ACCION[n], HOLD)
        log(f"pulsada {ACCION[n]}")
        time.sleep(8)
    elif n == "juego" or (inicio_juego is not None):
        if inicio_juego is None:
            inicio_juego = volcados()
            log("EMPIEZA_JUEGO")
        # andar a la derecha a ratos para que haya movimiento y desplazamiento de camara
        pulsa("Right", 6000)
        if volcados() - inicio_juego > FRAMES_JUEGO:
            log("FIN_MEDIDA")
            break
    time.sleep(3)
