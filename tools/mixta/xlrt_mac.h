/* Runtime de xlat.py para la prueba de la ruta mixta: memoria del invitado = imagen de Mac (0..32 MiB). Copia de xlrt.h con otras constantes. */
#pragma once
#include <stdint.h>
#include <string.h>
#include <setjmp.h>

#define WBASE 0x00000000u
#define WEND 0x02000000u
#define WSIZE (WEND - WBASE)
#define WRITABLE 0x00e0c000u
#define ARENA 0x01400000u
#define ARENA_SIZE 0x00b00000u
#define STACKTOP 0x01ff0000u
#define BUDGET_START 3000000

typedef union { uint64_t q[2]; uint32_t d[4]; } X;
typedef struct { double d; int64_t i; uint8_t isint, used; } F87;
typedef struct {
    uint32_t r[8];
    X x[8];
    F87 st[8];
    int top;          /* indice del registro fisico ST0, como TOP del x87 */
    uint16_t fcw;
    int budget;
} CPU;

#ifdef XL_HOST
extern uint8_t *gmem;
#else
/* En el codigo traducido gmem es constante (se fija una vez antes de ejecutar nada): asi el compilador no la recarga
   tras cada escritura en memoria del invitado (-15 % de instrucciones ARM medido en oForestProp_Step). */
extern uint8_t *const gmem;
#endif
extern jmp_buf gfault;
extern uint32_t gfault_addr;
#define FAULT(n) longjmp(gfault, (n))

static inline uint8_t *gr(uint32_t a, uint32_t n) {
    uint32_t o = a - WBASE;
#ifndef XL_NOCHECK   /* version de la Vita: sin comprobacion de limites en cada acceso */
    if (o > WSIZE - n) { gfault_addr = a; FAULT(11); }
#endif
    return gmem + o;
}
static inline uint8_t *gw(uint32_t a, uint32_t n) {
#ifndef XL_NOCHECK
    uint32_t o = a - WRITABLE;
    if (o > WEND - WRITABLE - n) { gfault_addr = a | 1u; FAULT(11); }
#else
    (void)n;
#endif
    return gmem + (a - WBASE);
}
static inline uint32_t LD8(uint32_t a) { return *gr(a, 1); }
static inline uint32_t LD16(uint32_t a) { uint16_t v; memcpy(&v, gr(a, 2), 2); return v; }
static inline uint32_t LD32(uint32_t a) { uint32_t v; memcpy(&v, gr(a, 4), 4); return v; }
static inline uint64_t LD64(uint32_t a) { uint64_t v; memcpy(&v, gr(a, 8), 8); return v; }
static inline X LD128(uint32_t a) { X v; memcpy(&v, gr(a, 16), 16); return v; }
static inline X LD128A(uint32_t a) { if (a & 15) FAULT(11); return LD128(a); }
static inline void ST8(uint32_t a, uint32_t v) { *gw(a, 1) = (uint8_t)v; }
static inline void ST16(uint32_t a, uint32_t v) { uint16_t w = (uint16_t)v; memcpy(gw(a, 2), &w, 2); }
static inline void ST32(uint32_t a, uint32_t v) { memcpy(gw(a, 4), &v, 4); }
static inline void ST64(uint32_t a, uint64_t v) { memcpy(gw(a, 8), &v, 8); }
static inline void ST128(uint32_t a, X v) { memcpy(gw(a, 16), &v, 16); }
static inline void ST128A(uint32_t a, X v) { if (a & 15) FAULT(11); ST128(a, v); }

