"""Voxelová mřížka pro 3D náhled.

Layout dat: index = (y * sz + z) * sx + x  (x nejrychleji, pak z, pak y).
Paleta indexuje *názvy* bloků (bez blockstate props), index 0 = vzduch.
"""
import base64
import sys
from array import array

from .colors import color_for, is_transparent


class VoxelGrid:
    def __init__(self, sx: int, sy: int, sz: int):
        self.sx, self.sy, self.sz = sx, sy, sz
        self.data = array("H", bytes(2 * sx * sy * sz))
        self.palette = ["air"]
        self._index = {"air": 0}

    def viz_index(self, block_id: str) -> int:
        bare = block_id.split(":", 1)[-1] or "air"
        if bare in ("air", "cave_air", "void_air"):
            return 0
        i = self._index.get(bare)
        if i is None:
            i = len(self.palette)
            self._index[bare] = i
            self.palette.append(bare)
        return i

    def to_json(self) -> dict:
        pal = [{"item": p, "color": color_for(p), "t": is_transparent(p)}
               for p in self.palette]
        if len(self.palette) <= 256:
            raw = (self.data.tobytes()[0::2] if sys.byteorder == "little"
                   else self.data.tobytes()[1::2])
            bits = 8
        else:
            if sys.byteorder == "big":
                d = array("H", self.data)
                d.byteswap()
                raw = d.tobytes()
            else:
                raw = self.data.tobytes()
            bits = 16
        return {"sx": self.sx, "sy": self.sy, "sz": self.sz,
                "bits": bits, "palette": pal,
                "data": base64.b64encode(raw).decode("ascii")}
