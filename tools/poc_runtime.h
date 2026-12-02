/* Memoria del invitado para el codigo traducido (little endian en PC y Vita). */
#include <stdint.h>
#include <string.h>

#define GBASE 0x20000000u
#define ARENA 4096u
#define STACKTOP 0x20000u
#define MEMSIZE 0x20000u

#define G(a) (mem + (uint32_t)((a) - GBASE))
#define LD32(a) ld32(G(a))
#define ST32(a, v) st32(G(a), (v))
#define LD8(a) ((uint32_t)*G(a))
#define ST8(a, v) (*G(a) = (uint8_t)(v))
#define LDF(a) ldf(G(a))
#define STF(a, v) stf(G(a), (v))

static inline uint32_t ld32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static inline void st32(uint8_t *p, uint32_t v) { memcpy(p, &v, 4); }
static inline float ldf(const uint8_t *p) { float v; memcpy(&v, p, 4); return v; }
static inline void stf(uint8_t *p, float v) { memcpy(p, &v, 4); }

/* Reglas de NaN de SSE: si el primer operando es NaN se devuelve (silenciado); si no, el
   segundo; si ninguno lo es (inf-inf, 0*inf...), el "indefinido" 0xFFC00000. Solo se entra
   aqui cuando el resultado ya es NaN, asi que el camino normal cuesta una comparacion. */
static inline uint32_t fbits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static inline float bitsf(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
static inline int fisnan(uint32_t u) { return (u & 0x7fffffffu) > 0x7f800000u; }
__attribute__((noinline, cold)) static float x86nan(float a, float b) {
    uint32_t ua = fbits(a), ub = fbits(b);
    if (fisnan(ua)) return bitsf(ua | 0x00400000u);
    if (fisnan(ub)) return bitsf(ub | 0x00400000u);
    return bitsf(0xffc00000u);
}
#define FOP(name, op) \
    static inline float name(float a, float b) { \
        float r = a op b; \
        if (__builtin_expect(r != r, 0)) r = x86nan(a, b); \
        return r; }
FOP(fadd, +) FOP(fsub, -) FOP(fmul, *) FOP(fdiv, /)
