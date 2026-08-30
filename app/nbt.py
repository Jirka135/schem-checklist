"""Minimální čtečka NBT (Java edition, big-endian). Bez závislostí."""
from __future__ import annotations

import gzip
import struct
import zlib

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


def load(data: bytes):
    """Vrátí (jméno_kořene, dict) z gzip/zlib/nekomprimovaných NBT dat."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    elif data[:1] == b"\x78":
        try:
            data = zlib.decompress(data)
        except zlib.error:
            pass
    r = _Reader(data)
    tag = r.u8()
    if tag != TAG_COMPOUND:
        raise ValueError("soubor nevypadá jako NBT (kořen není compound)")
    _root_name = r.string()
    return _root_name, r.compound()


class _Reader:
    __slots__ = ("b", "i")

    def __init__(self, b: bytes):
        self.b = b
        self.i = 0

    def u8(self) -> int:
        v = self.b[self.i]
        self.i += 1
        return v

    def string(self) -> str:
        (n,) = struct.unpack_from(">H", self.b, self.i)
        self.i += 2
        s = self.b[self.i:self.i + n].decode("utf-8", "replace")
        self.i += n
        return s

    def payload(self, tag: int):
        if tag == TAG_BYTE:
            v = struct.unpack_from(">b", self.b, self.i)[0]; self.i += 1; return v
        if tag == TAG_SHORT:
            v = struct.unpack_from(">h", self.b, self.i)[0]; self.i += 2; return v
        if tag == TAG_INT:
            v = struct.unpack_from(">i", self.b, self.i)[0]; self.i += 4; return v
        if tag == TAG_LONG:
            v = struct.unpack_from(">q", self.b, self.i)[0]; self.i += 8; return v
        if tag == TAG_FLOAT:
            v = struct.unpack_from(">f", self.b, self.i)[0]; self.i += 4; return v
        if tag == TAG_DOUBLE:
            v = struct.unpack_from(">d", self.b, self.i)[0]; self.i += 8; return v
        if tag == TAG_BYTE_ARRAY:
            n = struct.unpack_from(">i", self.b, self.i)[0]; self.i += 4
            v = self.b[self.i:self.i + n]; self.i += n; return v
        if tag == TAG_STRING:
            return self.string()
        if tag == TAG_LIST:
            et = self.u8()
            n = struct.unpack_from(">i", self.b, self.i)[0]; self.i += 4
            return [self.payload(et) for _ in range(max(0, n))]
        if tag == TAG_COMPOUND:
            return self.compound()
        if tag == TAG_INT_ARRAY:
            n = struct.unpack_from(">i", self.b, self.i)[0]; self.i += 4
            v = list(struct.unpack_from(f">{n}i", self.b, self.i)); self.i += 4 * n; return v
        if tag == TAG_LONG_ARRAY:
            n = struct.unpack_from(">i", self.b, self.i)[0]; self.i += 4
            v = list(struct.unpack_from(f">{n}q", self.b, self.i)); self.i += 8 * n; return v
        raise ValueError(f"neznámý NBT tag {tag}")

    def compound(self) -> dict:
        d = {}
        while True:
            tag = self.u8()
            if tag == TAG_END:
                return d
            name = self.string()
            d[name] = self.payload(tag)
