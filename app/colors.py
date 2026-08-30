"""Přibližné barvy bloků pro 3D náhled. Heuristika, ne pixel-perfect textury."""
import hashlib
from functools import lru_cache

DYES = {
    "white": "#e9ecec", "orange": "#f07613", "magenta": "#bd44b3",
    "light_blue": "#3aafd9", "yellow": "#f8c527", "lime": "#70b919",
    "pink": "#ed8dac", "gray": "#3e4447", "light_gray": "#8e8e86",
    "cyan": "#158991", "purple": "#792aac", "blue": "#35399d",
    "brown": "#724728", "green": "#546d1b", "red": "#a12722", "black": "#141519",
}
DYE_SHAPES = {
    "wool", "carpet", "concrete", "concrete_powder", "stained_glass",
    "stained_glass_pane", "terracotta", "glazed_terracotta", "shulker_box",
    "bed", "candle", "candle_cake", "banner", "wall_banner",
}

PLANKS = {
    "oak": "#b8945f", "spruce": "#735531", "birch": "#d7cb8d", "jungle": "#b88764",
    "acacia": "#ba6337", "dark_oak": "#4f3218", "mangrove": "#773934",
    "cherry": "#e7c1b9", "bamboo": "#d2bf65", "crimson": "#7e3a56",
    "warped": "#398382", "pale_oak": "#e3ded4",
}
WOOD_SHAPES = {
    "planks", "stairs", "slab", "fence", "fence_gate", "door", "trapdoor",
    "button", "pressure_plate", "sign", "wall_sign", "hanging_sign",
    "wall_hanging_sign", "boat", "sapling",
}
LOG_SHAPES = {"log", "wood", "stem", "hyphae"}

FOLIAGE = {
    "oak": "#59932a", "spruce": "#4e7136", "birch": "#6a8f46", "jungle": "#4a8f28",
    "acacia": "#5f9226", "dark_oak": "#4e7a27", "mangrove": "#4e7a27",
    "cherry": "#f1b3c4", "azalea": "#5f7628", "flowering_azalea": "#7c8434",
    "pale_oak": "#8c9a80",
}

CORALS = {"tube": "#3a56c8", "brain": "#d05fa3", "bubble": "#a51ba0",
          "fire": "#c1352f", "horn": "#d0b829"}

