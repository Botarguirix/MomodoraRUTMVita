/* Arnes traducido en PC: xl_host image.bin < cases.bin > out.bin */
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <io.h>
#include <stdint.h>
#include "xlrt.h"
void xl_init(uint8_t *image);
void xl_case(const uint32_t *in, uint32_t *rec);

int main(int argc, char **argv) {
    _setmode(0, _O_BINARY);
    _setmode(1, _O_BINARY);
    uint8_t *img = malloc(WSIZE);
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(img, 1, WSIZE, f) != WSIZE) return 2;
    fclose(f);
    xl_init(img);
    static uint32_t in[9 + ARENA_SIZE / 4], rec[12];
    while (fread(in, 4, 9 + ARENA_SIZE / 4, stdin) == 9 + ARENA_SIZE / 4) {
        xl_case(in, rec);
        fwrite(rec, 4, 12, stdout);
        if (getenv("XL_DUMPWIN")) fwrite(img + (WRITABLE - WBASE), 1, WEND - WRITABLE, stdout);
    }
    return 0;
}
