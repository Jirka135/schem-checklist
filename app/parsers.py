"""Detekce formátu schematiku a převod na seznam materiálu."""
from collections import Counter

from . import nbt
from .legacy_ids import legacy_lookup
from .materials import MaterialList

MAX_VOLUME = 80_000_000  # pojistka proti nesmyslným souborům


def parse_schematic(filename: str, data: bytes) -> dict:
    _, root = nbt.load(data)
    stem = (filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].rsplit(".", 1)[0]) or "schematic"

    if "Regions" in root:
        return _parse_litematic(root, stem)
    if isinstance(root.get("Schematic"), dict):
        return _parse_sponge(root["Schematic"], stem)
    if "Palette" in root and "BlockData" in root:
        return _parse_sponge(root, stem)
    if "blocks" in root and ("palette" in root or "palettes" in root):
        return _parse_structure(root, stem)
    if isinstance(root.get("Blocks"), (bytes, bytearray)) and isinstance(root.get("Data"), (bytes, bytearray)):
        return _parse_mcedit(root, stem)
    raise ValueError("neznámý formát (kořen obsahuje: " + ", ".join(sorted(root)) + ")")


# ---------------------------------------------------------------- litematic

def _parse_litematic(root, stem):
    meta = root.get("Metadata") or {}
    regions = root.get("Regions") or {}
    ml = MaterialList()
    for reg in regions.values():
        size = reg.get("Size") or {}
        sx, sy, sz = (abs(int(size.get(k, 0))) for k in ("x", "y", "z"))
        vol = sx * sy * sz
        if vol > MAX_VOLUME:
            raise ValueError(f"region je moc velký ({vol} bloků)")
        pal = reg.get("BlockStatePalette") or []
        longs = reg.get("BlockStates") or []
        if pal and vol:
            bits = max(2, (len(pal) - 1).bit_length())
            counts = _count_tight(longs, bits, vol, len(pal))
            for entry, c in zip(pal, counts):
                if c:
                    ml.add_state(entry.get("Name", "minecraft:air"),
                                 _strprops(entry.get("Properties") or {}), c)
        for e in reg.get("Entities") or []:
            if isinstance(e, dict) and e.get("id"):
                ml.add_entity(str(e["id"]))
    enc = meta.get("EnclosingSize") or {}
    size = {k: abs(int(enc.get(k, 0))) for k in ("x", "y", "z")}
    if not any(size.values()) and regions:
        r0 = next(iter(regions.values()))
        size = {k: abs(int((r0.get("Size") or {}).get(k, 0))) for k in ("x", "y", "z")}
    name = str(meta.get("Name") or stem)
    return ml.to_json(format="litematic", name=name, size=size, regionCount=len(regions))


def _count_tight(longs, bits, volume, palette_len):
    """Litematica packing: entry od LSB, přes hranice longů (bez paddingu)."""
    counts = [0] * palette_len
    mask = (1 << bits) - 1
    ul = [v & 0xFFFFFFFFFFFFFFFF for v in longs]
    need = (volume * bits + 63) // 64
    if len(ul) < need:  # poškozený soubor – přečteme, co jde
        volume = (len(ul) * 64) // bits
    bit = 0
    for _ in range(volume):
        w = bit >> 6
        off = bit & 63
        v = ul[w] >> off
        if off + bits > 64:
            v |= ul[w + 1] << (64 - off)
        idx = v & mask
        if idx < palette_len:
            counts[idx] += 1
        bit += bits
    return counts


def _strprops(props):
    return {str(k): _pv(v) for k, v in props.items()}