EXPLICIT = {
    "air": "#000000", "unknown": "#b06ab0",
    # kámen a spol.
    "stone": "#7e7e7e", "granite": "#956755", "polished_granite": "#9a6b59",
    "diorite": "#c6c6c8", "polished_diorite": "#c9c9cb",
    "andesite": "#848587", "polished_andesite": "#87888a",
    "deepslate": "#4b4b4f", "cobbled_deepslate": "#4d4d51",
    "polished_deepslate": "#48484c", "deepslate_bricks": "#474749",
    "deepslate_tiles": "#363638", "chiseled_deepslate": "#46464a",
    "reinforced_deepslate": "#4a4f4a",
    "tuff": "#6d6e64", "calcite": "#dfe0dc", "dripstone_block": "#86695a",
    "pointed_dripstone": "#866b5c", "smooth_stone": "#a1a1a1",
    "stone_bricks": "#7a7a7a", "mossy_stone_bricks": "#74796a",
    "cracked_stone_bricks": "#767676", "chiseled_stone_bricks": "#787878",
    "cobblestone": "#757575", "mossy_cobblestone": "#6a7a5a",
    "bedrock": "#575757", "obsidian": "#0f0b19", "crying_obsidian": "#21123f",
    "bricks": "#97594a", "packed_mud": "#8f6b50", "mud_bricks": "#89684f",
    "mud": "#3c3a3d",
    # hlína, tráva, písek
    "dirt": "#866043", "coarse_dirt": "#7a5a3e", "rooted_dirt": "#90674c",
    "podzol": "#6a4a2a", "grass_block": "#6aa127", "mycelium": "#6f6265",
    "dirt_path": "#977e46", "farmland": "#6c4a2a", "clay": "#a1a7b3",
    "gravel": "#837f7e", "sand": "#dbcfa3", "red_sand": "#ba6521",
    "sandstone": "#dbca9c", "red_sandstone": "#b8641f",
    "snow": "#f5fbfb", "snow_block": "#f2f8f8", "powder_snow": "#f8fdfd",
    "ice": "#7dabf5", "packed_ice": "#8db5f0", "blue_ice": "#74a9f0",
    "water": "#3f76e4", "lava": "#d45a12", "bubble_column": "#3f76e4",
    # nether / end
    "netherrack": "#6e3634", "nether_bricks": "#2c161a",
    "red_nether_bricks": "#471314", "soul_sand": "#513e33", "soul_soil": "#4b3a2f",
    "basalt": "#4a4a4f", "smooth_basalt": "#48484d", "polished_basalt": "#58585d",
    "blackstone": "#2a252c", "polished_blackstone": "#35303a",
    "gilded_blackstone": "#382f27", "glowstone": "#d7a463",
    "shroomlight": "#f2974c", "magma_block": "#8e3f20",
    "crimson_nylium": "#832020", "warped_nylium": "#2f7369",
    "nether_wart_block": "#74090d", "warped_wart_block": "#177879",
    "bone_block": "#d6d1a8", "quartz_block": "#ece6df", "smooth_quartz": "#ede7e0",
    "chiseled_quartz_block": "#e8e2db", "quartz_pillar": "#ebe5de",
    "quartz_bricks": "#eae4dd", "nether_quartz_ore": "#785a56",
    "end_stone": "#dbde9e", "end_stone_bricks": "#dade9f",
    "purpur_block": "#a679a6", "purpur_pillar": "#a97ba9",
    "chorus_plant": "#5c395c", "chorus_flower": "#9b799b", "end_rod": "#e0d8cf",
    "end_portal_frame": "#4a7a5c", "nether_portal": "#7a2bd4",
    "end_gateway": "#050510", "end_portal": "#050510",
    # rudy a bloky surovin
    "coal_ore": "#55575a", "iron_ore": "#8a7d6e", "copper_ore": "#7f6a58",
    "gold_ore": "#937b48", "redstone_ore": "#8a5e5e", "lapis_ore": "#5a6a8c",
    "diamond_ore": "#6d8f8c", "emerald_ore": "#5e7a62",
    "coal_block": "#171717", "iron_block": "#d8d8d8", "gold_block": "#f6d33c",
    "diamond_block": "#66e3d4", "emerald_block": "#2fbf60",
    "redstone_block": "#aa1a09", "lapis_block": "#1e4e9c",
    "netherite_block": "#443f41", "ancient_debris": "#664740",
    "copper_block": "#c06b4a", "exposed_copper": "#a17e68",
    "weathered_copper": "#64a077", "oxidized_copper": "#4fab90",
    "raw_iron_block": "#d8af93", "raw_copper_block": "#9c6a4f",
    "raw_gold_block": "#dda92e",
    "amethyst_block": "#8662c2", "budding_amethyst": "#7a55b9",
    "amethyst_cluster": "#a37fe0", "large_amethyst_bud": "#9a72d6",
    "medium_amethyst_bud": "#9a72d6", "small_amethyst_bud": "#9a72d6",
    # moře
    "prismarine": "#6ca69c", "prismarine_bricks": "#6cab9f",
    "dark_prismarine": "#345f4e", "sea_lantern": "#cfe0da",
    "sponge": "#c1bd48", "wet_sponge": "#999237",
    "glass": "#c8e8e6", "glass_pane": "#c8e8e6", "tinted_glass": "#2a262e",
    "sculk": "#052c34", "sculk_catalyst": "#0f3a42", "sculk_sensor": "#074654",
    "sculk_shrieker": "#1a4a52", "sculk_vein": "#063039", "glow_lichen": "#6f7d71",
    # funkční bloky
    "crafting_table": "#7d5232", "furnace": "#6d6d6d", "blast_furnace": "#565656",
    "smoker": "#5b4a3a", "chest": "#9a6b28", "trapped_chest": "#9a6b28",
    "barrel": "#7a552e", "ender_chest": "#263a3c", "bookshelf": "#a4824d",
    "chiseled_bookshelf": "#a4824d", "lectern": "#a67a4a", "composter": "#8a5a2a",
    "cartography_table": "#6a4a34", "fletching_table": "#c6b686",
    "smithing_table": "#383646", "loom": "#907252", "grindstone": "#888888",
    "stonecutter": "#7a7570", "anvil": "#494949", "chipped_anvil": "#494949",
    "damaged_anvil": "#494949", "cauldron": "#4a4a4a", "hopper": "#3d3d3d",
    "dispenser": "#6e6e6e", "dropper": "#6e6e6e", "observer": "#62605c",
    "piston": "#8a7a5a", "sticky_piston": "#8a7a5a", "piston_head": "#b39b6b",
    "moving_piston": "#8a7a5a",
    "slime_block": "#79c05a", "honey_block": "#eda93b", "honeycomb_block": "#e2971d",
    "tnt": "#c43e34", "note_block": "#5e3c26", "jukebox": "#5a3c28",
    "redstone_lamp": "#7a4a2b", "target": "#e2c0ac", "daylight_detector": "#c3b090",
    "beacon": "#74dfd8", "conduit": "#9a8a6a", "spawner": "#1c2a3a",
    "enchanting_table": "#35283e", "brewing_stand": "#7a6a4a",
    "dragon_egg": "#101014", "barrier": "#a02020", "structure_void": "#888888",
    "structure_block": "#5a4a6a", "jigsaw": "#5a4a6a", "light": "#f8f8c0",
    "lodestone": "#7a7a80", "respawn_anchor": "#4a2080", "bell": "#f6d33c",
    "decorated_pot": "#8a5a42", "flower_pot": "#7a4536", "cake": "#f5ebe0",
    "candle": "#d8c8a8", "candle_cake": "#f5ebe0",
    "skeleton_skull": "#cbc9c9", "skeleton_wall_skull": "#cbc9c9",
    "wither_skeleton_skull": "#2a2a2a", "wither_skeleton_wall_skull": "#2a2a2a",
    "player_head": "#8a5a3a", "player_wall_head": "#8a5a3a",
    "zombie_head": "#4a7a3a", "zombie_wall_head": "#4a7a3a",
    "creeper_head": "#4a9a3a", "creeper_wall_head": "#4a9a3a",
    "dragon_head": "#1a1a1a", "dragon_wall_head": "#1a1a1a",
    "piglin_head": "#d09090", "piglin_wall_head": "#d09090",
    # redstone a doprava
    "redstone_wire": "#b02e26", "repeater": "#969696", "comparator": "#969696",
    "lever": "#7a6a5a", "tripwire": "#6a6a6a", "tripwire_hook": "#888878",
    "rail": "#7a6f5f", "powered_rail": "#9a7a4f", "detector_rail": "#857a68",
    "activator_rail": "#8a6a52", "ladder": "#a8834f", "scaffolding": "#b8945f",
    "iron_bars": "#a8a8a8", "chain": "#3a3f4a", "iron_door": "#c9c9c9",
    "iron_trapdoor": "#cccccc",
    "heavy_weighted_pressure_plate": "#d8d8d8",
    "light_weighted_pressure_plate": "#f6d33c",
    "torch": "#ffd966", "wall_torch": "#ffd966",
    "soul_torch": "#6fe0da", "soul_wall_torch": "#6fe0da",
    "redstone_torch": "#d04b3e", "redstone_wall_torch": "#d04b3e",
    "lantern": "#f3a836", "soul_lantern": "#59d5cf",
    "campfire": "#d78a3a", "soul_campfire": "#58c7c0",
    "fire": "#ff9a2a", "soul_fire": "#33c0c0",
    "ochre_froglight": "#f6e6a0", "verdant_froglight": "#cfe8c8",
    "pearlescent_froglight": "#f0e0ea",
    # rostliny a jídlo
    "cobweb": "#e6eaea", "hay_block": "#d5a83a", "dried_kelp_block": "#3a4428",
    "melon": "#6d9230", "pumpkin": "#c07615", "carved_pumpkin": "#b56b13",
    "jack_o_lantern": "#d9902a", "cactus": "#58822d", "sugar_cane": "#88b26a",
    "bamboo": "#5d9822", "bamboo_block": "#86a844", "vine": "#4e7a27",
    "cave_vines": "#4e7a27", "cave_vines_plant": "#4e7a27",
    "lily_pad": "#2c6a2c", "moss_block": "#596e2d", "moss_carpet": "#596e2d",
    "pale_moss_block": "#8c9a80", "pale_moss_carpet": "#8c9a80",
    "azalea": "#5f7628", "flowering_azalea": "#7c8434",
    "big_dripleaf": "#5a7a2c", "big_dripleaf_stem": "#5a7a2c",
    "small_dripleaf": "#5a7a2c", "spore_blossom": "#d77bb0",
    "hanging_roots": "#a2795a", "mangrove_roots": "#5a4a34",
    "muddy_mangrove_roots": "#46392f", "mangrove_propagule": "#5a8a3a",
    "wheat": "#c8a94e", "carrots": "#55a02c", "potatoes": "#55a02c",
    "beetroots": "#4f7a28", "sweet_berry_bush": "#3f6a2a",
    "nether_wart": "#8a1a1a", "cocoa": "#9a5a2a",
    "dandelion": "#f7e83a", "poppy": "#bd2a22", "blue_orchid": "#3aa0d8",
    "allium": "#b06adf", "azure_bluet": "#e8e8d8", "oxeye_daisy": "#e8e8d0",
    "cornflower": "#5570d8", "lily_of_the_valley": "#e8f0e8",
    "wither_rose": "#2a2a1a", "torchflower": "#e08a2a", "sunflower": "#f8c527",
    "lilac": "#c8a0c8", "rose_bush": "#c02a22", "peony": "#e8b8d0",
    "tall_grass": "#7aab3c", "large_fern": "#7aab3c", "short_grass": "#7aab3c",
    "grass": "#7aab3c", "fern": "#7aab3c", "dead_bush": "#9a7a3a",
    "seagrass": "#3a7a2a", "tall_seagrass": "#3a7a2a", "kelp": "#3a7a3a",
    "kelp_plant": "#3a7a3a", "sea_pickle": "#5a7f3c", "frogspawn": "#6a5a4a",
    "mushroom_stem": "#c9c3b5", "brown_mushroom_block": "#96705a",
    "red_mushroom_block": "#b02622", "brown_mushroom": "#96705a",
    "red_mushroom": "#c03a34", "crimson_fungus": "#9a2020",
    "warped_fungus": "#1aa5a5", "crimson_roots": "#971c3c",
    "warped_roots": "#14907d", "nether_sprouts": "#14907d",
    "weeping_vines": "#971c1c", "weeping_vines_plant": "#971c1c",
    "twisting_vines": "#14907d", "twisting_vines_plant": "#14907d",
    "shulker_box": "#8a5f8a", "terracotta": "#98604b",
    "smooth_sandstone": "#dfce9f", "smooth_red_sandstone": "#b8641f",
}

