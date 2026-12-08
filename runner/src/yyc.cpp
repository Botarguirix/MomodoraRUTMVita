// Momodora (ruta mixta): puente entre el runner (motor) y la logica YYC traducida del ejecutable de Mac.
// La logica traducida (work/mixta/gen, generada por tools/mixta/xlall.py) corre sobre una CPU x86 emulada en registros y
// una memoria de invitado de 32 MiB: la imagen Mach-O en sus direcciones + un monton propio. Aqui se implementan las
// funciones del motor de YoYo a las que llama (IMP_*), delegando en el runner. Ver docs/RUTA_MIXTA.md.
#include "runtime.h"
#include "yyc.h"
#include <chrono>
#ifdef __vita__
#include <psp2/kernel/processmgr.h>
#endif
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <unordered_set>
#include <csignal>
#include <cstdlib>
#include "gfx.h"
#include "debugtour.h"

extern "C" {
#define XL_HOST   // el puente asigna gmem
#ifdef __vita__   // como la logica traducida en la Vita: sin comprobar limites en cada acceso a la memoria del invitado (PC si comprueba)
#define XL_NOCHECK
#endif
#include "xlrt_mac.h"
extern const int XL_N;
extern const uint32_t XL_ADDR[];
extern void (*const XL_FN[])(CPU *);
extern const char *const XL_NAME[];
uint8_t *gmem;
jmp_buf gfault;
uint32_t gfault_addr;
void CALLI(CPU *c, uint32_t t);
void falta(const char *n);
}

