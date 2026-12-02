"""Captura la pantalla de un servidor X (Xvfb) a PNG sin dependencias: python3 -I xshot.py :99 salida.png"""
import ctypes, ctypes.util, struct, sys, zlib

x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XGetImage.restype = ctypes.c_void_p
x.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                        ctypes.c_ulong, ctypes.c_int]


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
                ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


d = x.XOpenDisplay(sys.argv[1].encode())
if not d:
    sys.exit("no hay display")
root = x.XDefaultRootWindow(d)
w, h = int(sys.argv[3]) if len(sys.argv) > 3 else 1280, int(sys.argv[4]) if len(sys.argv) > 4 else 720
img = ctypes.cast(x.XGetImage(d, root, 0, 0, w, h, 0xFFFFFFFF, 2), ctypes.POINTER(XImage)).contents
raw = ctypes.string_at(img.data, img.bytes_per_line * h)
rows = b"".join(b"\0" + bytes(c for p in range(w) for c in (raw[y * img.bytes_per_line + 4 * p + 2],
                                                             raw[y * img.bytes_per_line + 4 * p + 1],
                                                             raw[y * img.bytes_per_line + 4 * p])) for y in range(h))
chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
open(sys.argv[2], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                              chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))
print("ok", w, h)