TRANSPARENT_EXACT = {"water", "bubble_column", "ice", "slime_block", "honey_block"}

SUFFIXES = ("_stairs", "_slab", "_wall", "_fence_gate", "_fence", "_trapdoor",
            "_door", "_pressure_plate", "_button", "_sign", "_hanging_sign",
            "_pane", "_bars", "_grate", "_bulb", "_pillar", "_tiles")

STRIP_PREFIXES = ("waxed_", "stripped_", "infested_", "polished_", "chiseled_",
                  "smooth_", "cut_", "cracked_", "exposed_", "weathered_",
                  "oxidized_", "attached_", "potted_")


def is_transparent(name: str) -> bool:
    return name in TRANSPARENT_EXACT or "glass" in name


def _h2rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb2h(r, g, b):
    return "#{:02x}{:02x}{:02x}".format(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def _scale(hexs, f):
    r, g, b = _h2rgb(hexs)
    return _rgb2h(int(r * f), int(g * f), int(b * f))


def _mix(a, b, t):
    ra, ga, ba = _h2rgb(a)
    rb, gb, bb = _h2rgb(b)
    return _rgb2h(int(ra + (rb - ra) * t), int(ga + (gb - ga) * t), int(ba + (bb - ba) * t))


def _hash_color(name):
    n = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
    hue = (n % 360) / 360.0
    # jednoduché HSL→RGB (s=0.32, l=0.55)
    s, light = 0.32, 0.55
    def f(k):
        k = (k + hue * 12) % 12
        a = s * min(light, 1 - light)
        return light - a * max(-1, min(k - 3, 9 - k, 1))
    return _rgb2h(int(f(0) * 255), int(f(8) * 255), int(f(4) * 255))


def _resolve(name, depth=0):
    if depth > 4:
        return None
    if name in EXPLICIT:
        return EXPLICIT[name]

    # barvené bloky (white_wool, red_stained_glass_pane, ...)
    for dye, col in DYES.items():
        if name.startswith(dye + "_"):
            shape = name[len(dye) + 1:]
            if shape in DYE_SHAPES:
                if shape == "terracotta":
                    return _mix(col, "#98604b", 0.55)
                if shape == "concrete_powder":
                    return _mix(col, "#ffffff", 0.18)
                return col

    # dřeva (oak_stairs, stripped_spruce_log, crimson_planks, ...)
    for sp, col in PLANKS.items():
        if name == sp or name.startswith(sp + "_"):
            shape = name[len(sp) + 1:] if name != sp else "planks"
            if shape in WOOD_SHAPES or not shape:
                return col
            if shape in LOG_SHAPES:
                return _scale(col, 0.72)
            if shape == "leaves":
                return FOLIAGE.get(sp, "#4e7a27")

    # korály
    for kind, col in CORALS.items():
        if name.startswith(kind + "_coral") or name == kind + "_coral":
            return col
    if name.startswith("dead_") and "coral" in name:
        return "#7a736e"

    if name.startswith("mossy_"):
        base = _resolve(name[6:], depth + 1)
        if base:
            return _mix(base, "#596e2d", 0.45)

    for pref in STRIP_PREFIXES:
        if name.startswith(pref):
            r = _resolve(name[len(pref):], depth + 1)
            if r:
                return r

    if name.startswith("deepslate_") and name.endswith("_ore"):
        base = _resolve(name[len("deepslate_"):], depth + 1)
        if base:
            return _scale(base, 0.62)

    for suf in SUFFIXES:
        if name.endswith(suf):
            base = name[: -len(suf)]
            for cand in (base, base + "s", base + "_block", base + "_bricks", base + "_planks"):
                r = _resolve(cand, depth + 1)
                if r:
                    return r

    if name.endswith("_leaves"):
        return "#4e7a27"
    if name.endswith("_log") or name.endswith("_wood"):
        return "#6a5530"
    if name.endswith("_ore"):
        return "#7f7f7f"
    if name.endswith("_head") or name.endswith("_skull"):
        return "#8a5a3a"
    return None


@lru_cache(maxsize=4096)
def color_for(name: str) -> str:
    if ":" in name:  # mod bloky
        name = name.split(":", 1)[-1]
    return _resolve(name) or _hash_color(name)
