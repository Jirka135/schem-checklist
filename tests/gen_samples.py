"""Vygeneruje testovací schematiky do tests/samples/ a demo do app/static/.

Obsahuje mini NBT *writer* (čtečka v app/nbt.py je na něm nezávislá,
takže round-trip testy dávají smysl hlavně díky křížovému srovnání
litematic ↔ schem ↔ schematic ↔ nbt).
"""
import gzip
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = Path(__file__).resolve().parent / "samples"


# ---------------------------------------------------------------- NBT writer
class B(int): pass        # byte
class S(int): pass        # short
class I(int): pass        # int
class L(int): pass        # long
class F(float): pass      # float
class D(float): pass      # double
class BArr(bytes): pass
class IArr(list): pass
class LArr(list): pass


class Lst(list):
    def __init__(self, etag, items=()):
        super().__init__(items)
        self.etag = etag


def _tag_of(v):
    t = type(v)
    if t is B: return 1
    if t is S: return 2
    if t is I: return 3
    if t is L: return 4
    if t is F: return 5
    if t is D: return 6
    if t is BArr or t is bytes: return 7
    if t is str: return 8
    if t is Lst: return 9
    if t is dict: return 10
    if t is IArr: return 11
    if t is LArr: return 12
    raise TypeError(f"hodnota bez NBT typu: {t}")


def _w_payload(out, v):
    t = _tag_of(v)
    if t == 1: out += struct.pack(">b", int(v))
    elif t == 2: out += struct.pack(">h", int(v))
    elif t == 3: out += struct.pack(">i", int(v))
    elif t == 4: out += struct.pack(">q", int(v))
    elif t == 5: out += struct.pack(">f", float(v))
    elif t == 6: out += struct.pack(">d", float(v))
    elif t == 7:
        out += struct.pack(">i", len(v)); out += bytes(v)
    elif t == 8:
        b = v.encode("utf-8"); out += struct.pack(">H", len(b)); out += b
    elif t == 9:
        out += struct.pack(">bi", v.etag, len(v))
        for it in v:
            _w_payload(out, it)
    elif t == 10:
        for k, val in v.items():
            out += struct.pack(">b", _tag_of(val))
            kb = k.encode("utf-8")
            out += struct.pack(">H", len(kb)); out += kb
            _w_payload(out, val)
        out += b"\x00"
    elif t == 11:
        out += struct.pack(">i", len(v)); out += struct.pack(f">{len(v)}i", *v)
    elif t == 12:
        out += struct.pack(">i", len(v)); out += struct.pack(f">{len(v)}q", *v)


def write_nbt(root_name, compound, gz=True):
    out = bytearray()
    out += b"\x0a"
    nb = root_name.encode("utf-8")
    out += struct.pack(">H", len(nb)) + nb
    _w_payload(out, compound)
    data = bytes(out)
    return gzip.compress(data) if gz else data


# ---------------------------------------------------------------- buildery formátů
MASK64 = (1 << 64) - 1