namespace vs {

std::string gYycExe;
static Game* G = nullptr;
static bool gOn = false;

// ------------------------------------------------------------------ registro de avisos (una vez por clave)
static std::unordered_set<std::string> gWarned;
static void warn1(const std::string& k) { if (gWarned.insert(k).second) logf("[yyc] %s\n", k.c_str()); }

// ------------------------------------------------------------------ monton del invitado (clases de tamano)
static uint32_t gHeapTop = ARENA;
static uint32_t gWatchBlk = 0;   // diagnostico: primer bloque de instancia (oMain)
static int gDoubleFree = 0;
static const char* gImpName(); static const char* gLastName();
static std::vector<uint32_t> gFree[20];
static uint32_t galloc(uint32_t n) {
    uint32_t sz = 16; int k = 0; while (sz < n + 16) { sz <<= 1; k++; }
    uint32_t p;
    if (k < 20 && !gFree[k].empty()) { p = gFree[k].back(); gFree[k].pop_back(); }
    else {
        p = (gHeapTop + 15) & ~15u; gHeapTop = p + sz;
        if (gHeapTop > ARENA + ARENA_SIZE) { logf("[yyc] monton del invitado lleno\n"); FAULT(30); }
    }
    ST32(p, (uint32_t)k); ST32(p + 4, 0xA110C8EDu);
    memset(gmem + p + 16, 0, sz - 16);
    return p + 16;
}
static void gfree(uint32_t a) {
    if (a < ARENA + 16 || a >= ARENA + ARENA_SIZE) return;
    uint32_t k = LD32(a - 16);
    if (LD32(a - 12) != 0xA110C8EDu) { gDoubleFree++; if (gDoubleFree <= 5) logf("[yyc] liberacion doble o invalida de %08x (capa %s, ultima %s)\n", a, gImpName(), gLastName()); return; }
    ST32(a - 12, 0xF4EEF4EEu);
    if (k < 20) gFree[k].push_back(a - 16);
}
static inline void chk(uint32_t p, uint32_t n) { if (p < 0x1000 || p > WSIZE - n) { gfault_addr = p; FAULT(11); } }
static std::string gstr(uint32_t a) { if (!a) return std::string(); return std::string((const char*)gmem + a); }

// ------------------------------------------------------------------ RValue del invitado (16 bytes: valor, flags, tipo)
enum { K_REAL = 0, K_STRING = 1, K_ARRAY = 2, K_PTR = 3, K_VEC3 = 4, K_UNDEF = 5, K_OBJ = 6, K_INT32 = 7, K_INT64 = 10, K_BOOL = 13 };
static uint32_t rkind(uint32_t p) { return LD32(p + 12) & 0xffffffu; }
// cadena: bloque {char* datos, refcount, longitud}
static uint32_t newStr(const std::string& s) {
    uint32_t d = galloc((uint32_t)s.size() + 1); memcpy(gmem + d, s.c_str(), s.size() + 1);
    uint32_t b = galloc(12); ST32(b, d); ST32(b + 4, 1); ST32(b + 8, (uint32_t)s.size());
    return b;
}
static void rfree(uint32_t p);
// array: bloque {refcount, nfilas, filas*}; fila {longitud, capacidad, datos*}
static void arrRelease(uint32_t a) {
    int rc = (int)LD32(a) - 1; ST32(a, (uint32_t)rc);
    if (rc > 0) return;
    uint32_t nr = LD32(a + 4), rows = LD32(a + 8);
    for (uint32_t r = 0; r < nr; r++) {
        uint32_t len = LD32(rows + 12 * r), data = LD32(rows + 12 * r + 8);
        for (uint32_t i = 0; i < len; i++) rfree(data + 16 * i);
        gfree(data);
    }
    gfree(rows); gfree(a);
}
static void rfree(uint32_t p) {
    uint32_t k = rkind(p);
    if (k == K_STRING) {
        uint32_t b = LD32(p);
        if (b) { int rc = (int)LD32(b + 4) - 1; ST32(b + 4, (uint32_t)rc); if (rc <= 0) { gfree(LD32(b)); gfree(b); } }
    } else if (k == K_ARRAY) {
        uint32_t a = LD32(p); if (a) arrRelease(a);
    }
    ST32(p + 12, K_UNDEF); ST32(p, 0); ST32(p + 4, 0);
}
static void rsetReal(uint32_t p, double d) { rfree(p); ST64(p, DQ(d)); ST32(p + 8, 0); ST32(p + 12, K_REAL); }
static void rsetStr(uint32_t p, const std::string& s) { rfree(p); ST32(p, newStr(s)); ST32(p + 4, 0); ST32(p + 8, 0); ST32(p + 12, K_STRING); }
static void rretain(uint32_t p) {
    uint32_t k = rkind(p);
    if (k == K_STRING && LD32(p)) ST32(LD32(p) + 4, LD32(LD32(p) + 4) + 1);
    else if (k == K_ARRAY && LD32(p)) ST32(LD32(p), LD32(LD32(p)) + 1);
}
static void rcopy(uint32_t d, uint32_t s) {   // d = s (con referencias)
    if (d == s) return;
    chk(d, 16); chk(s, 16); rretain(s); rfree(d); memcpy(gmem + d, gmem + s, 16);
}
static double rreal(uint32_t p) {
    switch (rkind(p)) {
    case K_REAL: case K_BOOL: return QD(LD64(p));
    case K_INT32: return (double)(int32_t)LD32(p);
    case K_INT64: return (double)(int64_t)LD64(p);
    case K_PTR: case K_OBJ: return (double)LD32(p);
    case K_UNDEF: return 0;
    case K_STRING: warn1("cadena usada como numero"); return 0;
    default: warn1("tipo " + std::to_string(rkind(p)) + " usado como numero"); return 0;
    }
}
static bool risStr(uint32_t p) { return rkind(p) == K_STRING; }
static std::string rstr(uint32_t p) {
    if (risStr(p)) { uint32_t b = LD32(p); return b ? gstr(LD32(b)) : std::string(); }
    return Value(rreal(p)).toString();
}
static Value toValue(uint32_t p) {
    switch (rkind(p)) {
    case K_STRING: return Value::str(rstr(p));
    case K_UNDEF: return Value::undef();
    case K_ARRAY: warn1("array pasado a una funcion integrada del runner (no soportado)"); return Value();
    default: return Value(rreal(p));
    }
}
static uint32_t arrLval(uint32_t v, int idx);
static void fromValue(uint32_t p, const Value& v) {
    if (v.isStr()) rsetStr(p, v.sref());
    else if (v.isUndef()) rfree(p);
    else if (v.isArr()) {   // array devuelto por una integrada (tile_get_ids...): se crea en la memoria del invitado
        rfree(p);
        uint32_t a = galloc(12); ST32(a, 1); ST32(a + 4, 0); ST32(a + 8, 0);
        ST32(p, a); ST32(p + 4, 0); ST32(p + 8, 0); ST32(p + 12, K_ARRAY);
        const auto& rows = v.a->rows;
        for (size_t r = 0; r < rows.size(); r++)
            for (size_t c = 0; c < rows[r].size(); c++) { uint32_t e = arrLval(p, (int)(r * 32000 + c)); fromValue(e, rows[r][c]); }
    }
    else rsetReal(p, v.r);
}
static void rfresh(uint32_t p) { chk(p, 16); memset(gmem + p, 0, 16); ST32(p + 12, K_UNDEF); }   // olvidar sin liberar
static void outValue(uint32_t p, const Value& v) { rfresh(p); fromValue(p, v); }
// elemento de array (indice plano fila*32000+columna), creando y con copia al escribir
static uint32_t arrLval(uint32_t v, int idx) {
    if (idx < 0) { warn1("indice de array negativo"); idx = 0; }
    int row = idx / 32000, col = idx % 32000;
    uint32_t a;
    if (rkind(v) != K_ARRAY || !LD32(v)) {
        rfree(v); a = galloc(12); ST32(a, 1); ST32(v, a); ST32(v + 4, 0); ST32(v + 8, 0); ST32(v + 12, K_ARRAY);
    } else {
        a = LD32(v);
        if (LD32(a) > 1) {   // copia al escribir
            uint32_t n = galloc(12), nr = LD32(a + 4), rows = LD32(a + 8);
            ST32(n, 1); ST32(n + 4, nr);
            uint32_t nrows = nr ? galloc(12 * nr) : 0; ST32(n + 8, nrows);
            for (uint32_t r = 0; r < nr; r++) {
                uint32_t len = LD32(rows + 12 * r), data = LD32(rows + 12 * r + 8);
                uint32_t nd = len ? galloc(16 * len) : 0;
                for (uint32_t i = 0; i < len; i++) { memcpy(gmem + nd + 16 * i, gmem + data + 16 * i, 16); rretain(nd + 16 * i); }
                ST32(nrows + 12 * r, len); ST32(nrows + 12 * r + 4, len); ST32(nrows + 12 * r + 8, nd);
            }
            ST32(a, LD32(a) - 1); a = n; ST32(v, a);
        }
    }
    uint32_t nr = LD32(a + 4);
    if ((uint32_t)row >= nr) {
        uint32_t nrows = galloc(12 * (row + 1)), rows = LD32(a + 8);
        if (nr) { memcpy(gmem + nrows, gmem + rows, 12 * nr); gfree(rows); }
        ST32(a + 4, row + 1); ST32(a + 8, nrows);
    }
    uint32_t rh = LD32(a + 8) + 12 * row, len = LD32(rh), cap = LD32(rh + 4), data = LD32(rh + 8);
    if ((uint32_t)col >= len) {
        if ((uint32_t)col >= cap) {
            uint32_t ncap = std::max<uint32_t>(col + 1, cap * 2 + 4), nd = galloc(16 * ncap);
            if (len) { memcpy(gmem + nd, gmem + data, 16 * len); gfree(data); }
            data = nd; cap = ncap; ST32(rh + 4, cap); ST32(rh + 8, data);
        }
        for (uint32_t i = len; i <= (uint32_t)col; i++) { ST64(data + 16 * i, 0); ST32(data + 16 * i + 8, 0); ST32(data + 16 * i + 12, K_REAL); }
        ST32(rh, col + 1);
    }
    return data + 16 * col;
}
static uint32_t gZeroRV;   // RValue real 0 (lectura de elementos inexistentes)
static uint32_t arrGet(uint32_t v, int idx) {
    if (rkind(v) != K_ARRAY || !LD32(v) || idx < 0) return gZeroRV;
    int row = idx / 32000, col = idx % 32000;
    uint32_t a = LD32(v);
    if ((uint32_t)row >= LD32(a + 4)) return gZeroRV;
    uint32_t rh = LD32(a + 8) + 12 * row;
    if ((uint32_t)col >= LD32(rh)) return gZeroRV;
    return LD32(rh + 8) + 16 * col;
}

// ------------------------------------------------------------------ instancias del lado YYC
#define MAGIC_GETREF 0x01fe0000u
#define MAGIC_BAD 0x01fe0010u
static uint32_t gVtable, gGlobalBlk;
static std::vector<uint32_t> gGlobalSlots, gOrphanSlots;
// Variables de instancia compactas: las casillas llegan a ~850 y una particula usa 4, asi que una tabla por casilla eran 1-3 KB
// por instancia (crear 960 explosiones en un frame: 45 ms en la Vita). Cada objeto numera las casillas que usan sus instancias.
struct YyLayout { std::vector<uint16_t> pos; uint32_t n = 0; };   // casilla -> posicion + 1 (0 = sin usar)
static std::vector<YyLayout> gYyLay;
static inline YyLayout& layOf(const Instance* i) { size_t o = (size_t)(i->obj + 1); if (o >= gYyLay.size()) gYyLay.resize(o + 256); return gYyLay[o]; }
static inline uint32_t slotPeek(const Instance* i, uint32_t slot) {   // 0 si la instancia no tiene esa variable
    const YyLayout& L = layOf(i); uint32_t p = slot < L.pos.size() ? L.pos[slot] : 0;
    return p && p <= i->yyslots.size() ? i->yyslots[p - 1] : 0;
}
static inline size_t slotEnd(const Instance* i) { return layOf(i).pos.size(); }
static uint32_t guestOf(Instance* i) {
    if (!i) return 0;
    if (!i->yy) yycAttach(*G, i);
    return i->yy;
}
static std::vector<Instance*> gHostTab;   // bloque YYC -> Instance (indice guardado en el bloque, +12)
static std::vector<uint32_t> gHostFree;
static Instance* hostOf(uint32_t gi) {
    if (!gi || gi == gGlobalBlk) return nullptr;
    uint32_t k = LD32(gi + 12);
    if (k && k < gHostTab.size()) return gHostTab[k];
    int id = (int)LD32(gi + 4);
    Instance* const* p = G->byId.get(id);
    return p ? *p : nullptr;
}
void yycAttach(Game&, Instance* i) {
    if (i->yy) return;
    uint32_t b = galloc(16); ST32(b, gVtable); ST32(b + 4, (uint32_t)i->id); ST32(b + 8, 0x4e495959u);
    if (gHostTab.empty()) gHostTab.push_back(nullptr);
    uint32_t k; if (!gHostFree.empty()) { k = gHostFree.back(); gHostFree.pop_back(); gHostTab[k] = i; } else { k = (uint32_t)gHostTab.size(); gHostTab.push_back(i); }
    ST32(b + 12, k);
    i->yy = b;
    if (!gWatchBlk) gWatchBlk = b;
}
void yycDetach(Game&, Instance* i) {
    for (uint32_t a : i->yyslots) if (a) { rfree(a); gfree(a); }
    i->yyslots.clear();
    if (i->yy) { uint32_t k = LD32(i->yy + 12); if (k && k < gHostTab.size() && gHostTab[k] == i) { gHostTab[k] = nullptr; gHostFree.push_back(k); } gfree(i->yy); i->yy = 0; }
}
static uint32_t varRef(uint32_t obj, uint32_t slot) {
    std::vector<uint32_t>* v;
    if (slot > 65535) { warn1("casilla de variable fuera de rango"); slot = 0; }
    if (obj == gGlobalBlk) v = &gGlobalSlots;
    else if (Instance* i = hostOf(obj)) {
        YyLayout& L = layOf(i);
        if (slot >= L.pos.size()) L.pos.resize(slot + 64, 0);
        uint32_t p = L.pos[slot];
        if (!p) p = L.pos[slot] = (uint16_t)++L.n;
        auto& s = i->yyslots;
        if (p > s.size()) { s.reserve(L.n); s.resize(L.n, 0); }
        uint32_t& a = s[p - 1];
        if (!a) { uint32_t q = galloc(16); ST32(q + 12, K_UNDEF); a = q; }
        return a;
    } else { warn1("variable de una instancia inexistente"); v = &gOrphanSlots; }
    if (slot >= v->size()) v->resize(slot + 64, 0);
    uint32_t a = (*v)[slot];
    if (!a) { a = galloc(16); ST32(a + 12, K_UNDEF); (*v)[slot] = a; }
    return a;
}

// ------------------------------------------------------------------ CPU: argumentos, retornos, llamadas anidadas
#define ARG(i) LD32(c->r[4] + 4 + 4 * (i))
static inline void ret32(CPU* c, uint32_t v) { c->r[0] = v; c->r[4] += 4; }
static inline void retSret(CPU* c, uint32_t p) { c->r[0] = p; c->r[4] += 8; }
static inline void retD(CPU* c, double d) { F87 t = {d, 0, 0, 1}; st_push(c, t); c->r[4] += 4; }
static std::vector<std::string> gFnPlain;
static std::vector<char> gFnKind;   // 'e' evento/sala, 's' script, 'c' constructor
static const char* gImp = "";   // funcion de la capa en curso (diagnostico)
// ---- perfilador (YYC_PERFIL en PC; save/yycperfil en la Vita): tiempo en codigo traducido, capa e integradas del runner
#ifdef __vita__
static inline double nowUs() { return (double)sceKernelGetProcessTimeWide(); }
#else
static inline double nowUs() { return std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
#endif
double momoNowUs() { return nowUs(); }   // fn_momo.cpp (save/pmstat)
bool gYycPerf = false;
double gYycLentoUs = 0;   // umbral de "evento lento" (us): YYC_LENTO_US en PC; en la Vita, el numero escrito en save/yycperfil
static double gPfEvent = 0, gPfImp = 0, gPfBuiltin = 0; static long gPfImpN = 0, gPfBuiltinN = 0; static int gPfDepthImp = 0;
static std::unordered_map<std::string, std::pair<double, long>> gPfFn;
static std::unordered_map<const char*, std::pair<double, long>> gPfImpFn;
static std::unordered_map<int, std::pair<double, long>> gPfEvFn;   // por funcion traducida de nivel exterior (inclusivo)
static bool gYycPerfCapa = false;   // cronometrar cada llamada de la capa: solo PC (YYC_PERFIL_CAPA); en la Vita el reloj es una llamada al sistema y falsea
static const char* gLast[16] = {}; static int gLastN = 0;   // ultimas funciones integradas llamadas (diagnostico, sin coste)
static bool gCountOn = false;
static std::unordered_map<std::string, long> gCount;   // llamadas por funcion integrada (YYC_CUENTA)
static inline void noteCall(const char* n) { gLast[gLastN++ & 15] = n; if (gCountOn) gCount[n]++; }
static void dumpCounts() {
    std::vector<std::pair<long, std::string>> v; for (auto& [k, n] : gCount) v.push_back({n, k});
    std::sort(v.rbegin(), v.rend()); std::string o; for (size_t i = 0; i < v.size(); i++) if (i < 60 || v[i].second.find("audio") != std::string::npos) o += v[i].second + "=" + std::to_string(v[i].first) + " ";
    logf("[yyc] llamadas por funcion integrada: %s", o.c_str()); logf("%c", 10);
}
static CPU gCpu[48];
static int gDepth = 0;
struct CtxSave { Instance* self; Instance* other; };
static std::vector<CtxSave> gCtx;
static std::vector<int> gFnStack;

static uint32_t runFn(int fn, const uint32_t* args, int nargs) {
    if (gDepth >= 48) { logf("[yyc] demasiadas llamadas anidadas\n"); return 0; }
    CPU& c = gCpu[gDepth];
    memset(&c, 0, sizeof c); c.fcw = 0x037f; c.budget = 5000000;
    uint32_t esp = gDepth ? gCpu[gDepth - 1].r[4] - 256 : STACKTOP;
    esp = (esp - 4 * nargs) & ~15u;   // ABI i386 de Mac: pila alineada a 16 en la llamada (clang usa movaps en la pila)
    for (int k = 0; k < nargs; k++) ST32(esp + 4 * k, args[k]);
    esp -= 4; ST32(esp, 0xDEAD0000u);
    c.r[4] = esp;
    gFnStack.push_back(fn);
    static int traza = getenv("YYC_TRAZA") ? atoi(getenv("YYC_TRAZA")) : 0;
    if (traza > 0 && !gFnKind.empty() && gFnKind[fn] != 'c') { traza--; logf("[traza] %*s%s\n", gDepth * 2, "", gFnPlain.empty() ? XL_NAME[fn] : gFnPlain[fn].c_str()); }
    if (gDepth == 0) {
        size_t evs = G->evStack.size(), ctxs = gCtx.size();
        int st = setjmp(gfault);
        if (st) {
            std::string chain;
            for (int f : gFnStack) { if (!chain.empty()) chain += " > "; chain += gFnPlain.empty() ? XL_NAME[f] : gFnPlain[f]; }
            logf("[yyc] FALLO %d%s (direccion %08x) en %s; capa: %s\n", st, st == 14 ? " (bucle sin fin?)" : "", gfault_addr, chain.c_str(), gImp);
            std::string last; for (int k = 0; k < 16; k++) { const char* n = gLast[(gLastN + k) % 16]; if (n) { last += n; last += " "; } }
            logf("[yyc]   ultimas llamadas: %s\n", last.c_str());
            gDepth = 0; gFnStack.clear(); gImp = ""; G->evStack.resize(evs); gCtx.resize(ctxs);
            return 0;
        }
    }
    gDepth++;
    double tEv = (gYycPerf && gDepth == 1) ? nowUs() : 0;
    XL_FN[fn](&c);
    if (gYycPerf && gDepth == 1) { double dt = nowUs() - tEv; gPfEvent += dt; auto& e = gPfEvFn[fn]; e.first += dt; e.second++;
        static const double thrLento = gYycLentoUs > 0 ? gYycLentoUs : getenv("YYC_LENTO_US") ? atof(getenv("YYC_LENTO_US")) : 8000;
        if (dt > thrLento) logf("[yycperfil] evento lento: %s %.1f ms (frame %d, sala %s)%c", gFnPlain.empty() ? XL_NAME[fn] : gFnPlain[fn].c_str(), dt / 1000, G->frame, G->d.rooms[G->room].name.c_str(), 10); }
    gDepth--;
    gFnStack.pop_back();
    return c.r[0];
}

// ------------------------------------------------------------------ nombres: funciones traducidas, integradas, scripts
static std::unordered_map<std::string, int> gFnByName;   // nombre gml (sin decorar) -> indice
static const char* kYYBuiltins[] = {
#include "yyc_integradas.inc"
    nullptr};
static std::vector<int> gBvOfYY;                           // indice de integrada YYC -> BV del runner (0 = no soportada)
static std::vector<std::string> gLegacyName;               // g_FUNC id -> nombre
static std::vector<BuiltinFn> gLegacyFn;
static std::vector<int> gLegacyScript;                     // g_FUNC id -> funcion traducida (script) o -1
int builtinVarByName(const std::string& n);                // runtime.cpp

static BuiltinFn findBuiltin(const std::string& n) {
    auto& reg = builtinRegistry();
    auto it = reg.find(n);
    if (it != reg.end()) return it->second;
    std::string a = n; size_t p;
    if ((p = a.find("colour")) != std::string::npos) a.replace(p, 6, "color");
    else if ((p = a.find("color")) != std::string::npos) a.replace(p, 5, "colour");
    it = reg.find(a);
    return it != reg.end() ? it->second : nullptr;
}
// el nombre como const char*: los adaptadores YYGML_* pasaban un literal y se construia un std::string en cada llamada
static Value callBuiltin(const char* name, BuiltinFn f, Instance* self, Instance* other, std::vector<Value>& args) {
    if (!f) { warn1(std::string("falta la funcion integrada ") + name); return Value(); }
    Ctx cx{self, other ? other : self};
    if (gYycPerf) { double t0 = nowUs(); Value r = f(*G, cx, args.data(), (int)args.size()); double dt = nowUs() - t0; gPfBuiltin += dt; gPfBuiltinN++; auto& e = gPfFn[name]; e.first += dt; e.second++;
        static const double thrInt = getenv("YYC_INTEGRADA_US") ? atof(getenv("YYC_INTEGRADA_US")) : 5000;
        if (dt > thrInt) logf("[yycperfil] integrada lenta: %s %.3f ms (frame %d)%c", name, dt / 1000, G ? G->frame : -1, 10); return r; }
    { extern bool gGpuDbgIn; void gpuDbgCall(const std::string&, const Value*, int, bool); bool gpuDbgEarly();
      if (gGpuDbgIn || gpuDbgEarly()) { gpuDbgCall(name, args.data(), (int)args.size(), false); Value r = f(*G, cx, args.data(), (int)args.size()); gpuDbgCall(name, nullptr, 0, true); return r; } }
    return f(*G, cx, args.data(), (int)args.size());
}
static Instance* curSelf() { return gCtx.empty() ? nullptr : gCtx.back().self; }
static Instance* curOther() { return gCtx.empty() ? nullptr : gCtx.back().other; }

// ------------------------------------------------------------------ CALLI y fallos
extern "C" void CALLI(CPU* c, uint32_t t) {
    if (t == MAGIC_GETREF) { ret32(c, varRef(ARG(0), ARG(1))); return; }   // lo mas frecuente: self->vtable[2]
    const uint32_t* p = std::lower_bound(XL_ADDR, XL_ADDR + XL_N, t);
    if (p != XL_ADDR + XL_N && *p == t) { int fn = (int)(p - XL_ADDR); gFnStack.push_back(fn); XL_FN[fn](c); gFnStack.pop_back(); return; }
    if (t == MAGIC_GETREF) { ret32(c, varRef(ARG(0), ARG(1))); return; }
    warn1("salto indirecto a " + std::to_string(t) + " desde la llamada en " + std::to_string(LD32(c->r[4])) + " (eax " + std::to_string(c->r[0]) + ", ecx " + std::to_string(c->r[1]) + ") objeto " + std::to_string(LD32(c->r[4] + 4)) + " con [0]=" + std::to_string(LD32(LD32(c->r[4] + 4))) + " [4]=" + std::to_string(LD32(LD32(c->r[4] + 4) + 4)) + " [8]=" + std::to_string(LD32(LD32(c->r[4] + 4) + 8)) + "; vtable " + std::to_string(gVtable));
    gfault_addr = t; FAULT(12);
}
extern "C" void falta(const char* n) { warn1(std::string("falta en la capa: ") + n); FAULT(20); }

static void vtWatch(const char* who);
#define IMPL(n) static void IMPB_##n(CPU* c); extern "C" void IMP_##n(CPU* c) { const char* sv = gImp; gImp = #n;\
    if (gYycPerfCapa && !gPfDepthImp) { gPfDepthImp++; double t0 = nowUs(); IMPB_##n(c); double dt = nowUs() - t0; gPfImp += dt; gPfImpN++; auto& e = gPfImpFn[#n]; e.first += dt; e.second++; gPfDepthImp--; if (dt > 300 && getenv("YYC_CAPA_LENTA")) logf("[yycperfil] capa lenta: %s %.2f ms (frame %d)%c", #n, dt / 1000, G->frame, 10); } else IMPB_##n(c);\
    gImp = sv; } static void IMPB_##n(CPU* c)

// ------------------------------------------------------------------ valores
IMPL(E__Z16FREE_RValue__PreP6RValue) { rfree(ARG(0)); ret32(c, 0); }
IMPL(E__Z11REAL_RValuePK6RValue) { retD(c, rreal(ARG(0))); }
IMPL(E__Z12INT32_RValuePK6RValue) {
    uint32_t p = ARG(0); uint32_t k = rkind(p);
    ret32(c, k == K_INT32 ? LD32(p) : k == K_INT64 ? (uint32_t)LD64(p) : cvtt_d(rreal(p)));
}
IMPL(E__ZN8YYRValueaSERKS_) { rcopy(ARG(0), ARG(1)); ret32(c, ARG(0)); }
IMPL(E__ZN8YYRValueaSEPKc) { rsetStr(ARG(0), gstr(ARG(1))); ret32(c, ARG(0)); }
IMPL(E__ZN8YYRValue11__localCopyERKS_) { uint32_t d = ARG(0), s = ARG(1); chk(d, 16); chk(s, 16); rretain(s); memcpy(gmem + d, gmem + s, 16); ret32(c, d); }
IMPL(E__Z11YYSetStringP6RValuePKc) { uint32_t p = ARG(0); rfresh(p); rsetStr(p, gstr(ARG(1))); ret32(c, 0); }   // el original no libera lo anterior
IMPL(E__Z6YYFreePKv) { gfree(ARG(0)); ret32(c, 0); }
IMPL(E_strcmp) { chk(ARG(0), 1); chk(ARG(1), 1); ret32(c, (uint32_t)strcmp((const char*)gmem + ARG(0), (const char*)gmem + ARG(1))); }
IMPL(E_fmod) { double a = QD(LD64(c->r[4] + 4)), b = QD(LD64(c->r[4] + 12)); retD(c, std::fmod(a, b)); }
IMPL(E___cxa_atexit) { ret32(c, 0); }
IMPL(E__Z17ARRAY_LVAL_RValueP8YYRValuei) { ret32(c, arrLval(ARG(0), (int)ARG(1))); }
IMPL(E__ZN8YYRValueixEi) { ret32(c, arrGet(ARG(0), (int)ARG(1))); }
IMPL(E__Z12YYCompareValRK6RValueS1_d) {
    uint32_t a = ARG(0), b = ARG(1); double eps = QD(LD64(c->r[4] + 12));
    int r;
    if (risStr(a) && risStr(b)) { int s = strcmp(rstr(a).c_str(), rstr(b).c_str()); r = s < 0 ? -1 : s > 0; }
    else if (risStr(a) || risStr(b)) r = 1;
    else { double d = rreal(a) - rreal(b); r = std::fabs(d) <= eps ? 0 : d < 0 ? -1 : 1; }
    ret32(c, (uint32_t)r);
}

// aritmetica: el resultado es real salvo cadena + cadena
static void opRV(CPU* c, char op, double a, double b, uint32_t ra, uint32_t rb) {
    uint32_t r = ARG(0); chk(r, 16);
    memset(gmem + r, 0, 16); ST32(r + 12, K_UNDEF);
    if (op == '+' && ra && rb && risStr(ra) && risStr(rb)) { rsetStr(r, rstr(ra) + rstr(rb)); retSret(c, r); return; }
    double v = op == '+' ? a + b : op == '-' ? a - b : op == '*' ? a * b : a / b;
    if (op == '/' && b == 0) warn1("division por cero");
    rsetReal(r, v); retSret(c, r);
}
#define D_AT(k) QD(LD64(c->r[4] + 4 + 4 * (k)))
IMPL(E__ZplRK8YYRValueS1_) { opRV(c, '+', rreal(ARG(1)), rreal(ARG(2)), ARG(1), ARG(2)); }
IMPL(E__ZmiRK8YYRValueS1_) { opRV(c, '-', rreal(ARG(1)), rreal(ARG(2)), 0, 0); }
IMPL(E__ZmlRK8YYRValueS1_) { opRV(c, '*', rreal(ARG(1)), rreal(ARG(2)), 0, 0); }
IMPL(E__ZdvRK8YYRValueS1_) { opRV(c, '/', rreal(ARG(1)), rreal(ARG(2)), 0, 0); }
IMPL(E__ZplRK8YYRValuei) { opRV(c, '+', rreal(ARG(1)), (int32_t)ARG(2), 0, 0); }
IMPL(E__ZmiRK8YYRValuei) { opRV(c, '-', rreal(ARG(1)), (int32_t)ARG(2), 0, 0); }
IMPL(E__ZmlRK8YYRValuei) { opRV(c, '*', rreal(ARG(1)), (int32_t)ARG(2), 0, 0); }
IMPL(E__ZplRK8YYRValued) { opRV(c, '+', rreal(ARG(1)), D_AT(2), 0, 0); }
IMPL(E__ZmiRK8YYRValued) { opRV(c, '-', rreal(ARG(1)), D_AT(2), 0, 0); }
IMPL(E__ZmlRK8YYRValued) { opRV(c, '*', rreal(ARG(1)), D_AT(2), 0, 0); }
IMPL(E__ZdvRK8YYRValued) { opRV(c, '/', rreal(ARG(1)), D_AT(2), 0, 0); }
IMPL(E__ZplRK8YYRValuef) { opRV(c, '+', rreal(ARG(1)), (double)BF(ARG(2)), 0, 0); }
IMPL(E__ZpliRK8YYRValue) { opRV(c, '+', (int32_t)ARG(1), rreal(ARG(2)), 0, 0); }
IMPL(E__ZmiiRK8YYRValue) { opRV(c, '-', (int32_t)ARG(1), rreal(ARG(2)), 0, 0); }
IMPL(E__ZmliRK8YYRValue) { opRV(c, '*', (int32_t)ARG(1), rreal(ARG(2)), 0, 0); }
IMPL(E__ZpldRK8YYRValue) { opRV(c, '+', D_AT(1), rreal(ARG(3)), 0, 0); }
IMPL(E__ZmidRK8YYRValue) { opRV(c, '-', D_AT(1), rreal(ARG(3)), 0, 0); }
IMPL(E__ZmldRK8YYRValue) { opRV(c, '*', D_AT(1), rreal(ARG(3)), 0, 0); }
IMPL(E__ZdvdRK8YYRValue) { opRV(c, '/', D_AT(1), rreal(ARG(3)), 0, 0); }
// compuestos (this, valor) -> this
static void selfOp(CPU* c, char op, double b, uint32_t rb) {
    uint32_t t = ARG(0);
    if (op == '+' && rb && risStr(t) && risStr(rb)) rsetStr(t, rstr(t) + rstr(rb));
    else { double a = rreal(t); rsetReal(t, op == '+' ? a + b : op == '-' ? a - b : op == '*' ? a * b : a / b); }
    ret32(c, t);
}
IMPL(E__ZN8YYRValuepLEi) { selfOp(c, '+', (int32_t)ARG(1), 0); }
IMPL(E__ZN8YYRValuepLEd) { selfOp(c, '+', D_AT(1), 0); }
IMPL(E__ZN8YYRValuepLERKS_) { selfOp(c, '+', rreal(ARG(1)), ARG(1)); }
IMPL(E__ZN8YYRValuemIERKS_) { selfOp(c, '-', rreal(ARG(1)), 0); }
IMPL(E__ZN8YYRValuemLERKS_) { selfOp(c, '*', rreal(ARG(1)), 0); }
IMPL(E__ZN8YYRValuedVERKS_) { selfOp(c, '/', rreal(ARG(1)), 0); }
// posfijos: (resultado oculto, this, int) -> devuelve el valor anterior
static void postOp(CPU* c, double d) {
    uint32_t r = ARG(0), t = ARG(1);
    memset(gmem + r, 0, 16); ST32(r + 12, K_UNDEF); rcopy(r, t);
    rsetReal(t, rreal(t) + d);
    retSret(c, r);
}
IMPL(E__ZN8YYRValueppEi) { postOp(c, 1); }
IMPL(E__ZN8YYRValuemmEi) { postOp(c, -1); }

// ------------------------------------------------------------------ variables
int momoSurfNew(int w, int h);   // fn_momo.cpp
static int gYYAppSurf = -1;   // indice de la integrada application_surface
static bool getVar(Instance* i, uint32_t gi, int id, int idx, uint32_t out) {
    if (id <= 9999) {
        if (id == gYYAppSurf) { if (G->appSurface < 0) G->appSurface = momoSurfNew(G->appW, G->appH); rfresh(out); rsetReal(out, G->appSurface); return true; }
        int bv = id >= 0 && id < (int)gBvOfYY.size() ? gBvOfYY[id] : 0;
        if (!bv && i && id >= 0 && id < (int)gBvOfYY.size()) {   // integradas que el runner no tiene
            std::string nm = kYYBuiltins[id]; const RSprite* sp = i->sprite >= 0 && i->sprite < (int)G->sprites.size() ? &G->sprites[i->sprite] : nullptr;
            if (nm == "sprite_xoffset") { rfresh(out); rsetReal(out, sp ? sp->ox : 0); return true; }
            if (nm == "sprite_yoffset") { rfresh(out); rsetReal(out, sp ? sp->oy : 0); return true; }
        }
        if (!bv) { warn1(std::string("variable integrada no soportada: ") + (id >= 0 && id < (int)gBvOfYY.size() ? kYYBuiltins[id] : "?")); rsetReal(out, 0); return true; }
        Value v;
        if (!G->getBuiltin(bv, i, idx == (int)0x80000000 ? -1 : idx, v)) v = Value();
        outValue(out, v); return true;
    }
    uint32_t s = varRef(gi, (uint32_t)(id - 100000));
    if (idx != (int)0x80000000) s = arrGet(s, idx);
    rfresh(out); rcopy(out, s); return true;
}
static bool setVar(Instance* i, uint32_t gi, int id, int idx, uint32_t in) {
    if (id <= 9999) {
        int bv = id >= 0 && id < (int)gBvOfYY.size() ? gBvOfYY[id] : 0;
        if (!bv) { warn1(std::string("variable integrada no soportada (escritura): ") + (id >= 0 && id < (int)gBvOfYY.size() ? kYYBuiltins[id] : "?")); return true; }
        G->setBuiltin(bv, i, idx == (int)0x80000000 ? -1 : idx, toValue(in)); return true;
    }
    uint32_t s = varRef(gi, (uint32_t)(id - 100000));
    if (idx != (int)0x80000000) s = arrLval(s, idx);
    rcopy(s, in); return true;
}
IMPL(E__Z24Variable_GetValue_DirectP12YYObjectBaseiiP6RValue) { uint32_t gi = ARG(0); ret32(c, getVar(hostOf(gi), gi, (int)ARG(1), (int)ARG(2), ARG(3))); }
IMPL(E__Z24Variable_SetValue_DirectP12YYObjectBaseiiP6RValue) { uint32_t gi = ARG(0); ret32(c, setVar(hostOf(gi), gi, (int)ARG(1), (int)ARG(2), ARG(3))); }
// por destino (instancia, objeto, -1 self, -2 other, -3 all, -5 global)
static void targets(int t, std::vector<Instance*>& out) {
    out.clear();
    if (t == -1) { if (curSelf()) out.push_back(curSelf()); return; }
    if (t == -2) { if (curOther()) out.push_back(curOther()); return; }
    if (t == -3) { for (auto& p : G->insts) if (p->alive) out.push_back(p.get()); return; }
    if (t >= 100000) { Instance* i = G->findInstance(t); if (i) out.push_back(i); return; }
    if (t >= 0 && t < (int)G->d.objects.size()) for (Instance* p : G->instancesOf(t)) if (p->alive) out.push_back(p);
}
static void getByTarget(CPU* c, bool slot = false) {
    int t = (int)ARG(0), id = (int)ARG(1) + (slot ? 100000 : 0), idx = (int)ARG(2); uint32_t out = ARG(3);
    if (t == -5) { getVar(nullptr, gGlobalBlk, id, idx, out); ret32(c, 1); return; }
    std::vector<Instance*> v; targets(t, v);
    if (v.empty()) { warn1("lectura de variable sin instancia (destino " + std::to_string(t) + ")"); rsetReal(out, 0); ret32(c, 0); return; }
    getVar(v[0], guestOf(v[0]), id, idx, out); ret32(c, 1);
}
static void setByTarget(CPU* c, bool slot = false) {
    int t = (int)ARG(0), id = (int)ARG(1) + (slot ? 100000 : 0), idx = (int)ARG(2); uint32_t in = ARG(3);
    if (t == -5) { setVar(nullptr, gGlobalBlk, id, idx, in); ret32(c, 1); return; }
    std::vector<Instance*> v; targets(t, v);
    for (Instance* i : v) setVar(i, guestOf(i), id, idx, in);
    ret32(c, 1);
}
IMPL(E__Z17Variable_GetValueiiiP6RValue) { getByTarget(c); }
IMPL(E__Z17Variable_SetValueiiiP6RValue) { setByTarget(c); }
IMPL(E__Z23YYGML_Variable_GetValueiiiP6RValue) { getByTarget(c, true); }   // YYGML_*: casilla de variable propia sin desplazar
IMPL(E__Z23YYGML_Variable_SetValueiiiP6RValue) { setByTarget(c, true); }

// ------------------------------------------------------------------ with
static bool (*gWithHook)(Instance* self, int t) = nullptr;   // un atajo hace el with entero: el iterador vuelve vacio
IMPL(E__Z21YYGML_NewWithIteratorP13SWithIteratorPP12YYObjectBaseS3_i) {
    uint32_t it = ARG(0), pSelf = ARG(1), pOther = ARG(2); int t = (int)ARG(3);
    uint32_t oldSelf = LD32(pSelf), oldOther = LD32(pOther);
    ST32(it, oldSelf); ST32(it + 4, oldOther); ST32(it + 8, 0); ST32(it + 12, 0);
    if (gWithHook && gWithHook(hostOf(oldSelf), t)) { ret32(c, 0); return; }
    std::vector<Instance*> v;
    if (t == -1) { Instance* s = hostOf(oldSelf); if (s && s->alive) v.push_back(s); }
    else if (t == -2) { Instance* o = hostOf(oldOther); if (o && o->alive) v.push_back(o); }
    else targets(t, v);
    if (v.empty()) { ret32(c, 0); return; }
    uint32_t n = (uint32_t)v.size(), list = galloc(4 * (n + 1));
    ST32(list, 0);
    for (uint32_t k = 0; k < n; k++) ST32(list + 4 * (n - k), guestOf(v[k]));   // el primero al final: se recorre hacia atras
    ST32(it + 8, list); ST32(it + 12, list + 4 * n);
    ST32(pSelf, LD32(list + 4 * n)); ST32(pOther, oldSelf);
    ret32(c, n);
}
IMPL(E__Z22YYGML_WithIteratorNextP13SWithIteratorPP12YYObjectBaseS3_) {
    uint32_t it = ARG(0), pSelf = ARG(1);
    if (!LD32(it + 8)) { ret32(c, 0); return; }
    for (;;) {
        uint32_t cur = LD32(it + 12) - 4; ST32(it + 12, cur);
        uint32_t g = LD32(cur);
        if (!g) { ret32(c, 0); return; }
        Instance* h = hostOf(g);
        if (h && h->alive) { ST32(pSelf, g); ret32(c, 1); return; }
    }
}
IMPL(E__Z24YYGML_DeleteWithIteratorP13SWithIteratorPP12YYObjectBaseS3_) {
    uint32_t it = ARG(0);
    if (LD32(it + 8)) { gfree(LD32(it + 8)); ST32(it + 8, 0); }
    ST32(ARG(1), LD32(it)); ST32(ARG(2), LD32(it + 4));
    ret32(c, 0);
}

// ------------------------------------------------------------------ llamadas a integradas por indice y a scripts
static Value runScriptFn(int fn, Instance* self, Instance* other, const Value* args, int argc);
// depuracion: YYC_LOGTODO=texto -> registra TODAS las integradas llamadas mientras haya en la pila una funcion traducida cuyo nombre
// contenga ese texto (YYC_LOGN limita cuantas). Para reconstruir que hace una funcion caliente en su caso normal.
static void logTodo(const char* name, const std::vector<Value>& av, const Value& r) {
    static const char* q = getenv("YYC_LOGTODO"); if (!q) return;
    static long n = 0, lim = getenv("YYC_LOGN") ? atol(getenv("YYC_LOGN")) : 2000; if (n >= lim) return;
    bool in = false; for (int f : gFnStack) if (gFnPlain[f].find(q) != std::string::npos) { in = true; break; }
    if (!in) return;
    n++; std::string o; for (auto& v : av) o += "[" + v.toString() + "] ";
    logf("[todo] %s(%s) -> [%s]%c", name, o.c_str(), r.toString().c_str(), 10);
}
// ---- Ruta rapida de integradas puras muy llamadas (pal_swap_set las llama ~200 veces por personaje y frame). Solo cuando los
// argumentos numericos son reales (tipo 0): entonces toValue() da Value(r) y num() devuelve r, asi que estas expresiones son las mismas
// que las de las integradas del runner (fn_momo.cpp / fn_core.cpp). Cualquier otro caso va por el camino normal. VS_SINRAPIDAS la apaga.
double momoShaderGetUniform(Game& g, const Value& sh, const std::string& name);   // fn_momo.cpp
typedef bool (*FastLegacy)(uint32_t args, int argc, uint32_t res);
static std::vector<FastLegacy> gFastLegacy;
static inline bool argReal(uint32_t args, int k, double& d) { uint32_t p = LD32(args + 4 * k); if (rkind(p) != K_REAL) return false; d = QD(LD64(p)); return true; }
static bool fastColorRed(uint32_t a, int n, uint32_t res) { double x; if (n != 1 || !argReal(a, 0, x)) return false; outValue(res, Value((double)((uint32_t)x & 255))); return true; }
static bool fastColorGreen(uint32_t a, int n, uint32_t res) { double x; if (n != 1 || !argReal(a, 0, x)) return false; outValue(res, Value((double)(((uint32_t)x >> 8) & 255))); return true; }
static bool fastColorBlue(uint32_t a, int n, uint32_t res) { double x; if (n != 1 || !argReal(a, 0, x)) return false; outValue(res, Value((double)(((uint32_t)x >> 16) & 255))); return true; }
static bool fastListSize(uint32_t a, int n, uint32_t res) {
    double x; if (n != 1 || !argReal(a, 0, x)) return false; int i = (int)x;
    outValue(res, Value(i >= 0 && i < (int)G->dsLists.size() && G->dsLists[i] ? (double)G->dsLists[i]->size() : 0.0)); return true;
}
static bool fastListFind(uint32_t a, int n, uint32_t res) {
    double x, y; if (n != 2 || !argReal(a, 0, x) || !argReal(a, 1, y)) return false; int i = (int)x, k = (int)y;
    if (i < 0 || i >= (int)G->dsLists.size() || !G->dsLists[i] || k < 0 || k >= (int)G->dsLists[i]->size()) outValue(res, Value::undef());
    else outValue(res, (*G->dsLists[i])[k]);
    return true;
}
static bool fastString(uint32_t a, int n, uint32_t res) { double x; if (n != 1 || !argReal(a, 0, x)) return false; outValue(res, Value::str(fmtReal(x))); return true; }
static bool fastSetUniformF(uint32_t a, int n, uint32_t res) {
    double d[5]; if (n < 1 || n > 5) return false;
    for (int k = 0; k < n; k++) if (!argReal(a, k, d[k])) return false;
    float v[4] = {0, 0, 0, 0}; int k = std::min(4, n - 1); for (int i = 0; i < k; i++) v[i] = (float)d[1 + i];
    gfx::shaderUniformF((int)d[0], v, k); outValue(res, Value()); return true;
}
static bool fastGetUniform(uint32_t a, int n, uint32_t res) {
    double sh; if (n != 2 || !argReal(a, 0, sh)) return false;
    uint32_t p = LD32(a + 4); if (rkind(p) != K_STRING) return false;
    outValue(res, Value(momoShaderGetUniform(*G, Value(sh), rstr(p)))); return true;
}
// ---- Integradas enganchadas por los atajos del juego (atajos_juego.inc) segun quien las llama: el enganche decide si atiende la
// llamada (true, resultado en res) o la deja seguir por el camino normal (false). Solo se registran con los atajos activos.
typedef bool (*LegacyHook)(Instance* self, Instance* other, uint32_t args, int argc, uint32_t res);
static std::vector<LegacyHook> gLegacyHook;
static int hookLegacy(const char* name, LegacyHook h) {
    if (gLegacyHook.size() != gLegacyName.size()) gLegacyHook.assign(gLegacyName.size(), nullptr);
    int m = 0;
    for (size_t id = 0; id < gLegacyName.size(); id++) if (gLegacyName[id] == name && gLegacyScript[id] < 0) { gLegacyHook[id] = h; m++; }
    return m;
}
static void initFastLegacy() {
    gFastLegacy.assign(gLegacyName.size(), nullptr);
    if (getenv("VS_SINRAPIDAS")) { logf("[yyc] ruta rapida de integradas desactivada\n"); return; }
    struct { const char* n; FastLegacy f; } t[] = {{"color_get_red", fastColorRed}, {"color_get_green", fastColorGreen}, {"color_get_blue", fastColorBlue},
        {"ds_list_size", fastListSize}, {"ds_list_find_value", fastListFind}, {"string", fastString},
        {"shader_set_uniform_f", fastSetUniformF}, {"shader_get_uniform", fastGetUniform}};
    int m = 0;
    for (size_t id = 0; id < gLegacyName.size(); id++) for (auto& e : t)
        if (gLegacyName[id] == e.n && gLegacyScript[id] < 0) { gFastLegacy[id] = e.f; m++; }
    logf("[yyc] ruta rapida de integradas: %d\n", m);
}
static void legacy(CPU* c, bool script) {
    uint32_t gs = ARG(0), go = ARG(1), res = ARG(2); int argc = (int)ARG(3), id = (int)ARG(4); uint32_t args = ARG(5);
    Instance* self = hostOf(gs); Instance* other = hostOf(go);
    // funciones que leen arrays del invitado directamente
    static std::vector<char> arrFn;   // 1 si la integrada es array_length_*/array_height_* (precalculado: antes se comparaba el nombre en cada llamada)
    if (arrFn.size() != gLegacyName.size()) { arrFn.assign(gLegacyName.size(), 0); for (size_t k = 0; k < gLegacyName.size(); k++) arrFn[k] = gLegacyName[k].rfind("array_length_", 0) == 0 || gLegacyName[k] == "array_height_2d"; }
    if (!script && id >= 0 && id < (int)gLegacyName.size() && argc >= 1 && arrFn[id]) {
        uint32_t v = LD32(args); double n = 0;
        if (rkind(v) == K_ARRAY && LD32(v)) {
            uint32_t a = LD32(v), nr = LD32(a + 4);
            if (gLegacyName[id] == "array_length_1d") n = nr ? LD32(LD32(a + 8)) : 0;
            else if (gLegacyName[id] == "array_height_2d") n = nr;
            else if (gLegacyName[id] == "array_length_2d") { int r = argc > 1 ? (int)rreal(LD32(args + 4)) : 0; n = r >= 0 && (uint32_t)r < nr ? LD32(LD32(a + 8) + 12 * r) : 0; }
        }
        rfresh(res); rsetReal(res, n); ret32(c, res); return;
    }
    if (!script && id >= 0 && id < (int)gLegacyHook.size() && gLegacyHook[id] && gLegacyHook[id](self, other, args, argc, res)) { ret32(c, res); return; }
    if (!script && id >= 0 && id < (int)gFastLegacy.size() && gFastLegacy[id] && gFastLegacy[id](args, argc, res)) { ret32(c, res); return; }
    static std::vector<Value> pool[64]; static int lvl = 0; struct L { int& l; L(int& x) : l(x) { l++; } ~L() { l--; } } lg(lvl);
    std::vector<Value>& av = pool[lvl & 63]; av.clear(); for (int k = 0; k < argc; k++) av.push_back(toValue(LD32(args + 4 * k)));
    Value r;
    if (script) {
        if (id >= 0 && id < (int)G->d.scripts.size() && G->d.scripts[id].code >= YYC_CODE_BASE)
            r = runScriptFn(G->d.scripts[id].code - YYC_CODE_BASE, self, other, av.data(), argc);
        else warn1("script por indice no traducido: " + std::to_string(id));
    } else if (id >= 0 && id < (int)gLegacyName.size()) {
        if (gLegacyScript[id] >= 0) r = runScriptFn(gLegacyScript[id], self, other, av.data(), argc);
        else { noteCall(gLegacyName[id].c_str()); gCtx.push_back({self, other}); r = callBuiltin(gLegacyName[id].c_str(), gLegacyFn[id], self, other, av); gCtx.pop_back(); logTodo(gLegacyName[id].c_str(), av, r);
            static const char* lf = getenv("YYC_LOGFN"); static int nl = 0;
            static const char* lu = getenv("YYC_LOGUNDEF");
            if (lf && (gLegacyName[id] == lf || (strchr(lf, ',') && strstr((std::string(",") + lf + ",").c_str(), ("," + gLegacyName[id] + ",").c_str()))) && (!lu || r.isUndef()) && nl++ < (getenv("YYC_LOGN") ? atoi(getenv("YYC_LOGN")) : 40)) { std::string o; for (auto& v : av) o += "[" + v.toString() + "] "; std::string ch; for (int f : gFnStack) ch += " > " + gFnPlain[f]; logf("[logfn] %s(%s) -> [%s] en%s", gLegacyName[id].c_str(), o.c_str(), r.toString().c_str(), ch.c_str()); logf("%c", 10); } }
    } else warn1("funcion integrada con indice desconocido " + std::to_string(id));
    outValue(res, r);
    ret32(c, res);
}
IMPL(E__Z24YYGML_CallLegacyFunctionP9CInstanceS0_R8YYRValueiiPPS1_) { legacy(c, false); }
IMPL(E__Z24YYGML_CallScriptFunctionP9CInstanceS0_R8YYRValueiiPPS1_) { legacy(c, true); }

// ------------------------------------------------------------------ adaptadores genericos YYGML_* -> integradas del runner
static void yyg(CPU* c, const char* gname, const char* sig, char ret, BuiltinFn& fn, int& tried) {
    if (!tried) { fn = findBuiltin(gname); tried = 1; if (!fn) warn1(std::string("falta la funcion integrada ") + gname); }
    uint32_t off = c->r[4] + 4, sret = 0, res = 0;
    if (ret == 't') { sret = LD32(off); off += 4; }
    Instance* self = curSelf(); Instance* other = curOther();
    static std::vector<Value> pool[64]; static int lvl = 0; struct L { int& l; L(int& x) : l(x) { l++; } ~L() { l--; } } lg(lvl);
    std::vector<Value>& av = pool[lvl & 63]; av.clear(); int argc = 0;
    for (const char* p = sig; *p; p++) {
        switch (*p) {
        case 'S': self = hostOf(LD32(off)); off += 4; break;
        case 'O': other = hostOf(LD32(off)); off += 4; break;
        case 'i': av.push_back(Value((double)(int32_t)LD32(off))); off += 4; break;
        case 'u': av.push_back(Value((double)LD32(off))); off += 4; break;
        case 'b': av.push_back(Value((LD32(off) & 0xff) ? 1.0 : 0.0)); off += 4; break;
        case 'f': av.push_back(Value((double)BF(LD32(off)))); off += 4; break;
        case 'd': av.push_back(Value(QD(LD64(off)))); off += 8; break;
        case 'r': av.push_back(toValue(LD32(off))); off += 4; break;
        case 's': av.push_back(Value::str(gstr(LD32(off)))); off += 4; break;
        case 'R': res = LD32(off); off += 4; break;
        case 'n': argc = (int)LD32(off); off += 4; break;
        case 'a': { uint32_t a = LD32(off); off += 4; for (int k = 0; k < argc; k++) av.push_back(toValue(LD32(a + 4 * k))); break; }
        default: break;
        }
    }
    noteCall(gname);
    { static const char* lf = getenv("YYC_LOGFN"); static int nl = 0;
      static const char* lo = getenv("YYC_LOGOBJ");
      bool objOk = !lo || (self && self->obj >= 0 && G->d.objects[self->obj].name == lo);
      static int lmax = getenv("YYC_LOGN") ? atoi(getenv("YYC_LOGN")) : 30; static int lskip = getenv("YYC_LOGSKIP") ? atoi(getenv("YYC_LOGSKIP")) : 0;
      if (lf && (!strcmp(lf, gname) || (strchr(lf, ',') && strstr((std::string(",") + lf + ",").c_str(), (std::string(",") + gname + ",").c_str()))) && objOk && lskip-- <= 0 && nl++ < lmax) { std::string o; for (auto& v : av) o += v.toString() + " "; logf("[logfn] %s(%s) self=%d obj=%s", gname, o.c_str(), self ? self->id : -1, self && self->obj >= 0 ? G->d.objects[self->obj].name.c_str() : "-"); logf("%c", 10); } }
    gCtx.push_back({self, other});
    Value r = callBuiltin(gname, fn, self, other, av);
    logTodo(gname, av, r);
    gCtx.pop_back();
    switch (ret) {
    case 'x': retD(c, r.num()); break;
    case 'q': outValue(res, r); ret32(c, res); break;
    case 't': chk(sret, 16); memset(gmem + sret, 0, 16); ST32(sret + 12, K_UNDEF); fromValue(sret, r); retSret(c, sret); break;
    case 'i': ret32(c, (uint32_t)(int32_t)r.num()); break;
    case 'p': { static uint32_t ring[64]; static int k = 0; uint32_t& t = ring[k++ & 63]; if (!t) { t = galloc(16); ST32(t + 12, K_UNDEF); } fromValue(t, r); ret32(c, t); break; }
    default: ret32(c, 0); break;
    }
}
#define YYG(sym, gname, sig, ret) IMPL(sym) { static BuiltinFn f; static int t; yyg(c, gname, sig, ret, f, t); }
// Ruta rapida de YYGML_ds_grid_get(int, int, int) -> RValue*: lo mismo que el adaptador generico ('p': anillo de 64 RValue del
// invitado) sin vector de argumentos ni llamada por nombre. Al entrar en cada sala el juego recorre el mapa con ~10 700 llamadas
// (75 ms en la Vita con el adaptador).
const Value* momoGridCell(int id, int x, int y);   // fn_momo.cpp
IMPL(E__Z17YYGML_ds_grid_getiii) {
    static uint32_t ring[64]; static int k = 0; uint32_t& t = ring[k++ & 63]; if (!t) { t = galloc(16); ST32(t + 12, K_UNDEF); }
    const Value* v = momoGridCell((int32_t)ARG(0), (int32_t)ARG(1), (int32_t)ARG(2));
    if (v) fromValue(t, *v); else fromValue(t, Value::undef());
    ret32(c, t);
}
#include "yyc_gml.inc"
#undef YYG
// al arrancar: integradas de llamada directa (YYGML_*) que el runner no tiene (si no, solo se avisaba la primera vez que se usaban)
static void checkYYG() {
    static const char* nm[] = {
#define YYG(sym, name, sig, ret) name,
#include "yyc_gml.inc"
#undef YYG
    };
    for (const char* n : nm) if (!findBuiltin(n)) logf("[yyc] falta la funcion integrada (directa) %s%c", n, 10);
}

// funciones del motor que no estan en la tabla generada
// YYStrBuilder {char* datos, capacidad, longitud}: datos de YYAlloc, los libera el codigo con YYFree
IMPL(E__ZN12YYStrBuilderlsEPKc) {
    uint32_t sb = ARG(0), s = ARG(1);
    if (s) {
        uint32_t n = (uint32_t)strlen((const char*)gmem + s), cap = LD32(sb + 4), len = LD32(sb + 8);
        if ((int)cap - 1 - (int)len < (int)n + 1) {
            uint32_t nc = cap ? cap * 3 / 2 : (n + 1) * 3 / 2;
            if (nc < (len + n + 1) * 3 / 2) nc = (len + n + 1) * 3 / 2;
            uint32_t nb = galloc(nc), ob = LD32(sb);
            if (ob && cap) { memcpy(gmem + nb, gmem + ob, cap); gfree(ob); }
            ST32(sb, nb); ST32(sb + 4, nc);
        }
        memcpy(gmem + LD32(sb) + len, gmem + s, n + 1);
        ST32(sb + 8, len + n);
    }
    ret32(c, sb);
}

// ------------------------------------------------------------------ ejecutar eventos y scripts
static Value runScriptFn(int fn, Instance* self, Instance* other, const Value* args, int argc) {
    uint32_t res = galloc(16); ST32(res + 12, K_UNDEF);
    uint32_t arr = galloc(4 * (argc + 1));
    for (int k = 0; k < argc; k++) { uint32_t a = galloc(16); ST32(a + 12, K_UNDEF); fromValue(a, args[k]); ST32(arr + 4 * k, a); }
    gCtx.push_back({self, other});
    uint32_t a[5] = {guestOf(self), guestOf(other ? other : self), res, (uint32_t)argc, arr};
    runFn(fn, a, 5);
    gCtx.pop_back();
    Value r = toValue(res);
    for (int k = 0; k < argc; k++) { uint32_t p = LD32(arr + 4 * k); rfree(p); gfree(p); }
    gfree(arr); rfree(res); gfree(res);
    return r;
}
static void dumpSlots(Instance* i, int fn) {   // diagnostico: YYC_SLOTS=objeto:casilla,casilla,... (en su Step)
    static const char* e = getenv("YYC_SLOTS"); if (!e || !i || i->obj < 0) return;
    std::string sp = e, on = sp.substr(0, sp.find(':')); if (G->d.objects[i->obj].name != on || gFnPlain[fn].find("_Step_") == std::string::npos) return;
    std::string o; size_t p = sp.find(':') + 1;
    while (p < sp.size()) { size_t q = sp.find(',', p); if (q == std::string::npos) q = sp.size(); int k = atoi(sp.c_str() + p);
        uint32_t a = varRef(guestOf(i), k); o += std::to_string(k) + "=" + toValue(a).toString() + " "; p = q + 1; }
    logf("[casillas] f%d x=%.2f y=%.2f %s", G->frame, i->x, i->y, o.c_str()); logf("%c", 10);
}
// ---- Atajos nativos (docs/RUTA_MIXTA.md): funciones traducidas muy calientes reescritas en C con las MISMAS operaciones y llamadas
// a las mismas integradas del runner, sin la emulacion x86. Si algo no es como se espera (tipos), devuelven false y corre la traducida.
// Se desactivan con VS_SINATAJOS (PC) o save/sinatajos (Vita) para comparar.
bool gYycSinAtajos = false;
// Modo de pruebas sin golpes (el modo dios del menu de trucos lo activa): gml_Script_playerHit (F_beb00) y gml_Script_playerHurt
// (F_bc6e3) se envuelven en el enlazado (-Wl,--wrap) y, activado, vuelven sin hacer nada (ni dano ni empujon). Asi Kaho no sale
// despedida a otra sala ni muere mientras se mide. Desactivado, se llama a la funcion traducida sin ningun cambio.
bool gYycSinGolpes = false;
extern "C" void __real_F_beb00(CPU* c); extern "C" void __real_F_bc6e3(CPU* c);
static void scriptVacio(CPU* c) { uint32_t res = LD32(c->r[4] + 4 + 4 * 2); c->r[0] = res; c->r[4] += 4; }   // return sin valor
extern "C" void __wrap_F_beb00(CPU* c) { if (gYycSinGolpes) scriptVacio(c); else __real_F_beb00(c); }
extern "C" void __wrap_F_bc6e3(CPU* c) { if (gYycSinGolpes) scriptVacio(c); else __real_F_bc6e3(c); }
// Scripts traducidos que se llaman directamente (sin pasar por el puente) y que un atajo del juego puede sustituir: se envuelven en el
// enlazado igual que los de arriba y, si el atajo atiende la llamada (true), se vuelve sin llamar a la traducida. Sin atajo, la traducida.
// F_ca757: el script de cambio de paleta de los personajes (~40 uniformes por instancia y frame).
// F_1ea98f: el script de las luces sobre la superficie de oscuridad (tres circulos por luz y frame).
// Cada uno necesita su -Wl,--wrap=F_xxx en CMakeLists.txt.
typedef bool (*ScriptHook)(Instance* self, Instance* other, uint32_t res, int argc, uint32_t args);
#define SCRIPT_WRAP(a) static ScriptHook gHook_##a = nullptr; extern "C" void __real_F_##a(CPU* c); \
    extern "C" void __wrap_F_##a(CPU* c) { \
        if (gHook_##a) { uint32_t sp = c->r[4], res = LD32(sp + 12), args = LD32(sp + 20); int argc = (int)LD32(sp + 16); \
            if (gHook_##a(hostOf(LD32(sp + 4)), hostOf(LD32(sp + 8)), res, argc, args)) { c->r[0] = res; c->r[4] += 4; return; } } \
        __real_F_##a(c); }
SCRIPT_WRAP(ca757)
SCRIPT_WRAP(1ea98f)
SCRIPT_WRAP(85928)
SCRIPT_WRAP(11259)
SCRIPT_WRAP(15014)
// F_bd409: el efecto de hojas al acertar un golpe. TRUCOS "Hojas al golpear": mientras dura la llamada, su numero de hojas (constante
// en gHojasCte, que comprueba el atajo del juego; 0 = sin atajo) vale menos; al volver se deja como estaba.
static uint32_t gHojasCte = 0;
static int gHojasObj = -1;   // objeto de las hojas: con muchas vivas (una rafaga de bombas) se crean menos o ninguna
// Los tres scripts que dibujan la ficha de controles del juego (teclado, mando y mando alternativo): en su lugar, la de la Vita
#define FICHA_WRAP(a, tipo) extern "C" void __real_F_##a(CPU* c); extern "C" void __wrap_F_##a(CPU* c) { if (fichaControles(tipo)) scriptVacio(c); else { fichaIconos(tipo); __real_F_##a(c); fichaIconos(0); } }
FICHA_WRAP(39ccd, 0) FICHA_WRAP(3cd83, 1) FICHA_WRAP(3dc09, 2)
// Los selectores de tipo de control usan una variable propia de su instancia: F_6aa7ad (dibujo de partida nueva), casilla 1060;
// F_21a629 (dibujo de Ajustes), casilla 504. Se corrige antes de dibujar, asi el teclado no llega a verse.
static void selectorMando(uint32_t self, uint32_t casilla) {
    static int ultimo = 0; static uint32_t de = 0;
    if (de != self) { de = self; ultimo = 0; }
    const uint32_t a = varRef(self, casilla); if (rkind(a) != K_REAL) return;
    const double v = rreal(a); const int t = momoTipoDe(v, ultimo); if (t && t != v) rsetReal(a, t);
}
#define SELECTOR_WRAP(a, casilla) extern "C" void __real_F_##a(CPU* c); extern "C" void __wrap_F_##a(CPU* c) { selectorMando(LD32(c->r[4] + 4), casilla); __real_F_##a(c); }
SELECTOR_WRAP(6aa7ad, 1060) SELECTOR_WRAP(21a629, 504)
// F_6a86c6 (paso de partida nueva): el juego no deja volver desde su primera pantalla ("PLAYER INPUT", casilla 507), la del mando.
// Cancelar ahi (F_2b150, checkCancelPressed) vuelve al titulo con el mismo script que la pausa (F_5045f, gameStop).
extern "C" void F_2b150(CPU* c); extern "C" void F_5045f(CPU* c);
static double llamarScript(CPU* c, void (*f)(CPU*), uint32_t self, uint32_t other) {   // script(self, other) sin argumentos
    const CPU antes = *c; const uint32_t sp = c->r[4] - 64, res = sp + 32;
    ST64(res, 0); ST32(res + 8, 0); ST32(res + 12, 5);   // 5: sin valor
    ST32(sp, 0); ST32(sp + 4, self); ST32(sp + 8, other); ST32(sp + 12, res); ST32(sp + 16, 0); ST32(sp + 20, 0);
    c->r[4] = sp; f(c);
    const double v = rkind(res) == 5 ? 0.0 : toValue(res).num();
    rfree(res); *c = antes;
    return v;
}
extern "C" void __real_F_6a86c6(CPU* c);
extern "C" void __wrap_F_6a86c6(CPU* c) {
    const uint32_t self = LD32(c->r[4] + 4), other = LD32(c->r[4] + 8);
    if (momoTipo() && toValue(varRef(self, 507)).toString() == "PLAYER INPUT" && llamarScript(c, F_2b150, self, other) > 0.5) {
        logf("[mandos] volver al titulo desde partida nueva%c", 10);
        llamarScript(c, F_5045f, self, other); c->r[4] += 4; return;
    }
    __real_F_6a86c6(c);
}
// F_2139c2 (paso de Ajustes, en la pausa y en el titulo): "CUSTOMIZE KEYS" es para teclado y con el mando no se puede salir de el (espera
// una tecla). Al confirmar esa fila (cursor, casilla 496) se abre la pantalla de botones de la Vita (F_2af29: checkConfirmPressed).
// Una sola vez por frame: estos menus se procesan al dibujar, y con el juego parado (menu del runner abierto) el boton sigue contando como
// recien pulsado; sin esto la pantalla se volvia a abrir en cada imagen y no se podia salir.
extern "C" void F_2af29(CPU* c); extern "C" void __real_F_2139c2(CPU* c);
static bool unaVezPorFrame() { static int visto = -1; if (G->frame == visto) return false; visto = G->frame; return true; }
extern "C" void __wrap_F_2139c2(CPU* c) {
    const uint32_t self = LD32(c->r[4] + 4), other = LD32(c->r[4] + 8);
    if (momoTipo() && toValue(varRef(self, 496)).num() == 6 && llamarScript(c, F_2af29, self, other) > 0.5) { if (unaVezPorFrame()) mandoAbrir(); c->r[4] += 4; return; }
    __real_F_2139c2(c);
}
// F_23ecd1 (mainDrawMenus): una pestana mas en la barra de pausa, la de logros, entre Ajustes y Salir. El juego tiene cinco (casilla 180:
// 0 a 4, en circulo); la 5 es la nueva: no la conoce, asi que ni la dibuja ni hace nada al confirmar. Al moverse se corrige aqui, antes de
// dibujar. Casilla 508 = 0: barra sin nada abierto. Los cinco iconos se juntan un poco (gBarraSpr, fn_draw.cpp).
extern int gBarraSpr; extern bool gBarraLogros;
extern "C" void F_26a7da(CPU* c); extern "C" void F_2be94(CPU* c); extern "C" void F_2c852(CPU* c); extern "C" void __real_F_23ecd1(CPU* c);
extern "C" void __wrap_F_23ecd1(CPU* c) {
    static int antes = 0, sprIconos = -2;
    const uint32_t self = LD32(c->r[4] + 4), other = LD32(c->r[4] + 8);
    Game& g = *G;
    if (sprIconos == -2) { auto it = g.d.spriteByName.find("sMenuIcons"); sprIconos = it == g.d.spriteByName.end() ? -1 : it->second; }
    if (static const char* fin = std::getenv("VS_LOGROFIN"); fin && g.frame == std::atoi(fin)) llamarScript(c, F_26a7da, self, other);   // pruebas: logros del final (scrEndingAchievements)
    if (sprIconos < 0) { __real_F_23ecd1(c); return; }
    const uint32_t ref = varRef(self, 180); int t = (int)toValue(ref).num(); const int era = t;
    const bool barra = toValue(varRef(self, 508)).num() == 0 && toValue(varRef(self, 468)).num() > 0;
    if (t != antes && barra) {
        if (llamarScript(c, F_2be94, self, other) > 0.5) t = antes == 3 ? 5 : antes == 5 ? 4 : t;
        else if (llamarScript(c, F_2c852, self, other) > 0.5) t = antes == 4 ? 5 : antes == 5 ? 3 : t;
        if (t != era) rsetReal(ref, t);
    }
    antes = t;
    gBarraSpr = sprIconos; gBarraLogros = t == 5; __real_F_23ecd1(c); gBarraSpr = -1;
    if (t == 5 && barra && llamarScript(c, F_2af29, self, other) > 0.5 && unaVezPorFrame()) momoLogrosAbrir();
}
// F_39894 (elige los iconos segun el tipo de control) y F_3ea8f (setInputMode: lo aplica): sin teclado (momoTipo)
extern "C" void __real_F_39894(CPU* c); extern "C" void __wrap_F_39894(CPU* c) { momoTipo(); __real_F_39894(c); }
extern "C" void __real_F_3ea8f(CPU* c);
extern "C" void __wrap_F_3ea8f(CPU* c) {
    const int t = momoTipo(); const uint32_t sp = c->r[4];
    if (t && (int)LD32(sp + 16) > 0) { const uint32_t a = LD32(LD32(sp + 20)); const double v = toValue(a).num(); if (v != 2 && v != 3) rsetReal(a, 2); }
    __real_F_3ea8f(c);
}
extern "C" void __real_F_bd409(CPU* c);
extern "C" void __wrap_F_bd409(CPU* c) {
    static const int kHojas[3] = {9, 4, 2};
    if (!gHojasCte || !gMods.hojas) { __real_F_bd409(c); return; }
    uint8_t* const p = gr(gHojasCte, 8);   // zona de constantes: ST64 no deja escribir ahi
    int hojas = kHojas[gMods.hojas];
    if (gHojasObj >= 0) { const size_t v = G->instancesOf(gHojasObj).size(); if (v >= 24) hojas = 0; else if (v >= 12) hojas = 1; }
    const double antes = QD(LD64(gHojasCte)), n = -(double)hojas;
    memcpy(p, &n, 8); __real_F_bd409(c); memcpy(p, &antes, 8);
}
#ifndef __vita__   // (en la Vita, con estos envoltorios vita-elf-create del SDK se cae: 03-12-2026)
// Tiempo inclusivo de algunos scripts con el perfilador (YYC_PERFIL). Cada uno con su -Wl,--wrap en CMakeLists.txt.
// Sin perfilador cuesta una comprobacion por llamada.
static const int kPfScrN = 19;
static double gPfScr[kPfScrN]; static long gPfScrN[kPfScrN]; static int gPfScrDepth[kPfScrN];
static const char* const kPfScrName[kPfScrN] = {"stepPhysics", "stepPhysicsPlayer", "stepPhysicsSimple", "stepGravity", "stepGravitySimple", "isEquipped", "setSpriteExt", "playSound", "setSprite", "inventoryHasItem", "checkRight", "checkLeft", "setPlayerAnimations", "playerMove", "playSoundExt", "animEnd", "isCutscene", "playerPushOutWall", "setPS4Led"};
#define SCRIPT_TIMED(a, k) extern "C" void __real_F_##a(CPU* c); extern "C" void __wrap_F_##a(CPU* c) {         if (!gYycPerf || gPfScrDepth[k]) { __real_F_##a(c); return; }         gPfScrDepth[k]++; double t0 = nowUs(); __real_F_##a(c); gPfScr[k] += nowUs() - t0; gPfScrN[k]++; gPfScrDepth[k]--; }
// los dos a la vez: cronometro y atajo del juego (como SCRIPT_WRAP)
#define SCRIPT_WRAP_T(a, k) static ScriptHook gHook_##a = nullptr; extern "C" void __real_F_##a(CPU* c);     static inline void callHook_##a(CPU* c) {         if (gHook_##a) { uint32_t sp = c->r[4], res = LD32(sp + 12), args = LD32(sp + 20); int argc = (int)LD32(sp + 16);             if (gHook_##a(hostOf(LD32(sp + 4)), hostOf(LD32(sp + 8)), res, argc, args)) { c->r[0] = res; c->r[4] += 4; return; } }         __real_F_##a(c); }     extern "C" void __wrap_F_##a(CPU* c) {         if (!gYycPerf || gPfScrDepth[k]) { callHook_##a(c); return; }         gPfScrDepth[k]++; double t0 = nowUs(); callHook_##a(c); gPfScr[k] += nowUs() - t0; gPfScrN[k]++; gPfScrDepth[k]--; }
SCRIPT_WRAP_T(4b1c, 0) SCRIPT_TIMED(a4b5, 1) SCRIPT_TIMED(130e6, 2) SCRIPT_WRAP_T(13c27, 3) SCRIPT_TIMED(14ddb, 4) SCRIPT_TIMED(b0593, 5) SCRIPT_TIMED(40ae1, 6) SCRIPT_TIMED(1bb956, 7) SCRIPT_TIMED(406f4, 8) SCRIPT_TIMED(b2c30, 9) SCRIPT_TIMED(2b7c2, 10) SCRIPT_TIMED(2c13c, 11) SCRIPT_TIMED(260560, 12) SCRIPT_TIMED(b57f6, 13) SCRIPT_TIMED(1bce04, 14) SCRIPT_TIMED(412d0, 15) SCRIPT_TIMED(50cc3, 16) SCRIPT_TIMED(c1ad2, 17) SCRIPT_TIMED(39327, 18)
static void pfScrDump(double n) {
    std::string o; for (int k = 0; k < kPfScrN; k++) { if (!gPfScrN[k]) continue; char b[96]; std::snprintf(b, sizeof b, "%s x%.1f=%.3f ", kPfScrName[k], gPfScrN[k] / n, gPfScr[k] / n / 1000); o += b; gPfScr[k] = 0; gPfScrN[k] = 0; }
    logf("[yycperfil] scripts (inclusivo, ms/frame): %s%c", o.c_str(), 10); }
#else
SCRIPT_WRAP(13c27)
SCRIPT_WRAP(4b1c)
static void pfScrDump(double) {}
#endif
static std::unordered_map<std::string, int> gUserVarSlot;   // nombre de variable de usuario -> casilla
typedef bool (*NativeFn)(Instance* self, Instance* other);
static std::vector<NativeFn> gNative;
// globales del juego por casilla (herramientas de prueba). Las globales tienen su propia numeracion de casillas (no la de g_Vars):
// en Momodora, saveGame guarda "hp" = global[0] y "maxhp" = global[10].
bool yycGlobalGet(int slot, double& v) {
    if (!gGlobalBlk || slot < 0) return false;
    uint32_t s = varRef(gGlobalBlk, (uint32_t)slot); uint32_t k = rkind(s);
    if (k != K_REAL && k != K_INT32 && k != K_INT64 && k != K_BOOL) return false;
    v = rreal(s); return true;
}
bool yycGlobalSet(int slot, double v) { if (!gGlobalBlk || slot < 0) return false; rsetReal(varRef(gGlobalBlk, (uint32_t)slot), v); return true; }
struct AtajoDef { const char* name; NativeFn f; int obj; const char* objName; };
double spriteRadio(const Game& g, int spr); void drawSpriteFrameRapido(Game& g, int spr, double sub, double x, double y, double xs, double ys, double rot, uint32_t col, double alpha); void geomTouchObj(int obj); extern uint64_t gGeomEpoch;   // fn_draw.cpp, runtime.cpp
#if __has_include("atajos_juego.inc")
#include "atajos_juego.inc"   // atajos de eventos del juego: derivado del juego, solo uso personal (no esta en el repositorio)
#else
static const AtajoDef* const kAtajosJuego = nullptr; static const int kNumAtajosJuego = 0; static void initAtajosJuego() {}
int (*gPasoLote(int))(Instance*) { return nullptr; }
#endif
static void initNative() {
    gNative.assign(XL_N, nullptr);
    if (getenv("VS_SINATAJOS")) gYycSinAtajos = true;
    if (gYycSinAtajos) { logf("[yyc] atajos nativos desactivados\n"); return; }
    initAtajosJuego();
    int n = 0;
    for (int k = 0; k < kNumAtajosJuego; k++) { const AtajoDef& t = kAtajosJuego[k];
        auto it = gFnByName.find(t.name);
        if (it == gFnByName.end()) continue;
        if (const char* q = getenv("VS_SINATAJO")) if (strstr(t.name, q)) { logf("[yyc] atajo %s desactivado\n", t.name); continue; }   // comparar uno a uno
        if (t.obj >= 0 && (t.obj >= (int)G->d.objects.size() || G->d.objects[t.obj].name != t.objName)) { logf("[yyc] atajo %s: objeto %d no es %s, sin atajo\n", t.name, t.obj, t.objName); continue; }
        gNative[it->second] = t.f; n++;
    }
    logf("[yyc] atajos nativos activos: %d\n", n);
}

Value yycCall(Game&, int fn, Ctx& ctx, Value* args, int argc) {
    if (fn < 0 || fn >= XL_N) return Value();
    dumpSlots(ctx.self, fn);
    {   // M4 (docs/M4_HUELLA.md): YYC_HUELLA=gml_Object_oPlayer_Step_1 -> estado de la instancia al entrar, como el original
        static int hf = -2; static long hn = 0;
        if (hf == -2) { hf = -1; if (const char* e = getenv("YYC_HUELLA")) for (int i = 0; i < XL_N; i++) if (!gFnPlain.empty() && gFnPlain[i] == e) hf = i; }
        static int fMain = -2; static long nMain = -1;   // frames contados como en el trazador del original: llamadas a oMain_Step_0
        if (fMain == -2) { fMain = -1; if (hf >= 0) for (int i = 0; i < XL_N; i++) if (gFnPlain[i] == "gml_Object_oMain_Step_0") fMain = i; }
        if (hf >= 0 && fn == fMain) nMain++;
        if (hf >= 0 && gFnPlain[fn].compare(0, 9, "gml_Room_") == 0) logf("[marca] %s en el frame %ld%c", gFnPlain[fn].c_str(), nMain, 10);
        if (hf >= 0 && fn == hf && hn == 0) logf("[marca] primer Begin Step de oPlayer en el frame %ld%c", nMain, 10);
        if (fn == hf && ctx.self) { Instance* i = ctx.self;
            logf("[huella] %ld x %.9g y %.9g spr %d img %.9g hsp %.9g vsp %.9g sala %d id %d f %ld\n", hn++, i->x, i->y, i->sprite, i->image_index, i->hspeed, i->vspeed, G->room, i->id, nMain);
            std::string o = "[vars] " + std::to_string(hn - 1);   // variables de usuario (casilla=valor), como el volcado del original
            for (size_t k = 0; k < slotEnd(i); k++) { uint32_t a = slotPeek(i, (uint32_t)k); if (!a) continue;
                uint32_t kd = LD32(a + 12) & 0xffffff; char b[96];
                if (kd == 0) snprintf(b, sizeof b, " %zu=%.17g", k, QD(LD64(a)));
                else if (kd == 7 || kd == 13) snprintf(b, sizeof b, " %zu=%d", k, (int)LD32(a));
                else if (kd == 10) snprintf(b, sizeof b, " %zu=%lld", k, (long long)LD64(a));
                else if (kd == 1) { uint32_t r = LD32(a); std::string t = r && LD32(r) ? gstr(LD32(r)).substr(0, 24) : std::string();
                    for (auto& ch : t) if (ch == ' ' || ch < 32) ch = '_'; snprintf(b, sizeof b, " %zu=s:%s", k, t.c_str()); }
                else if (kd == 2) snprintf(b, sizeof b, " %zu=A", k);
                else continue;
                o += b; }
            logf("%s%c", o.c_str(), 10); }
    }
    if (gFnKind[fn] == 's') return runScriptFn(fn, ctx.self, ctx.other, args, argc);
    if ((size_t)fn < gNative.size() && gNative[fn]) {
        double t0 = gYycPerf ? nowUs() : 0; bool hecho = gNative[fn](ctx.self, ctx.other);
        if (hecho && gYycPerf) { double dt = nowUs() - t0; gPfEvent += dt; auto& e = gPfEvFn[fn]; e.first += dt; e.second++; }   // los atajos tambien salen en el perfil
        if (hecho) return Value();
    }
    gCtx.push_back({ctx.self, ctx.other});
    uint32_t a[2] = {guestOf(ctx.self), guestOf(ctx.other ? ctx.other : ctx.self)};
    runFn(fn, a, 2);
    gCtx.pop_back();
    return Value();
}

// ------------------------------------------------------------------ arranque
static std::string plainName(const char* mangled) {   // __Z29gml_Object_x_Step_0P9CInstanceS0_ -> gml_Object_x_Step_0
    const char* p = mangled;
    if (!strncmp(p, "__GLOBAL__sub_I_", 16)) return std::string("ctor:") + (p + 16);
    if (strncmp(p, "__Z", 3)) return p;
    p += 3; int n = 0; while (*p >= '0' && *p <= '9') n = n * 10 + (*p++ - '0');
    return std::string(p, std::min<size_t>(n, strlen(p)));
}
// Carga la imagen Mach-O leyendo cada segmento directamente en la memoria del invitado (sin copiar el archivo entero:
// en la Vita la memoria es justa) y busca solo los simbolos que hacen falta.
static bool loadImage(const std::string& path, std::unordered_map<std::string, uint32_t>& syms, std::string& err) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) { err = "no se puede abrir el ejecutable de Mac: " + path; return false; }
    std::vector<uint8_t> h(65536);
    size_t hn = std::fread(h.data(), 1, h.size(), f);
    auto u32 = [&](size_t o) { uint32_t v = 0; if (o + 4 <= hn) memcpy(&v, &h[o], 4); return v; };
    if (u32(0) != 0xFEEDFACEu) { std::fclose(f); err = "no es un Mach-O i386"; return false; }
    gmem = (uint8_t*)calloc(1, WSIZE);
    if (!gmem) { std::fclose(f); err = "sin memoria para el invitado (32 MiB)"; return false; }
    uint32_t ncmds = u32(16), o = 28, symoff = 0, nsyms = 0, stroff = 0, strsize = 0;
    for (uint32_t k = 0; k < ncmds && o + 8 <= hn; k++) {
        uint32_t cmd = u32(o), sz = u32(o + 4);
        if (cmd == 1) {
            uint32_t va = u32(o + 24), vs = u32(o + 28), fo = u32(o + 32), fs = u32(o + 36);
            if (va + vs <= ARENA && fs) { std::fseek(f, fo, SEEK_SET); if (std::fread(gmem + va, 1, fs, f) != fs) { std::fclose(f); err = "lectura incompleta"; return false; } }
        } else if (cmd == 2) { symoff = u32(o + 8); nsyms = u32(o + 12); stroff = u32(o + 16); strsize = u32(o + 20); }
        o += sz;
    }
    if (nsyms) {
        std::vector<uint8_t> st((size_t)nsyms * 12), str(strsize + 1, 0);
        std::fseek(f, symoff, SEEK_SET); size_t r1 = std::fread(st.data(), 1, st.size(), f);
        std::fseek(f, stroff, SEEK_SET); size_t r2 = std::fread(str.data(), 1, strsize, f);
        (void)r1; (void)r2;
        static const char* want[] = {"_g_pGlobal", "_g_Vars", "_g_Funcs", nullptr};
        for (uint32_t i = 0; i < nsyms; i++) {
            uint32_t sx, val; memcpy(&sx, &st[12 * i], 4); uint8_t ty = st[12 * i + 4]; memcpy(&val, &st[12 * i + 8], 4);
            if ((ty & 0xE0) || (ty & 0x0E) != 0x0E || sx >= strsize) continue;
            const char* nm = (const char*)&str[sx];
            for (int w = 0; want[w]; w++) if (!strcmp(nm, want[w])) syms[nm] = val;
        }
    }
    std::fclose(f);
    return true;
}
static const char* kEvName[] = {"Create", "Destroy", "Alarm", "Step", "Collision", "Keyboard", "Mouse", "Other", "Draw", "KeyPress", "KeyRelease", "Trigger"};

static void onCrash(int sig) {
    std::string chain;
    for (int f : gFnStack) { if (!chain.empty()) chain += " > "; chain += gFnPlain.empty() ? XL_NAME[f] : gFnPlain[f]; }
    std::string last; for (int k = 0; k < 16; k++) { const char* n = gLast[(gLastN + k) % 16]; if (n) { last += n; last += " "; } }
    logf("[yyc] CAIDA (senal %d) en %s; ultimas llamadas: %s\n", sig, chain.c_str(), last.c_str());
    std::fprintf(stderr, "[yyc] CAIDA (senal %d) en %s; ultimas llamadas: %s\n", sig, chain.c_str(), last.c_str());
    std::_Exit(3);
}
extern bool gMomoDraw;   // fn_draw.cpp
extern int gWinW, gWinH;
static void vtWatch(const char* who) {
    static bool done = false;
    if (done || !gVtable) return;
    bool bad = LD32(gVtable + 8) != MAGIC_GETREF;
    if (gWatchBlk && LD32(gWatchBlk) != gVtable) bad = true;
    if (!bad) return;
    done = true;
    std::string chain; for (int f : gFnStack) { if (!chain.empty()) chain += " > "; chain += gFnPlain[f]; }
    logf("[yyc] TABLA VIRTUAL PISADA (%08x, bloque %08x) tras %s en %s; ultima %s", LD32(gVtable + 8), gWatchBlk ? LD32(gWatchBlk) : 0, who, chain.c_str(), (gLast[(gLastN + 15) % 16] ? gLast[(gLastN + 15) % 16] : "")); logf("%c", 10);
}
static const char* gImpName() { return gImp; }
static const char* gLastName() { const char* n = gLast[(gLastN + 15) % 16]; return n ? n : ""; }
bool yycOn() { return gOn; }
bool yycInit(Game& g, std::string& err) {
    G = &g;
    std::signal(SIGSEGV, onCrash);
    if (getenv("YYC_PERFIL")) gYycPerf = true;
    if (getenv("YYC_PERFIL_CAPA")) gYycPerf = gYycPerfCapa = true;
    if (getenv("YYC_CUENTA")) { gCountOn = true; std::atexit(dumpCounts); }
    std::unordered_map<std::string, uint32_t> syms;
    if (!loadImage(gYycExe, syms, err)) return false;
    for (const char* s : {"_g_pGlobal", "_g_Vars", "_g_Funcs"}) if (!syms.count(s)) { err = std::string("simbolo no encontrado: ") + s; return false; }
    gVtable = galloc(32);
    for (int k = 0; k < 8; k++) ST32(gVtable + 4 * k, MAGIC_BAD);
    ST32(gVtable + 8, MAGIC_GETREF);
    gGlobalBlk = galloc(16); ST32(gGlobalBlk, gVtable); ST32(gGlobalBlk + 4, 0xFFFFFFFBu);
    ST32(syms["_g_pGlobal"], gGlobalBlk);
    gZeroRV = galloc(16); ST32(gZeroRV + 12, K_REAL);
    // nombres de las funciones traducidas
    gFnPlain.resize(XL_N); gFnKind.resize(XL_N);
    for (int i = 0; i < XL_N; i++) {
        gFnPlain[i] = plainName(XL_NAME[i]);
        gFnKind[i] = gFnPlain[i].rfind("ctor:", 0) == 0 ? 'c' : gFnPlain[i].rfind("gml_Script_", 0) == 0 ? 's' : 'e';
        gFnByName[gFnPlain[i]] = i;
    }
    // variables: integradas por su numero de registro, propias por casilla (las fija el compilador)
    std::unordered_map<std::string, int> yyb;
    for (int i = 0; kYYBuiltins[i]; i++) yyb[kYYBuiltins[i]] = i;
    gBvOfYY.assign(yyb.size(), 0);
    int nsup = 0;
    for (int i = 0; kYYBuiltins[i]; i++) { gBvOfYY[i] = builtinVarByName(kYYBuiltins[i]); nsup += gBvOfYY[i] != 0; if (!strcmp(kYYBuiltins[i], "application_surface")) gYYAppSurf = i; }
    int nv = 0, k = 0;
    for (uint32_t p = syms["_g_Vars"]; LD32(p); p += 4, nv++) {
        uint32_t s = LD32(p); std::string n = gstr(LD32(s));
        auto it = yyb.find(n);
        if (it == yyb.end()) gUserVarSlot[n] = k;
        if (it == yyb.end()) { static FILE* fn = getenv("YYC_NOMBRES") ? fopen(getenv("YYC_NOMBRES"), "w") : nullptr; if (fn) fprintf(fn, "%d %s\n", k, n.c_str()); }
        ST32(s + 4, it != yyb.end() ? (uint32_t)it->second : (uint32_t)(100000 + k++));
    }
    // funciones integradas por indice (g_FUNC_*): se resuelven en el runner o en un script traducido
    int nf = 0, nfOk = 0;
    for (uint32_t p = syms["_g_Funcs"]; LD32(p); p += 4, nf++) {
        uint32_t s = LD32(p); std::string n = gstr(LD32(s));
        ST32(s + 4, (uint32_t)nf);
        gLegacyName.push_back(n); gLegacyFn.push_back(findBuiltin(n));
        auto it = gFnByName.find("gml_Script_" + n);
        gLegacyScript.push_back(it != gFnByName.end() ? it->second : -1);
        if (gLegacyFn.back() || gLegacyScript.back() >= 0) nfOk++; else if (n.rfind("array_", 0) != 0) logf("[yyc] falta la funcion integrada %s\n", n.c_str());   // array_length_* y array_height_* se resuelven aparte (arrFn)
    }
    logf("[yyc] imagen cargada; funciones traducidas %d; variables integradas YYC %d (en el runner %d); g_Vars %d; g_Funcs %d (resueltas %d)\n",
         XL_N, (int)yyb.size(), nsup, nv, nf, nfOk);
    checkYYG();
    gOn = true;
    gMomoDraw = true;
    gWinW = 960; gWinH = 544;   // la ventana del juego es la pantalla de la Vita, sin estirar
    {   // application_surface: tamano del puerto de la primera vista de la primera sala (GMS 1.4)
        const Room& r0 = g.d.rooms[g.d.roomOrder[0]];
        g.appW = r0.w; g.appH = r0.h;
        for (auto& v : r0.views) if (v.enabled) { g.appW = v.pw; g.appH = v.ph; break; }
        logf("[yyc] application_surface %dx%d", g.appW, g.appH); logf("%c", 10);
    }
    // constructores estaticos de la logica (constantes)
    int nc = 0;
    for (int i = 0; i < XL_N; i++) if (gFnKind[i] == 'c') { runFn(i, nullptr, 0); nc++; }
    // eventos de objeto, scripts, codigo de creacion de salas
    int ne = 0, neMiss = 0;
    for (auto& o : g.d.objects)
        for (auto& e : o.events) {
            std::string n = "gml_Object_" + o.name + "_" + (e.type >= 0 && e.type < 12 ? kEvName[e.type] : "?") + "_" + std::to_string(e.sub);
            auto it = gFnByName.find(n);
            if (it != gFnByName.end()) { e.code = YYC_CODE_BASE + it->second; ne++; } else { neMiss++; logf("[yyc] evento sin funcion: %s\n", n.c_str()); }
        }
    int ns = 0;
    for (auto& s : g.d.scripts) {
        auto it = gFnByName.find("gml_Script_" + s.name);
        if (it != gFnByName.end()) { s.code = YYC_CODE_BASE + it->second; ns++; }
    }
    // GMS numera las instancias nuevas despues del mayor id colocado en las salas (si no, chocan con las de sala)
    {   // ids de instancias nuevas: como GMS 1.4, a partir de GEN8.LastObj (el original da LastObj + 1 a la primera; medido en M4).
        // Si no esta game.ios (Vita), id mas alto de las salas + 1, que en Momodora es justo LastObj (106080 + 1 = 106081).
        uint32_t mx = 100000; for (auto& r : g.d.rooms) for (auto& ri : r.insts) mx = std::max(mx, ri.id);
        uint32_t last = mx + 1;
        std::string ios = gYycExe.substr(0, gYycExe.find_last_of("/\\") + 1) + "../Resources/game.ios";
        if (FILE* f = fopen(ios.c_str(), "rb")) {
            uint8_t h[8]; long p = 8;
            while (fseek(f, p, SEEK_SET) == 0 && fread(h, 1, 8, f) == 8) {
                uint32_t n; memcpy(&n, h + 4, 4);
                if (!memcmp(h, "GEN8", 4)) { uint8_t d[20]; if (fread(d, 1, 20, f) == 20) memcpy(&last, d + 12, 4); break; }
                p += 8 + (long)n;
            }
            fclose(f);
        }
        if ((int)last > g.nextId) g.nextId = (int)last;
        logf("[yyc] ids de instancias nuevas desde %u (id mas alto de sala %u)\n", last + 1, mx);
    }
    int nr = 0, nri = 0;
    for (auto& r : g.d.rooms) {
        auto it = gFnByName.find("gml_Room_" + r.name + "_Create");
        if (it != gFnByName.end()) { r.code = YYC_CODE_BASE + it->second; nr++; }
        for (auto& ri : r.insts) {
            if (ri.code < 0) continue;
            auto jt = gFnByName.find("gml_RoomCC_" + r.name + "_" + std::to_string(ri.code) + "_Create");
            if (jt == gFnByName.end()) jt = gFnByName.find("gml_RoomCC_" + r.name + "_" + std::to_string(ri.id) + "_Create");
            if (jt != gFnByName.end()) { ri.code = YYC_CODE_BASE + jt->second; nri++; }
            else { logf("[yyc] codigo de creacion sin funcion: sala %s, instancia %u, codigo %d\n", r.name.c_str(), ri.id, ri.code); ri.code = -1; }
        }
    }
    initNative(); initFastLegacy();
    logf("[yyc] constructores %d; eventos %d (sin funcion %d); scripts %d; salas con codigo %d; instancias con codigo %d\n", nc, ne, neMiss, ns, nr, nri);
    return true;
}
void yycDumpState(int frame) {   // depuracion: VS_DUMPYY=frame -> estado de cada instancia (integradas y casillas)
    for (auto& p : G->insts) { if (!p->alive) continue; Instance* i = p.get();
        std::string o = "[dumpyy] " + std::to_string(frame) + " " + G->d.objects[i->obj].name + " id " + std::to_string(i->id);
        char b[256]; snprintf(b, sizeof b, " x %.9g y %.9g xs %.9g ys %.9g ang %.9g a %.9g mask %d spr %d img %.9g", i->x, i->y, i->xscale, i->yscale, i->angle, i->alpha, i->mask, i->sprite, i->image_index); o += b;
        for (size_t k = 0; k < slotEnd(i); k++) { uint32_t a = slotPeek(i, (uint32_t)k); if (!a) continue; uint32_t kd = rkind(a);
            if (kd == K_REAL) { snprintf(b, sizeof b, " %zu=%.17g", k, QD(LD64(a))); o += b; } else { snprintf(b, sizeof b, " %zu=k%u", k, kd); o += b; } }
        logf("%s%c", o.c_str(), 10); }
}
uint64_t yycHashSlots(uint64_t h, const Instance* i) {
    auto mix = [](uint64_t a, uint64_t b) { a ^= b + 0x9E3779B97F4A7C15ull + (a << 6) + (a >> 2); return a; };
    for (size_t k = 0; k < slotEnd(i); k++) {
        uint32_t a = slotPeek(i, (uint32_t)k); if (!a) continue;
        uint32_t kd = rkind(a); h = mix(h, (uint64_t)k << 8 | kd);
        if (kd == K_REAL || kd == K_INT64) h = mix(h, LD64(a));
        else if (kd == K_INT32 || kd == K_BOOL) h = mix(h, LD32(a));
        else if (kd == K_STRING) { std::string t = rstr(a); for (char ch : t) h = mix(h, (uint8_t)ch); }
    }
    return h;
}
void yycPerfFrame(int frame) {   // llamado por el runner al final de cada frame
    if (!gYycPerf || frame % 300) return;
    double n = 300;
    logf("[yycperfil] por frame: eventos %.2f ms (traducido %.2f, capa %.2f [%ld llamadas], integradas %.2f [%ld llamadas])\n",
         gPfEvent / n / 1000, (gPfEvent - gPfImp) / n / 1000, (gPfImp - gPfBuiltin) / n / 1000, (long)(gPfImpN / n), gPfBuiltin / n / 1000, (long)(gPfBuiltinN / n));
    std::vector<std::pair<double, std::string>> v; for (auto& [k, e] : gPfFn) v.push_back({e.first, std::string(k) + " x" + std::to_string((long)(e.second / n))});
    std::sort(v.rbegin(), v.rend()); std::string o; for (size_t i = 0; i < v.size() && i < 12; i++) { char b[32]; std::snprintf(b, sizeof b, "=%.2f ", v[i].first / n / 1000); o += v[i].second + b; }
    logf("[yycperfil] integradas mas caras (ms/frame): %s\n", o.c_str());
    { std::vector<std::pair<double, std::string>> w; for (auto& [k, e] : gPfImpFn) w.push_back({e.first, std::string(k + 1) + " x" + std::to_string((long)(e.second / n))});
      std::sort(w.rbegin(), w.rend()); std::string q; for (size_t i = 0; i < w.size() && i < 14; i++) { char b[32]; std::snprintf(b, sizeof b, "=%.2f ", w[i].first / n / 1000); q += w[i].second + b; }
      if (gYycPerfCapa) logf("[yycperfil] capa mas cara (ms/frame): %s\n", q.c_str()); gPfImpFn.clear(); }
    { std::vector<std::pair<double, std::string>> w; for (auto& [k, e] : gPfEvFn) w.push_back({e.first, (gFnPlain.empty() ? std::string(XL_NAME[k]) : gFnPlain[k]) + " x" + std::to_string((long)(e.second / n))});
      std::sort(w.rbegin(), w.rend()); std::string q; for (size_t i = 0; i < w.size() && i < 16; i++) { char b[32]; std::snprintf(b, sizeof b, "=%.2f ", w[i].first / n / 1000); q += w[i].second + b; }
      logf("[yycperfil] eventos mas caros (ms/frame): %s\n", q.c_str()); gPfEvFn.clear(); }
    pfScrDump(n);
    gPfEvent = gPfImp = gPfBuiltin = 0; gPfImpN = gPfBuiltinN = 0; gPfFn.clear();
}
void yycReport() {
    if (!gOn) return;
    logf("[yyc] avisos distintos: %d\n", (int)gWarned.size());
}

} // namespace vs
