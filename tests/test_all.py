"""Ruční testy parseru – spustit: python tests/test_all.py (po gen_samples.py)."""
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
    if not dm.get("cobblestone"):
        FAILS.append("demo: chybí cobblestone")

    if FAILS:
        print("SELHALO:")
        for f in FAILS:
            print(" -", f)
        sys.exit(1)
    print(f"Všechny testy prošly ✓  (demo: {len(dm)} druhů položek, {demo['totalBlocks']} bloků)")


if __name__ == "__main__":
    run()