static inline double QD(uint64_t q) { double d; memcpy(&d, &q, 8); return d; }
static inline uint64_t DQ(double d) { uint64_t q; memcpy(&q, &d, 8); return q; }
static inline float BF(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
static inline uint32_t FB(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }

/* Reglas de NaN de SSE (ver prueba 1) */
__attribute__((noinline, cold)) static float x86nanf(float a, float b) {
    uint32_t ua = FB(a), ub = FB(b);
    if ((ua & 0x7fffffffu) > 0x7f800000u) return BF(ua | 0x00400000u);
    if ((ub & 0x7fffffffu) > 0x7f800000u) return BF(ub | 0x00400000u);
    return BF(0xffc00000u);
}
__attribute__((noinline, cold)) static double x86nand(double a, double b) {
    uint64_t ua = DQ(a), ub = DQ(b);
    if ((ua & 0x7fffffffffffffffull) > 0x7ff0000000000000ull) return QD(ua | 0x0008000000000000ull);
    if ((ub & 0x7fffffffffffffffull) > 0x7ff0000000000000ull) return QD(ub | 0x0008000000000000ull);
    return QD(0xfff8000000000000ull);
}
#define FOP(name, T, nanfn, op) \
    static inline T name(T a, T b) { T r = a op b; if (__builtin_expect(r != r, 0)) r = nanfn(a, b); return r; }
FOP(fadd, float, x86nanf, +) FOP(fsub, float, x86nanf, -) FOP(fmul, float, x86nanf, *) FOP(fdiv, float, x86nanf, /)
FOP(dadd, double, x86nand, +) FOP(dsub, double, x86nand, -) FOP(dmul, double, x86nand, *) FOP(ddiv, double, x86nand, /)

static inline float fsqrt86(float v) {
    if (v != v) return BF(FB(v) | 0x00400000u);
    if (v < 0) return BF(0xffc00000u);
    return __builtin_sqrtf(v);
}
static inline uint32_t cvtt_d(double v) { return (v > -2147483649.0 && v < 2147483648.0) ? (uint32_t)(int32_t)v : 0x80000000u; }
static inline uint32_t cvtt_f(float v) { return (v >= -2147483648.0f && v < 2147483648.0f) ? (uint32_t)(int32_t)v : 0x80000000u; }

/* x87: anillo de 8 registros; leer uno vacio da el "indefinido" (excepciones enmascaradas) */
#define INDEF 0xfff8000000000000ull
static inline F87 *STP(CPU *c, int i) { return &c->st[(c->top + i) & 7]; }
static inline F87 st_get(CPU *c, int i) {
    F87 *p = STP(c, i);
    if (!p->used) { F87 t = {QD(INDEF), 0, 0, 1}; return t; }
    return *p;
}
static inline void st_push(CPU *c, F87 t) {
    c->top = (c->top - 1) & 7;
    if (c->st[c->top].used) { t.d = QD(INDEF); t.isint = 0; }
    t.used = 1;
    c->st[c->top] = t;
}
static inline void st_pop(CPU *c) { c->st[c->top].used = 0; c->top = (c->top + 1) & 7; }
static inline double st_d(F87 t) { return t.isint ? (double)t.i : t.d; }
static inline int64_t x87round(CPU *c, F87 t, int bits) {
    int64_t lim = bits == 32 ? 0x80000000ll : 0;
    if (t.isint) {
        if (bits == 32 && (t.i < -lim || t.i >= lim)) return -lim;
        return t.i;
    }
    double v = t.d, r;
    switch ((c->fcw >> 10) & 3) {
    case 0: r = __builtin_rint(v); break;
    case 1: r = __builtin_floor(v); break;
    case 2: r = __builtin_ceil(v); break;
    default: r = __builtin_trunc(v); break;
    }
    if (bits == 32) return (r == r && r >= -2147483648.0 && r < 2147483648.0) ? (int64_t)r : -lim;
    return (r == r && r >= -9223372036854775808.0 && r < 9223372036854775808.0) ? (int64_t)r : INT64_MIN;
}
#define ST(c, i) (*STP(c, i))
#define FPUSH(t) st_push(c, t)
#define FPOP() st_pop(c)
#define FPUSHI(v) do { F87 t_ = {0, (int64_t)(v), 1, 1}; st_push(c, t_); } while (0)
#define F87LD32(a) do { F87 t_ = {(double)BF(LD32(a)), 0, 0, 1}; st_push(c, t_); } while (0)
#define F87LD64(a) do { uint64_t q_ = LD64(a); \
    if ((q_ & 0x7ff0000000000000ull) == 0x7ff0000000000000ull && (q_ & 0x000fffffffffffffull)) q_ |= 0x0008000000000000ull; \
    F87 t_ = {QD(q_), 0, 0, 1}; st_push(c, t_); } while (0)
#define F87ST32(a) do { F87 t_ = st_get(c, 0); ST32(a, FB(t_.isint ? (float)t_.i : (float)t_.d)); } while (0)
#define F87ST64(a) do { ST64(a, DQ(st_d(st_get(c, 0)))); } while (0)
#define F87IST32(a) ST32(a, (uint32_t)x87round(c, st_get(c, 0), 32))
#define F87IST64(a) ST64(a, (uint64_t)x87round(c, st_get(c, 0), 64))

/* Los registros SSE no se conservan entre llamadas ni pasan argumentos en el ABI i386 de Mac: no se copian en SAVE/LOAD
   (antes 128 bytes de ida y vuelta en cada llamada al motor). */
#define DECL() uint32_t eax, ecx, edx, ebx, esp, ebp, esi, edi; X x0 = {{0, 0}}, x1 = {{0, 0}}, x2 = {{0, 0}}, x3 = {{0, 0}}, x4 = {{0, 0}}, x5 = {{0, 0}}, x6 = {{0, 0}}, x7 = {{0, 0}}; \
    uint32_t zf = 0, cf = 0, sf = 0, of = 0, pf = 0; (void)zf; (void)cf; (void)sf; (void)of; (void)pf
#define LOAD() do { eax = c->r[0]; ecx = c->r[1]; edx = c->r[2]; ebx = c->r[3]; esp = c->r[4]; ebp = c->r[5]; \
    esi = c->r[6]; edi = c->r[7]; } while (0)
#define SAVE() do { c->r[0] = eax; c->r[1] = ecx; c->r[2] = edx; c->r[3] = ebx; c->r[4] = esp; c->r[5] = ebp; \
    c->r[6] = esi; c->r[7] = edi; } while (0)
#define BUDGET() do { if (--c->budget < 0) FAULT(14); } while (0)

void CALLI(CPU *c, uint32_t target);
