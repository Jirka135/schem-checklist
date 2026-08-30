"""Detekce formátu schematiku, převod na seznam materiálu + voxelová mřížka pro 3D náhled."""
from collections import Counter

from . import nbt
from .legacy_ids import legacy_lookup
from .materials import MaterialList
from .voxels import VoxelGrid

MAX_VOLUME = 80_000_000       # pojistka proti nesmyslným souborům
MAX_VIZ_VOLUME = 16_000_000   # nad tohle neposíláme voxely (payload/paměť)
VIZ_NOTE = "Model je pro 3D náhled moc velký."


def parse_schematic(filename: str, data: bytes, want_voxels: bool = True) -> dict:
    _, root = nbt.load(data)
    stem = (filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].rsplit(".", 1)[0]) or "schematic"

    if "Regions" in root:
        return _parse_litematic(root, stem, want_voxels)
    if isinstance(root.get("Schematic"), dict):
        return _parse_sponge(root["Schematic"], stem, want_voxels)
    if "Palette" in root and "BlockData" in root:
        return _parse_sponge(root, stem, want_voxels)
    if "blocks" in root and ("palette" in root or "palettes" in root):
        return _parse_structure(root, stem, want_voxels)
    if isinstance(root.get("Blocks"), (bytes, bytearray)) and isinstance(root.get("Data"), (bytes, bytearray)):
        return _parse_mcedit(root, stem, want_voxels)
    raise ValueError("neznámý formát (kořen obsahuje: " + ", ".join(sorted(root)) + ")")


def _finish(ml, grid, want_voxels, **meta):
    result = ml.to_json(**meta)
    if grid is not None:
        result["voxels"] = grid.to_json()
    else:
        result["voxels"] = None
        if want_voxels:
            result["voxelsNote"] = VIZ_NOTE
    return result


# ---------------------------------------------------------------- litematic

def _parse_litematic(root, stem, want_voxels):
    meta = root.get("Metadata") or {}
    regions = root.get("Regions") or {}

    infos = []
    for reg in regions.values():
        size = reg.get("Size") or {}
        pos = reg.get("Position") or {}
        s = [int(size.get(k, 0)) for k in ("x", "y", "z")]
        p = [int(pos.get(k, 0)) for k in ("x", "y", "z")]
        # záporná Size = region natažený do záporného směru
        mn = [p[a] + (s[a] + 1 if s[a] < 0 else 0) for a in range(3)]
        infos.append((reg, mn, [abs(v) for v in s]))

    if infos:
        g0 = [min(i[1][a] for i in infos) for a in range(3)]
        g1 = [max(i[1][a] + i[2][a] for i in infos) for a in range(3)]
        gdims = [g1[a] - g0[a] for a in range(3)]
    else:
        g0, gdims = [0, 0, 0], [0, 0, 0]
    gvol = gdims[0] * gdims[1] * gdims[2]
    if gvol > MAX_VOLUME:
        raise ValueError(f"schematik je moc velký ({gvol} bloků)")
    grid = VoxelGrid(*gdims) if want_voxels and 0 < gvol <= MAX_VIZ_VOLUME else None

    ml = MaterialList()
    for reg, mn, (rx, ry, rz) in infos:
        vol = rx * ry * rz
        pal = reg.get("BlockStatePalette") or []
        longs = reg.get("BlockStates") or []
        if pal and vol:
            bits = max(2, (len(pal) - 1).bit_length())
            mask = (1 << bits) - 1
            ul = [v & 0xFFFFFFFFFFFFFFFF for v in longs]
            need = (vol * bits + 63) // 64
            if len(ul) < need:  # poškozený soubor – přečteme, co jde
                vol = (len(ul) * 64) // bits
            counts = [0] * len(pal)
            plen = len(pal)
            if grid is not None:
                viz = [grid.viz_index(e.get("Name", "minecraft:air"),
                                      _strprops(e.get("Properties") or {})) for e in pal]
                gdata = grid.data
                gsx, gsz = grid.sx, grid.sz
                ox, oy, oz = (mn[a] - g0[a] for a in range(3))
                bit = 0
                i = 0
                for y in range(ry):
                    if i >= vol:
                        break
                    for z in range(rz):
                        if i >= vol:
                            break
                        base = ((y + oy) * gsz + (z + oz)) * gsx + ox
                        for x in range(rx):
                            if i >= vol:
                                break
                            w = bit >> 6
                            off = bit & 63
                            v = ul[w] >> off
                            if off + bits > 64:
                                v |= ul[w + 1] << (64 - off)
                            v &= mask
                            bit += bits
                            i += 1
                            if v < plen:
                                counts[v] += 1
                                vz = viz[v]
                                if vz:
                                    gdata[base + x] = vz
            else:
                bit = 0
                for _ in range(vol):
                    w = bit >> 6
                    off = bit & 63
                    v = ul[w] >> off
                    if off + bits > 64:
                        v |= ul[w + 1] << (64 - off)
                    v &= mask
                    bit += bits
                    if v < plen:
                        counts[v] += 1
            for entry, c in zip(pal, counts):
                if c:
                    ml.add_state(entry.get("Name", "minecraft:air"),
                                 _strprops(entry.get("Properties") or {}), c)
        for e in reg.get("Entities") or []:
            if isinstance(e, dict) and e.get("id"):
                ml.add_entity(str(e["id"]))

    size = {"x": gdims[0], "y": gdims[1], "z": gdims[2]}
    if not any(size.values()):
        enc = meta.get("EnclosingSize") or {}
        size = {k: abs(int(enc.get(k, 0))) for k in ("x", "y", "z")}
    name = str(meta.get("Name") or stem)
    return _finish(ml, grid, want_voxels, format="litematic", name=name,
                   size=size, regionCount=len(regions))


