"""Espera hasta que una captura de piloto2 parezca partida (bosque: verde y claro) o hasta que acabe la medida."""
import os, struct, sys, time, zlib, subprocess
d = sys.argv[1]; visto = set()
def media(p):
    b = open(p, "rb").read(); i = 8; idat = b""
    while i < len(b):
        n, = struct.unpack(">I", b[i:i+4]); k = b[i+4:i+8]
        if k == b"IDAT": idat += b[i+8:i+8+n]
        i += 12 + n
    raw = zlib.decompress(idat); W = 320; r = g = bl = 0; cnt = 0
    for y in range(0, 240, 4):
        row = raw[y*(W*3+1)+1:(y+1)*(W*3+1)]
        for q in range(0, W, 4):
            r += row[3*q]; g += row[3*q+1]; bl += row[3*q+2]; cnt += 1
    return r/cnt, g/cnt, bl/cnt
while True:
    for f in sorted(os.listdir(d)):
        if f in visto: continue
        visto.add(f)
        r, g, bl = media(os.path.join(d, f))
        if g > 35 and g > r and g > bl * 0.9:
            print("PARTIDA", f, f"rgb {r:.0f} {g:.0f} {bl:.0f}"); sys.exit(0)
    if subprocess.run(["pgrep", "callgrind-x86"], capture_output=True).returncode:
        print("MEDIDA_TERMINADA sin ver partida", sorted(visto)[-3:]); sys.exit(0)
    time.sleep(30)