def _pv(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


# ---------------------------------------------------------------- sponge .schem

def _parse_sponge(sch, stem):
    ver = int(sch.get("Version", 1))
    if isinstance(sch.get("Blocks"), dict):  # v3
        pal_map = sch["Blocks"].get("Palette") or {}
        bdata = sch["Blocks"].get("Data") or b""
    else:  # v1/v2
        pal_map = sch.get("Palette") or {}
        bdata = sch.get("BlockData") or b""
    w = int(sch.get("Width", 0)) & 0xFFFF
    h = int(sch.get("Height", 0)) & 0xFFFF
    length = int(sch.get("Length", 0)) & 0xFFFF

    inv = {int(idx): state for state, idx in pal_map.items()}
    ml = MaterialList()
    for idx, c in _count_varints(bytes(bdata)).items():
        state = inv.get(idx)
        if state is None:
            ml.add_ignored(f"palette#{idx}", c, "index mimo paletu")
            continue
        name, props = _parse_state_string(state)
        ml.add_state(name, props, c)
    for e in sch.get("Entities") or []:
        if isinstance(e, dict):
            eid = e.get("Id") or e.get("id") or (e.get("Data") or {}).get("id")
            if eid:
                ml.add_entity(str(eid))
    meta = sch.get("Metadata") or {}
    name = str(meta.get("Name") or stem)
    return ml.to_json(format=f"sponge v{ver} (.schem)", name=name,
                      size={"x": w, "y": h, "z": length}, regionCount=1)


def _count_varints(data: bytes) -> Counter:
    counts = Counter()
    v = 0
    sh = 0
    for b in data:
        v |= (b & 0x7F) << sh
        if b & 0x80:
            sh += 7
        else:
            counts[v] += 1
            v = 0
            sh = 0
    return counts


def _parse_state_string(s: str):
    if "[" in s:
        name, _, rest = s.partition("[")
        props = {}
        for kv in rest.rstrip("]").split(","):
            if "=" in kv:
                k, _, val = kv.partition("=")
                props[k.strip()] = val.strip()
        return name.strip(), props
    return s.strip(), {}


# ---------------------------------------------------------------- structure block .nbt

def _parse_structure(root, stem):
    size_l = root.get("size") or [0, 0, 0]
    pal = root.get("palette")
    if pal is None:
        pals = root.get("palettes") or []
        pal = pals[0] if pals else []
    idx_counts = Counter()
    for b in root.get("blocks") or []:
        if isinstance(b, dict):
            idx_counts[int(b.get("state", 0))] += 1
    ml = MaterialList()
    for idx, c in idx_counts.items():
        if 0 <= idx < len(pal):
            entry = pal[idx]
            ml.add_state(entry.get("Name", "minecraft:air"),
                         _strprops(entry.get("Properties") or {}), c)
    for e in root.get("entities") or []:
        if isinstance(e, dict):
            eid = (e.get("nbt") or {}).get("id")
            if eid:
                ml.add_entity(str(eid))
    size = ({"x": int(size_l[0]), "y": int(size_l[1]), "z": int(size_l[2])}
            if len(size_l) == 3 else {"x": 0, "y": 0, "z": 0})
    return ml.to_json(format="structure block (.nbt)", name=stem, size=size, regionCount=1)


# ---------------------------------------------------------------- MCEdit .schematic

def _parse_mcedit(root, stem):
    blocks = bytes(root["Blocks"])
    dataarr = bytes(root["Data"])
    n = min(len(blocks), len(dataarr))
    add = root.get("AddBlocks")
    if add:
        add = bytes(add)
        pair_counts = Counter()
        for i in range(n):
            bid = blocks[i] | (((add[i >> 1] >> ((i & 1) * 4)) & 0xF) << 8)
            pair_counts[(bid, dataarr[i] & 0xF)] += 1
    else:
        pair_counts = Counter(zip(blocks[:n], dataarr[:n]))

    ml = MaterialList()
    for (bid, d), c in pair_counts.items():
        res = legacy_lookup(int(bid), int(d) & 0xF)
        if res is None:
            continue
        if res == "unknown":
            ml.add_ignored(f"legacy {bid}:{int(d) & 0xF}", c, "neznámé legacy ID")
            continue
        name, props = res
        ml.add_state("minecraft:" + name, props, c)
    for e in root.get("Entities") or []:
        if isinstance(e, dict) and e.get("id"):
            ml.add_entity(str(e["id"]))
    w = int(root.get("Width", 0)) & 0xFFFF
    h = int(root.get("Height", 0)) & 0xFFFF
    length = int(root.get("Length", 0)) & 0xFFFF
    return ml.to_json(format="MCEdit (.schematic)", name=stem,
                      size={"x": w, "y": h, "z": length}, regionCount=1)
