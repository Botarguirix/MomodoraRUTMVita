"""Piloto para medir_partida3: igual que piloto2 (A cada pocos segundos, andar a la derecha), pero guarda una captura
cada 20 s con los segundos transcurridos en el nombre (t00040.png) porque sin recuento no hay volcados que numerar.
Los recuentos los activa a mano `tools/cg_ventana.sh` cuando una captura muestra la partida.
Uso: python3 -I piloto3.py :99 DIR_CAPTURAS MINUTOS"""
import ctypes, os, struct, sys, time, zlib

disp, shots, mins = sys.argv[1], sys.argv[2], float(sys.argv[3])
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
t0 = time.time()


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
    open(os.path.join(shots, f"t{int(time.time() - t0):05d}.png"), "wb").write(
        b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
        ch(b"IDAT", zlib.compress(rows, 6)) + ch(b"IEND", b""))


def pulsa(k, ms):
    code = x.XKeysymToKeycode(d, x.XStringToKeysym(k.encode()))
    t.XTestFakeKeyEvent(d, code, 1, 0)
    x.XFlush(d)
    fin = time.time() + ms / 1000
    while time.time() < fin:
        tick()
        time.sleep(0.2)
    t.XTestFakeKeyEvent(d, code, 0, 0)
    x.XFlush(d)


ultima = 0


def tick():
    global ultima
    if time.time() - ultima > 20:
        captura()
        ultima = time.time()


fin = time.time() + mins * 60
i = 0
while time.time() < fin:
    pulsa("a", 2500)
    tick()
    time.sleep(4)
    i += 1
    if i % 3 == 0:
        pulsa("Right", 6000)
        time.sleep(2)
captura()
