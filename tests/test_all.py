"""Ruční testy parseru – spustit: python tests/test_all.py (po gen_samples.py)."""
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.parsers import parse_schematic  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "samples"
FAILS = []


def check(label, actual, expected):
    if actual != expected:
        FAILS.append(f"{label}: {actual!r} != {expected!r}")


def mats(result):
    return {m["item"]: m["count"] for m in result["materials"]}


def fluids(result):
    return {m["item"]: m["count"] for m in result["fluids"]}


def vox_names(result):
    """Dekóduje voxely na sekvenci jmen bloků."""
    v = result["voxels"]
    raw = base64.b64decode(v["data"])
    if v["bits"] == 16:
        vals = [raw[i] | (raw[i + 1] << 8) for i in range(0, len(raw), 2)]
    else:
        vals = list(raw)
    pal = [p["item"] for p in v["palette"]]
    return v, [pal[i] for i in vals]


def run():
    lit = parse_schematic("sample.litematic", (SAMPLES / "sample.litematic").read_bytes())
    sch = parse_schematic("sample.schem", (SAMPLES / "sample.schem").read_bytes())

    expected = {
        "oak_planks": 10, "oak_door": 3, "red_bed": 2, "oak_slab": 14,
        "candle": 6, "snow": 4, "chest": 1, "wheat_seeds": 4, "dirt": 4,
        "torch": 5, "glow_lichen": 2, "sea_pickle": 3, "flower_pot": 1, "cactus": 1,
    }
    for fmt_name, res in (("litematic", lit), ("schem", sch)):
        m = mats(res)
        for k, v in expected.items():
            check(f"{fmt_name}:{k}", m.get(k, 0), v)
        check(f"{fmt_name}:water_bucket", fluids(res).get("water_bucket", 0), 3)
        check(f"{fmt_name}:totalBlocks", res["totalBlocks"], 55)
        ign = {i["item"]: i["count"] for i in res["ignored"]}
        check(f"{fmt_name}:piston_head", ign.get("piston_head", 0), 1)
    check("parita litematic↔schem", mats(lit), mats(sch))
    ents = {e["item"]: e["count"] for e in sch["entities"]}
    check("schem:item_frame", ents.get("item_frame", 0), 1)

    # voxely: oba formáty musí dát stejnou sekvenci bloků
    vl, names_l = vox_names(lit)
    vs, names_s = vox_names(sch)
    check("voxels:dims", (vl["sx"], vl["sy"], vl["sz"]), (62, 1, 1))
    check("voxels:len", len(names_l), 62)
    check("voxels:nonair", sum(1 for x in names_l if x != "air"), 55)
    check("voxels:parita", names_l, names_s)
    check("voxels:door", "oak_door" in names_l, True)
    colors_ok = all(p["color"].startswith("#") and len(p["color"]) == 7 for p in vl["palette"])
    check("voxels:barvy", colors_ok, True)

    mc = parse_schematic("sample.schematic", (SAMPLES / "sample.schematic").read_bytes())
    m = mats(mc)
    for k, v in {"red_wool": 3, "spruce_planks": 2, "stone_brick_slab": 4,
                 "snow": 4, "oak_door": 1}.items():
        check(f"mcedit:{k}", m.get(k, 0), v)
    check("mcedit:water", fluids(mc).get("water_bucket", 0), 1)
    ign = {i["item"]: i["count"] for i in mc["ignored"]}
    check("mcedit:legacy-unknown", ign.get("legacy 253:0", 0), 1)
    ents = {e["item"]: e["count"] for e in mc["entities"]}
    check("mcedit:item_frame", ents.get("item_frame", 0), 1)
    vm, names_m = vox_names(mc)
    check("mcedit:voxels-nonair", sum(1 for x in names_m if x != "air"), 12)
    check("mcedit:voxels-unknown", "unknown" in names_m, True)
    check("mcedit:voxels-door-upper", names_m.count("oak_door"), 2)

    st = parse_schematic("sample.nbt", (SAMPLES / "sample.nbt").read_bytes())
    m = mats(st)
    check("structure:stone", m.get("stone", 0), 2)
    check("structure:oak_stairs", m.get("oak_stairs", 0), 1)
    ents = {e["item"]: e["count"] for e in st["entities"]}
    check("structure:item_frame", ents.get("item_frame", 0), 1)

    demo = parse_schematic("demo.litematic", (ROOT / "app" / "static" / "demo.litematic").read_bytes())
    dm = mats(demo)
    check("demo:name", demo["name"], "Chaloupka")
    check("demo:oak_door", dm.get("oak_door", 0), 1)
    check("demo:red_bed", dm.get("red_bed", 0), 1)
    check("demo:torch", dm.get("torch", 0), 2)
    check("demo:flower_pot", dm.get("flower_pot", 0), 1)
    check("demo:poppy", dm.get("poppy", 0), 1)
    check("demo:spruce_stairs", dm.get("spruce_stairs", 0), 32)
    check("demo:oak_fence", dm.get("oak_fence", 0), 2)
    check("demo:snow", dm.get("snow", 0), 3)
    if not dm.get("cobblestone"):
        FAILS.append("demo: chybí cobblestone")
    vd, names_d = vox_names(demo)
    check("demo:voxels-dims", (vd["sx"], vd["sy"], vd["sz"]), (9, 6, 9))
    check("demo:voxels-nonair", sum(1 for x in names_d if x != "air"), demo["totalBlocks"])

    if FAILS:
        print("SELHALO:")
        for f in FAILS:
            print(" -", f)
        sys.exit(1)
    print(f"Všechny testy prošly ✓  (demo: {len(dm)} druhů položek, {demo['totalBlocks']} bloků)")


if __name__ == "__main__":
    run()
