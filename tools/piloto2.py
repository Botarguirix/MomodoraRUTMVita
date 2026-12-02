"""Piloto simple para la medida: pulsa A cada cierto tiempo (avanza menus; en partida salta) y alterna andar a la
derecha; guarda una captura pequena por minuto con el numero de volcado en el nombre, para localizar luego
los frames de partida. Uso: python3 -I piloto2.py :99 DIR_CALLGRIND DIR_CAPTURAS MINUTOS"""
import ctypes, os, struct, sys, time, zlib

disp, cgdir, shots, mins = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
os.makedirs(shots, exist_ok=True)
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
x.XFree.argtypes = [ctypes.c_void_p]


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
                ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


d = x.XOpenDisplay(disp.encode())
root = x.XDefaultRootWindow(d)
W, H = 320, 240


def volcados():
    return sum(1 for f in os.listdir(cgdir) if f.endswith("-01"))


def captura():
    p = x.XGetImage(d, root, 0, 0, W, H, 0xFFFFFFFF, 2)
    img = ctypes.cast(p, ctypes.POINTER(XImage)).contents
    raw = ctypes.string_at(img.data, img.bytes_per_line * H)
    bpl = img.bytes_per_line
    x.XFree(img.data)
    x.XFree(p)
    rows = b"".join(b"\0" + bytes(c for q in range(W) for c in (raw[y * bpl + 4 * q + 2], raw[y * bpl + 4 * q + 1],
                                                                   raw[y * bpl + 4 * q])) for y in range(H))
    ch = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xFFFFFFFF)
    open(os.path.join(shots, f"v{volcados():05d}.png"), "wb").write(
        b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
        ch(b"IDAT", zlib.compress(rows, 6)) + ch(b"IEND", b""))


def pulsa(k, ms):
    code = x.XKeysymToKeycode(d, x.XStringToKeysym(k.encode()))
    t.XTestFakeKeyEvent(d, code, 1, 0)
    x.XFlush(d)
    time.sleep(ms / 1000)
    t.XTestFakeKeyEvent(d, code, 0, 0)
    x.XFlush(d)


fin = time.time() + mins * 60
ultima = 0
i = 0
while time.time() < fin:
    if time.time() - ultima > 60:
        captura()
        ultima = time.time()
    pulsa("a", 2500)
    time.sleep(4)
    i += 1
    if i % 3 == 0:
        pulsa("Right", 6000)
        time.sleep(2)
captura()
