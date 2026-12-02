/* Arnes traducido en la Vita: lee image.bin y cases.bin de ux0:data/momoxl/, escribe out.bin y result.txt */
#include <psp2/kernel/processmgr.h>
#include <psp2/io/fcntl.h>
#include <psp2/power.h>
#include <stdio.h>
#include <stdlib.h>
#include "xlrt.h"

int _newlib_heap_size_user = 160 * 1024 * 1024;
void xl_init(uint8_t *image);
void xl_case(const uint32_t *in, uint32_t *rec);

#define DIR "ux0:data/momoxl/"
static int readall(SceUID f, void *b, int len) {
    int got = 0;
    while (got < len) { int r = sceIoRead(f, (uint8_t *)b + got, len - got); if (r <= 0) break; got += r; }
    return got;
}

int main(void) {
    char log[512];
    int n = 0, ncases = 0, ok = 0;
    uint32_t fp;
    __asm__ volatile("vmrs %0, fpscr" : "=r"(fp));
    fp &= ~0x03000000u; /* como SSE: sin FZ ni DN */
    __asm__ volatile("vmsr fpscr, %0" ::"r"(fp));
    uint8_t *img = malloc(WSIZE);
    SceUID fi = sceIoOpen(DIR "image.bin", SCE_O_RDONLY, 0);
    SceUID fc = sceIoOpen(DIR "cases.bin", SCE_O_RDONLY, 0);
    SceUID fo = sceIoOpen(DIR "out.bin", SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);
    if (!img || fi < 0 || fc < 0 || fo < 0 || readall(fi, img, WSIZE) != (int)WSIZE) {
        n = snprintf(log, sizeof log, "[error] img=%p fi=%x fc=%x fo=%x\n", img, fi, fc, fo);
    } else {
        xl_init(img);
        static uint32_t in[9 + ARENA_SIZE / 4], rec[12];
        uint64_t t0 = sceKernelGetProcessTimeWide();
        while (readall(fc, in, sizeof in) == (int)sizeof in) {
            xl_case(in, rec);
            sceIoWrite(fo, rec, sizeof rec);
            ncases++;
            ok += rec[0] == 0;
        }
        uint64_t us = sceKernelGetProcessTimeWide() - t0;
        n = snprintf(log, sizeof log, "CPU %d MHz, casos %d (sin fallo %d), %.1f s en total, %.2f ms/caso "
                     "(incluye restaurar 5,9 MB y hash por caso) [bandwidth-bound]\n",
                     scePowerGetArmClockFrequency(), ncases, ok, us / 1e6, us / 1e3 / (ncases ? ncases : 1));
    }
    sceIoClose(fo);
    SceUID f = sceIoOpen(DIR "result.txt", SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);
    if (f >= 0) { sceIoWrite(f, log, n); sceIoClose(f); }
    sceKernelExitProcess(0);
    return 0;
}
