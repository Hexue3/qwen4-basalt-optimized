#include <stdio.h>
#include <intrin.h>
int main(){
    int r[4];
    __cpuidex(r, 0, 0); int maxl=r[0];
    __cpuidex(r, 7, 0); unsigned b7=r[1], c7=r[2];
    __cpuidex(r, 7, 1); unsigned a71=r[0], d71=r[3];
    printf("maxleaf=%d AVX2=%d BMI2=%d AVX512F=%d AVXVNNI=%d AVXVNNI_INT8=%d AVX512VNNI=%d\n", maxl, (b7>>5)&1, (b7>>8)&1, (b7>>16)&1, (a71>>4)&1, (d71>>4)&1, (c7>>11)&1);
    return 0;
}
