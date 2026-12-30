/* WebAssembly bridge to the standard Mbed TLS 3.6.6 PBKDF2 implementation. */
#include <mbedtls/pkcs5.h>
#include <mbedtls/platform_util.h>
#include <stddef.h>

static unsigned char data[512];
unsigned char *buffer(void) { return data; }
int derive(unsigned n) {
    if (n > 448) return -1;
    int rc = mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256, data, n,
                                         data + 448, 32, 600000, 32, data + 480);
    mbedtls_platform_zeroize(data, 480);
    return rc;
}
