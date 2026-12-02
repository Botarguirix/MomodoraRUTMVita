# Resume un registro del runner: FALLO / FALTA / "sin implementar" por sala (la sala sale de las lineas [room] A -> B).
# Uso: python fallos_por_sala.py vsrunner.log
import re, sys, collections
sala = "?"; cnt = collections.defaultdict(collections.Counter); orden = []; rec = {}
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.match(r"\[room\] \S+ -> (\S+)", ln)
    if m:
        sala = m[1]
        if sala not in orden: orden.append(sala)
        continue
    m = re.match(r"\[recorrido\] \d+/\d+ (\S+)(.*)", ln)
    if m: rec[m[1]] = m[2].strip()[:110]; continue
    m = re.search(r"FALLO (\d+).* en (\S+);", ln)
    if m: cnt[sala]["FALLO %s %s" % (m[1], m[2])] += 1; continue
    if re.search(r"FALTA|sin implementar|no implementad|desconocid", ln):
        cnt[sala][re.sub(r"[0-9]{3,}", "N", ln.strip())[:120]] += 1
print("salas visitadas:", len(orden), " con avisos:", len(cnt))
for s, c in cnt.items():
    print("==", s)
    for k, n in c.most_common(8): print("   %5d  %s" % (n, k))
