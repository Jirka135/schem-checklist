"""Převod blockstatů na položky materiálu (pravidla podobná Litematice, zjednodušená)."""
from collections import Counter

AIR = {"air", "cave_air", "void_air"}

IGNORED_REASONS = {
    "piston_head": "hlava pístu – počítá se samotný píst",
    "moving_piston": "blok v pohybu (technický)",
    "fire": "oheň – zapálíš křesadlem",
    "soul_fire": "oheň – zapálíš křesadlem na soul sandu",
    "nether_portal": "vznikne aktivací portálu",
    "end_portal": "nedá se položit",
    "end_gateway": "nedá se položit",
    "frosted_ice": "vzniká enchantem Frost Walker",
    "structure_void": "technický blok",
    "structure_block": "technický blok",
    "jigsaw": "technický blok",
    "light": "technický blok",
}

# blok → item, který na něj reálně potřebuješ
RENAME = {
    "redstone_wire": "redstone",
    "tripwire": "string",
    "farmland": "dirt",
    "dirt_path": "dirt",
    "wheat": "wheat_seeds",
    "beetroots": "beetroot_seeds",
    "carrots": "carrot",
    "potatoes": "potato",
    "torchflower_crop": "torchflower_seeds",
    "pitcher_crop": "pitcher_pod",
    "melon_stem": "melon_seeds",
    "attached_melon_stem": "melon_seeds",
    "pumpkin_stem": "pumpkin_seeds",
    "attached_pumpkin_stem": "pumpkin_seeds",
    "cocoa": "cocoa_beans",
    "cave_vines": "glow_berries",
    "cave_vines_plant": "glow_berries",
    "weeping_vines_plant": "weeping_vines",
    "twisting_vines_plant": "twisting_vines",
    "kelp_plant": "kelp",
    "bamboo_sapling": "bamboo",
    "big_dripleaf_stem": "big_dripleaf",
    "sweet_berry_bush": "sweet_berries",
    "tall_seagrass": "seagrass",
}

FACE_PROPS = ("north", "south", "east", "west", "up", "down")
FACE_BLOCKS = {"glow_lichen", "sculk_vein", "resin_clump"}

FLUID_NOTES = {
    "water_bucket": "zdrojové bloky vody (vč. waterlogged) – kbelík je znovupoužitelný",
    "lava_bucket": "zdrojové bloky lávy – kbelík je znovupoužitelný",
    "powder_snow_bucket": "bloky prachového sněhu",
}

ENTITY_MAP = {
    "item_frame": "item_frame", "glow_item_frame": "glow_item_frame",
    "painting": "painting", "armor_stand": "armor_stand",
    "end_crystal": "end_crystal", "leash_knot": "lead",
    # legacy jména (1.12 a starší)
    "itemframe": "item_frame", "armorstand": "armor_stand",
    "endercrystal": "end_crystal", "leashknot": "lead",
    "minecartrideable": "minecart", "minecartchest": "chest_minecart",
    "minecartfurnace": "furnace_minecart", "minecarthopper": "hopper_minecart",
    "minecarttnt": "tnt_minecart",
}


def stack_size(item: str) -> int:
    if (item.endswith("_bed") or item.endswith("shulker_box") or item.endswith("_boat")
            or item.endswith("_raft") or item.endswith("minecart")
            or item in {"cake", "water_bucket", "lava_bucket", "powder_snow_bucket"}):
        return 1
    if item.endswith("_sign") or item.endswith("_banner") or item == "armor_stand":
        return 16
    return 64


def pretty(item: str) -> str:
    if item.startswith("legacy "):
        return "Neznámý blok " + item[7:]
    if item.startswith("palette#"):
        return "Poškozená paleta " + item
    name = item.split(":", 1)[-1]
    return name.replace("_", " ").title()


_WALL_SUFFIXES = (
    ("_wall_hanging_sign", "_hanging_sign"),
    ("_wall_sign", "_sign"),
    ("_wall_banner", "_banner"),
    ("_wall_head", "_head"),
    ("_wall_skull", "_skull"),
    ("_wall_fan", "_fan"),
    ("_wall_torch", "_torch"),
)


