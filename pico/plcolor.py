"""Final RGB output correction for Pixelled Studio. Never edit scene data."""
try:
    import micropython
except ImportError:
    # Execute the same kernel in CPython for reference and integration tests.
    class micropython:
        @staticmethod
        def viper(f):
            return f

    def ptr8(obj):
        return obj


# int(255 * (i / 255) ** 1.8 + 0.5), precomputed for all byte values.
_GAMMA = (
    b'\x00\x00\x00\x00\x00\x00\x00\x00\x01\x01\x01\x01\x01\x01\x01\x02'
    b'\x02\x02\x02\x02\x03\x03\x03\x03\x04\x04\x04\x04\x05\x05\x05\x06'
    b'\x06\x06\x07\x07\x08\x08\x08\t\t\n\n\n\x0b\x0b\x0c\x0c'
    b'\r\r\x0e\x0e\x0f\x0f\x10\x10\x11\x11\x12\x12\x13\x13\x14\x15'
    b'\x15\x16\x16\x17\x18\x18\x19\x1a\x1a\x1b\x1c\x1c\x1d\x1e\x1e\x1f'
    b'  !"##$%&&\'())*+'
    b',-../01234556789'
    b':;<=>?@ABCDEFGHI'
    b'JKLMNOPQRSTVWXYZ'
    b'[\\]_`abcdfghiklm'
    b'noqrstvwxz{|~\x7f\x80\x81'
    b'\x83\x84\x86\x87\x88\x8a\x8b\x8c\x8e\x8f\x91\x92\x93\x95\x96\x98'
    b'\x99\x9a\x9c\x9d\x9f\xa0\xa2\xa3\xa5\xa6\xa8\xa9\xab\xac\xae\xaf'
    b'\xb1\xb2\xb4\xb5\xb7\xb8\xba\xbc\xbd\xbf\xc0\xc2\xc3\xc5\xc7\xc8'
    b'\xca\xcc\xcd\xcf\xd0\xd2\xd4\xd5\xd7\xd9\xda\xdc\xde\xe0\xe1\xe3'
    b'\xe5\xe6\xe8\xea\xec\xed\xef\xf1\xf3\xf4\xf6\xf8\xfa\xfb\xfd\xff'
)


def apply(data, level):
    if (type(data) is not bytearray or len(data) % 3 or
            type(level) is not int or not 0 <= level <= 255 or
            type(_GAMMA) is not bytes or len(_GAMMA) != 256):
        raise ValueError("RGB buffer or level")
    _rgb(data, _GAMMA, len(data), level)


@micropython.viper
def _rgb(buf, gamma, size: int, level: int):
    p = ptr8(buf)
    table = ptr8(gamma)
    i = 0
    while i < size:
        a = p[i]
        b = p[i+1]
        c = p[i+2]
        lo = a
        hi = a
        if b < lo:
            lo = b
        if b > hi:
            hi = b
        if c < lo:
            lo = c
        if c > hi:
            hi = c
        # Increase HSV saturation by 10%, keeping hue and peak value.
        # This is invariant under the RGB to GRB permutation.
        if lo and hi != lo:
            span = hi - lo
            if span <= 10 * lo:
                # For 0..255, round(delta/10) with half up.
                a -= ((hi - a + 5) * 6554) >> 16
                b -= ((hi - b + 5) * 6554) >> 16
                c -= ((hi - c + 5) * 6554) >> 16
            else:
                # Clamp saturation to 100%, preserving the intermediate channel.
                half = span >> 1
                a -= ((hi - a) * lo + half) // span
                b -= ((hi - b) * lo + half) // span
                c -= ((hi - c) * lo + half) // span
        # Same rounded /255 as Pixelled's master brightness kernel.
        p[i] = ((table[a] * level + 128) * 257) >> 16
        p[i+1] = ((table[b] * level + 128) * 257) >> 16
        p[i+2] = ((table[c] * level + 128) * 257) >> 16
        i += 3