def pack_tight(indices, bits):
    total = len(indices) * bits
    words = [0] * ((total + 63) // 64)
    bit = 0
    for v in indices:
        w = bit >> 6
        off = bit & 63
        words[w] |= (v << off) & MASK64
        if off + bits > 64:
            words[w + 1] |= v >> (64 - off)
        bit += bits
    return LArr((x - (1 << 64)) if x >= (1 << 63) else x for x in words)


def make_litematic(name, size, blocks, entities=()):
    """blocks: dict {(x,y,z): ("minecraft:...", {props})}"""
    sx, sy, sz = size
    palette = [("minecraft:air", {})]
    index = {("minecraft:air", ()): 0}
    arr = [0] * (sx * sy * sz)
    for (x, y, z), (bname, props) in blocks.items():
        key = (bname, tuple(sorted(props.items())))
        if key not in index:
            index[key] = len(palette)
            palette.append((bname, dict(props)))
        arr[(y * sz + z) * sx + x] = index[key]
    bits = max(2, (len(palette) - 1).bit_length())
    pal_nbt = Lst(10, [
        {"Name": bname, **({"Properties": {k: str(v) for k, v in props.items()}} if props else {})}
        for bname, props in palette
    ])
    nonair = sum(1 for v in arr if v)
    region = {
        "Position": {"x": I(0), "y": I(0), "z": I(0)},
        "Size": {"x": I(sx), "y": I(sy), "z": I(sz)},
        "BlockStatePalette": pal_nbt,
        "BlockStates": pack_tight(arr, bits),
        "Entities": Lst(10, [{"id": e} for e in entities]),
        "TileEntities": Lst(10, []),
        "PendingBlockTicks": Lst(10, []),
        "PendingFluidTicks": Lst(10, []),
    }
    root = {
        "MinecraftDataVersion": I(3465),
        "Version": I(5),
        "Metadata": {
            "Name": name,
            "Author": "SchemChecklist",
            "Description": "",
            "TimeCreated": L(1700000000000),
            "TimeModified": L(1700000000000),
            "TotalVolume": I(sx * sy * sz),
            "TotalBlocks": I(nonair),
            "RegionCount": I(1),
            "EnclosingSize": {"x": I(sx), "y": I(sy), "z": I(sz)},
        },
        "Regions": {name: region},
    }
    return write_nbt("", root)


def state_str(name, props):
    if not props:
        return name
    return name + "[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]"


def make_schem(states, entities=()):
    """states: list of (name, props, count) — sponge v2."""
    palette = {}
    data = bytearray()
    total = 0
    for name, props, cnt in states:
        s = state_str(name, props)
        idx = palette.setdefault(s, len(palette))
        total += cnt
        for _ in range(cnt):
            v = idx
            while True:
                b7 = v & 0x7F
                v >>= 7
                if v:
                    data.append(b7 | 0x80)
                else:
                    data.append(b7)
                    break
    root = {
        "Version": I(2),
        "DataVersion": I(3465),
        "Width": S(total), "Height": S(1), "Length": S(1),
        "Palette": {k: I(v) for k, v in palette.items()},
        "PaletteMax": I(len(palette)),
        "BlockData": BArr(bytes(data)),
        "Offset": IArr([0, 0, 0]),
        "Entities": Lst(10, [{"Id": e} for e in entities]),
    }
    return write_nbt("Schematic", root)


def make_structure(size, placed, entities=()):
    """placed: list of ((x,y,z), name, props)"""
    pal = []
    index = {}
    blocks = []
    for pos, name, props in placed:
        key = (name, tuple(sorted(props.items())))
        if key not in index:
            index[key] = len(pal)
            pal.append({"Name": name, **({"Properties": {k: str(v) for k, v in props.items()}} if props else {})})
        blocks.append({"state": I(index[key]),
                       "pos": Lst(3, [I(pos[0]), I(pos[1]), I(pos[2])])})
    root = {
        "DataVersion": I(3465),
        "size": Lst(3, [I(size[0]), I(size[1]), I(size[2])]),
        "palette": Lst(10, pal),
        "blocks": Lst(10, blocks),
        "entities": Lst(10, [
            {"nbt": {"id": e},
             "pos": Lst(6, [D(0.5), D(0.0), D(0.5)]),
             "blockPos": Lst(3, [I(0), I(0), I(0)])}
            for e in entities]),
    }
    return write_nbt("", root)


def make_mcedit(cells, entities=()):
    """cells: list of (blockid, data) — položené za sebe do řádku."""
    n = len(cells)
    ids = bytearray(n)
    dat = bytearray(n)
    for i, (bid, d) in enumerate(cells):
        ids[i] = bid & 0xFF
        dat[i] = d & 0xF
    root = {
        "Width": S(n), "Height": S(1), "Length": S(1),
        "Materials": "Alpha",
        "Blocks": BArr(bytes(ids)),
        "Data": BArr(bytes(dat)),
        "Entities": Lst(10, [{"id": e} for e in entities]),
        "TileEntities": Lst(10, []),
    }
    return write_nbt("Schematic", root)


# ---------------------------------------------------------------- testovací data
# Kanonická sada blockstatů – stejná jde do .litematic i .schem,
# takže výsledky musí vyjít identicky.
CANON = [
    ("minecraft:oak_planks", {}, 10),
    ("minecraft:oak_door", {"half": "lower", "facing": "north", "hinge": "left", "open": "false", "powered": "false"}, 3),
    ("minecraft:oak_door", {"half": "upper", "facing": "north", "hinge": "left", "open": "false", "powered": "false"}, 3),
    ("minecraft:red_bed", {"part": "head", "facing": "north", "occupied": "false"}, 2),
    ("minecraft:red_bed", {"part": "foot", "facing": "north", "occupied": "false"}, 2),
    ("minecraft:oak_slab", {"type": "double"}, 5),
    ("minecraft:oak_slab", {"type": "bottom"}, 4),
    ("minecraft:candle", {"candles": "3", "lit": "false"}, 2),
    ("minecraft:snow", {"layers": "4"}, 1),
    ("minecraft:water", {"level": "0"}, 2),
    ("minecraft:water", {"level": "3"}, 3),
    ("minecraft:chest", {"waterlogged": "true", "facing": "north"}, 1),
    ("minecraft:wheat", {"age": "7"}, 4),
    ("minecraft:farmland", {"moisture": "7"}, 4),
    ("minecraft:wall_torch", {"facing": "east"}, 2),
    ("minecraft:torch", {}, 3),
    ("minecraft:piston_head", {"facing": "up"}, 1),
    ("minecraft:glow_lichen", {"north": "true", "south": "true", "east": "false"}, 1),
    ("minecraft:sea_pickle", {"pickles": "3"}, 1),
    ("minecraft:potted_cactus", {}, 1),
    ("minecraft:air", {}, 7),
]

MCEDIT_CELLS = (
    [(35, 14)] * 3       # red wool
    + [(5, 1)] * 2       # spruce planks
    + [(43, 5)] * 2      # double stone brick slab → 4× slab
    + [(78, 3)]          # snow, 4 vrstvy
    + [(64, 0), (64, 8)]  # dveře dolní+horní → 1
    + [(9, 0)]           # zdroj vody
    + [(253, 0)]         # neznámé ID
    + [(0, 0)] * 2       # vzduch
)

STRUCTURE_PLACED = [
    ((0, 0, 0), "minecraft:stone", {}),
    ((1, 0, 0), "minecraft:stone", {}),
    ((2, 0, 0), "minecraft:oak_stairs", {"facing": "north", "half": "bottom"}),
]


def canon_litematic():
    blocks = {}
    x = 0
    for name, props, cnt in CANON:
        for _ in range(cnt):
            if name != "minecraft:air":
                blocks[(x, 0, 0)] = (name, props)
            x += 1
    return make_litematic("CanonSample", (x, 1, 1), blocks)


# ---------------------------------------------------------------- demo chaloupka
def build_cottage():
    blocks = {}

    def put(x, y, z, name, **props):
        blocks[(x, y, z)] = ("minecraft:" + name, {k: str(v) for k, v in props.items()})

    SX, SY, SZ = 9, 6, 9
    for x in range(SX):                       # podlaha
        for z in range(SZ):
            put(x, 0, z, "cobblestone")
    for y in (1, 2, 3):                       # stěny po obvodu 1..7
        for x in range(1, 8):
            put(x, y, 1, "oak_planks")
            put(x, y, 7, "oak_planks")
        for z in range(2, 7):
            put(1, y, z, "oak_planks")
            put(7, y, z, "oak_planks")
    put(4, 1, 7, "oak_door", half="lower", facing="south", hinge="left", open="false", powered="false")
    put(4, 2, 7, "oak_door", half="upper", facing="south", hinge="left", open="false", powered="false")
    for (x, z) in ((2, 1), (6, 1)):           # okna v z-stěnách
        put(x, 2, z, "glass_pane", east="true", west="true")
    for (x, z) in ((1, 4), (7, 4)):           # okna v x-stěnách
        put(x, 2, z, "glass_pane", north="true", south="true")
    for x in range(SX):                       # střecha: kraj ze schodů, střed z prken
        for z in range(SZ):
            if x == 0:
                put(x, 4, z, "spruce_stairs", facing="east", half="bottom", shape="straight")
            elif x == SX - 1:
                put(x, 4, z, "spruce_stairs", facing="west", half="bottom", shape="straight")
            elif z == 0:
                put(x, 4, z, "spruce_stairs", facing="south", half="bottom", shape="straight")
            elif z == SZ - 1:
                put(x, 4, z, "spruce_stairs", facing="north", half="bottom", shape="straight")
            else:
                put(x, 4, z, "spruce_planks")
    for x in range(2, 7):
        for z in range(2, 7):
            put(x, 5, z, "spruce_slab", type="bottom")
    put(3, 1, 8, "oak_fence")                 # plot u vchodu
    put(5, 1, 8, "oak_fence")
    put(0, 1, 0, "snow", layers="3")          # závěj v rohu
    put(2, 1, 2, "red_bed", part="foot", facing="south")
    put(2, 1, 3, "red_bed", part="head", facing="south")
    put(6, 1, 2, "crafting_table")
    put(6, 1, 3, "chest", facing="west")
    put(5, 1, 2, "furnace", facing="south")
    put(2, 2, 6, "wall_torch", facing="north")
    put(6, 2, 6, "wall_torch", facing="north")
    put(4, 3, 4, "lantern", hanging="true")
    put(3, 1, 5, "potted_poppy")
    put(5, 1, 5, "white_carpet")
    return (SX, SY, SZ), blocks


def main():
    SAMPLES.mkdir(parents=True, exist_ok=True)
    (SAMPLES / "sample.litematic").write_bytes(canon_litematic())
    (SAMPLES / "sample.schem").write_bytes(make_schem(CANON, entities=("minecraft:item_frame",)))
    (SAMPLES / "sample.schematic").write_bytes(make_mcedit(MCEDIT_CELLS, entities=("ItemFrame",)))
    (SAMPLES / "sample.nbt").write_bytes(
        make_structure((3, 1, 1), STRUCTURE_PLACED, entities=("minecraft:item_frame",)))

    size, blocks = build_cottage()
    demo = make_litematic("Chaloupka", size, blocks, entities=("minecraft:item_frame",))
    (ROOT / "app" / "static" / "demo.litematic").write_bytes(demo)
    print("OK – vygenerováno:", SAMPLES, "a app/static/demo.litematic")


if __name__ == "__main__":
    main()