def _strprops(props):
    return {str(k): _pv(v) for k, v in props.items()}


def _pv(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


# ---------------------------------------------------------------- sponge .schem

def _parse_sponge(sch, stem, want_voxels):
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
    vol = w * h * length
    if vol > MAX_VOLUME:
        raise ValueError(f"schematik je moc velký ({vol} bloků)")
    # pořadí .schem: x nejrychleji, pak z, pak y — stejné jako naše mřížka
    grid = VoxelGrid(w, h, length) if want_voxels and 0 < vol <= MAX_VIZ_VOLUME else None

    inv = {int(idx): state for state, idx in pal_map.items()}
    data = bytes(bdata)
    counts = Counter()
    if grid is not None:
        gdata = grid.data
        viz_cache = {}
        i = 0
        v = 0
        shf = 0
        for b in data:
            v |= (b & 0x7F) << shf
            if b & 0x80:
                shf += 7
                continue
            counts[v] += 1
            if i < vol:
                vz = viz_cache.get(v)
                if vz is None:
                    state = inv.get(v)
                    sname, sprops = _parse_state_string(state) if state else ("minecraft:air", {})
                    vz = grid.viz_index(sname, sprops)
                    viz_cache[v] = vz
                if vz:
                    gdata[i] = vz
            i += 1
            v = 0
            shf = 0
    else:
        counts = _count_varints(data)

    ml = MaterialList()
    for idx, c in counts.items():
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
    return _finish(ml, grid, want_voxels, format=f"sponge v{ver} (.schem)", name=name,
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

def _parse_structure(root, stem, want_voxels):
    size_l = root.get("size") or [0, 0, 0]
    sx, sy, sz = (int(size_l[i]) if len(size_l) == 3 else 0 for i in range(3))
    pal = root.get("palette")
    if pal is None:
        pals = root.get("palettes") or []
        pal = pals[0] if pals else []
    vol = sx * sy * sz
    grid = VoxelGrid(sx, sy, sz) if want_voxels and 0 < vol <= MAX_VIZ_VOLUME else None
    viz = ([grid.viz_index(e.get("Name", "minecraft:air"), _strprops(e.get("Properties") or {}))
            for e in pal] if grid is not None else None)

    idx_counts = Counter()
    for b in root.get("blocks") or []:
        if not isinstance(b, dict):
            continue
        idx = int(b.get("state", 0))
        idx_counts[idx] += 1
        if grid is not None and 0 <= idx < len(pal):
            pos = b.get("pos") or []
            if len(pos) == 3:
                x, y, z = int(pos[0]), int(pos[1]), int(pos[2])
                if 0 <= x < sx and 0 <= y < sy and 0 <= z < sz and viz[idx]:
                    grid.data[(y * sz + z) * sx + x] = viz[idx]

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
    return _finish(ml, grid, want_voxels, format="structure block (.nbt)", name=stem,
                   size={"x": sx, "y": sy, "z": sz}, regionCount=1)


# ---------------------------------------------------------------- MCEdit .schematic

def _parse_mcedit(root, stem, want_voxels):
    blocks = bytes(root["Blocks"])
    dataarr = bytes(root["Data"])
    n = min(len(blocks), len(dataarr))
    w = int(root.get("Width", 0)) & 0xFFFF
    h = int(root.get("Height", 0)) & 0xFFFF
    length = int(root.get("Length", 0)) & 0xFFFF
    if n > MAX_VOLUME:
        raise ValueError(f"schematik je moc velký ({n} bloků)")
    add = root.get("AddBlocks")
    add = bytes(add) if add else None

    # pořadí .schematic: x nejrychleji, pak z, pak y — stejné jako naše mřížka
    grid = (VoxelGrid(w, h, length)
            if want_voxels and 0 < w * h * length <= MAX_VIZ_VOLUME and n >= w * h * length
            else None)

    pair_counts = Counter()
    if grid is not None or add is not None:
        gdata = grid.data if grid is not None else None
        viz_cache = {}
        for i in range(n):
            bid = blocks[i]
            if add is not None:
                bid |= ((add[i >> 1] >> ((i & 1) * 4)) & 0xF) << 8
            d = dataarr[i] & 0xF
            key = (bid, d)
            pair_counts[key] += 1
            if gdata is None:
                continue
            vz = viz_cache.get(key)
            if vz is None:
                res = legacy_lookup(bid, d)
                if res is None:
                    # horní půlka dveří/postele – jen pro vizualizaci zkusíme spodní
                    res = legacy_lookup(bid, d & 7)
                if res == "unknown":
                    vz = grid.viz_index("unknown")
                elif res is None:
                    vz = 0
                else:
                    vz = grid.viz_index("minecraft:" + res[0], res[1])
                viz_cache[key] = vz
            if vz:
                gdata[i] = vz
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
    return _finish(ml, grid, want_voxels, format="MCEdit (.schematic)", name=stem,
                   size={"x": w, "y": h, "z": length}, regionCount=1)