def _wall_variant(bare: str):
    if bare == "wall_torch":
        return "torch"
    for suf, rep in _WALL_SUFFIXES:
        if bare.endswith(suf):
            return bare[: -len(suf)] + rep
    return None


def _int_prop(props: dict, key: str, default: int = 1) -> int:
    try:
        return max(1, int(props.get(key, default)))
    except (TypeError, ValueError):
        return default


class MaterialList:
    """Akumulátor: blockstaty dovnitř, checklist ven."""

    def __init__(self):
        self.items = Counter()
        self.fluids = Counter()
        self.entities = Counter()
        self.ignored = Counter()
        self._reasons = {}
        self.total_blocks = 0

    def add_ignored(self, key: str, count: int, reason: str = ""):
        self.ignored[key] += count
        if reason:
            self._reasons[key] = reason

    def add_entity(self, eid: str, count: int = 1):
        bare = eid.split(":", 1)[-1].strip().lower()
        self.entities[ENTITY_MAP.get(bare, bare)] += count

    def add_state(self, block_id: str, props: dict, count: int):
        ns, _, bare = block_id.rpartition(":")
        if ns and ns != "minecraft":
            # modovaný blok – necháme plné ID, ať je vidět co to je
            self.total_blocks += count
            self.items[block_id] += count
            return
        if bare in AIR:
            return
        self.total_blocks += count

        if props.get("waterlogged") == "true":
            self.fluids["water_bucket"] += count

        if bare in ("water", "bubble_column"):
            if bare == "bubble_column" or props.get("level", "0") == "0":
                self.fluids["water_bucket"] += count
            return
        if bare == "lava":
            if props.get("level", "0") == "0":
                self.fluids["lava_bucket"] += count
            return
        if bare == "powder_snow":
            self.fluids["powder_snow_bucket"] += count
            return

        # horní půlky dveří / vysokých květin a druhá půlka postele se nepočítají dvakrát
        if props.get("half") == "upper":
            return
        if bare.endswith("_bed") and props.get("part") == "head":
            return

        if bare in IGNORED_REASONS:
            self.add_ignored(bare, count)
            return

        if bare == "candle_cake" or bare.endswith("_candle_cake"):
            self.items["cake"] += count
            self.items[bare[:-5]] += count  # "cyan_candle_cake" → "cyan_candle"
            return

        if bare.startswith("potted_"):
            self.items["flower_pot"] += count
            inner = bare[7:]
            inner = {"azalea_bush": "azalea", "flowering_azalea_bush": "flowering_azalea"}.get(inner, inner)
            self.items[inner] += count
            return

        mult = 1
        if bare.endswith("_slab") and props.get("type") == "double":
            mult = 2
        elif bare == "sea_pickle":
            mult = _int_prop(props, "pickles")
        elif bare == "turtle_egg":
            mult = _int_prop(props, "eggs")
        elif bare == "snow":
            mult = _int_prop(props, "layers")
        elif bare == "candle" or bare.endswith("_candle"):
            mult = _int_prop(props, "candles")
        elif bare in FACE_BLOCKS:
            mult = sum(1 for p in FACE_PROPS if props.get(p) == "true") or 1

        item = RENAME.get(bare)
        if item is None:
            item = _wall_variant(bare)
        if item is None:
            item = bare
        self.items[item] += count * mult

    def to_json(self, **meta):
        mats = [{"item": k, "name": pretty(k), "count": v, "stackSize": stack_size(k)}
                for k, v in self.items.most_common()]
        fluids = [{"item": k, "name": pretty(k), "count": v, "stackSize": 1,
                   "note": FLUID_NOTES.get(k, "")}
                  for k, v in self.fluids.most_common()]
        ents = [{"item": k, "name": pretty(k), "count": v, "stackSize": stack_size(k)}
                for k, v in self.entities.most_common()]
        ignored = [{"item": k, "name": pretty(k), "count": v,
                    "reason": self._reasons.get(k) or IGNORED_REASONS.get(k, "")}
                   for k, v in self.ignored.most_common()]
        return {"ok": True, **meta,
                "totalBlocks": self.total_blocks, "itemKinds": len(mats),
                "materials": mats, "fluids": fluids, "entities": ents, "ignored": ignored}
