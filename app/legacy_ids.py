"""Mapování legacy (1.12 a starší, MCEdit .schematic) číselných ID na moderní názvy.

Best-effort: pokrývá vanilla bloky 1.12; neznámá ID se v UI ukážou
v sekci „Ignorované" jako `legacy id:data`.
"""

COLORS = ["white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
          "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"]
WOODS = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak"]

STONE_SLABS = ["smooth_stone_slab", "sandstone_slab", "oak_slab", "cobblestone_slab",
               "brick_slab", "stone_brick_slab", "nether_brick_slab", "quartz_slab"]


def _color(fmt):
    return lambda d: (fmt.format(COLORS[d & 15]), {})


def _pick(options, mask=15):
    def f(d):
        i = d & mask
        return (options[i] if i < len(options) else options[0], {})
    return f


def _fixed(name):
    return lambda d: (name, {})


def _door(name):
    # bit 8 = horní půlka dveří → nepočítat
    return lambda d: None if d & 8 else (name, {})


def _dslab(options):
    def f(d):
        i = d & 7
        return (options[i] if i < len(options) else options[0], {"type": "double"})
    return f


LEGACY = {
    0: _fixed("air"),
    1: _pick(["stone", "granite", "polished_granite", "diorite", "polished_diorite",
              "andesite", "polished_andesite"], 7),
    2: _fixed("grass_block"),
    3: _pick(["dirt", "coarse_dirt", "podzol"], 3),
    4: _fixed("cobblestone"),
    5: _pick([w + "_planks" for w in WOODS], 7),
    6: lambda d: ((WOODS[d & 7] if (d & 7) < 6 else "oak") + "_sapling", {}),
    7: _fixed("bedrock"),
    8: lambda d: ("water", {"level": "1"}),
    9: lambda d: ("water", {"level": str(d & 15)}),
    10: lambda d: ("lava", {"level": "1"}),
    11: lambda d: ("lava", {"level": str(d & 15)}),
    12: _pick(["sand", "red_sand"], 1),
    13: _fixed("gravel"),
    14: _fixed("gold_ore"),
    15: _fixed("iron_ore"),
    16: _fixed("coal_ore"),
    17: lambda d: (["oak", "spruce", "birch", "jungle"][d & 3] + "_log", {}),
    18: lambda d: (["oak", "spruce", "birch", "jungle"][d & 3] + "_leaves", {}),
    19: _pick(["sponge", "wet_sponge"], 1),
    20: _fixed("glass"),
    21: _fixed("lapis_ore"),
    22: _fixed("lapis_block"),
    23: _fixed("dispenser"),
    24: _pick(["sandstone", "chiseled_sandstone", "cut_sandstone"], 3),
    25: _fixed("note_block"),
    26: lambda d: None if d & 8 else ("red_bed", {}),
    27: _fixed("powered_rail"),
    28: _fixed("detector_rail"),
    29: _fixed("sticky_piston"),
    30: _fixed("cobweb"),
    31: _pick(["dead_bush", "short_grass", "fern"], 3),
    32: _fixed("dead_bush"),
    33: _fixed("piston"),
    34: _fixed("piston_head"),
    35: _color("{}_wool"),
    36: _fixed("moving_piston"),
    37: _fixed("dandelion"),
    38: _pick(["poppy", "blue_orchid", "allium", "azure_bluet", "red_tulip",
               "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy"], 15),
    39: _fixed("brown_mushroom"),
    40: _fixed("red_mushroom"),
    41: _fixed("gold_block"),
    42: _fixed("iron_block"),
    43: _dslab(STONE_SLABS),
    44: _pick(STONE_SLABS, 7),
    45: _fixed("bricks"),
    46: _fixed("tnt"),
    47: _fixed("bookshelf"),
    48: _fixed("mossy_cobblestone"),
    49: _fixed("obsidian"),
    50: _fixed("torch"),
    51: _fixed("fire"),
    52: _fixed("spawner"),
    53: _fixed("oak_stairs"),
    54: _fixed("chest"),
    55: _fixed("redstone_wire"),
    56: _fixed("diamond_ore"),
    57: _fixed("diamond_block"),
    58: _fixed("crafting_table"),
    59: _fixed("wheat"),
    60: _fixed("farmland"),
    61: _fixed("furnace"),
    62: _fixed("furnace"),
    63: _fixed("oak_sign"),
    64: _door("oak_door"),
    65: _fixed("ladder"),
    66: _fixed("rail"),
    67: _fixed("cobblestone_stairs"),
    68: _fixed("oak_sign"),
    69: _fixed("lever"),
    70: _fixed("stone_pressure_plate"),
    71: _door("iron_door"),
    72: _fixed("oak_pressure_plate"),
    73: _fixed("redstone_ore"),
    74: _fixed("redstone_ore"),
    75: _fixed("redstone_torch"),
    76: _fixed("redstone_torch"),
    77: _fixed("stone_button"),
    78: lambda d: ("snow", {"layers": str((d & 7) + 1)}),
    79: _fixed("ice"),
    80: _fixed("snow_block"),
    81: _fixed("cactus"),
    82: _fixed("clay"),
    83: _fixed("sugar_cane"),
    84: _fixed("jukebox"),
    85: _fixed("oak_fence"),
    86: _fixed("carved_pumpkin"),
    87: _fixed("netherrack"),
    88: _fixed("soul_sand"),
    89: _fixed("glowstone"),
    90: _fixed("nether_portal"),
    91: _fixed("jack_o_lantern"),
    92: _fixed("cake"),
    93: _fixed("repeater"),
    94: _fixed("repeater"),
    95: _color("{}_stained_glass"),
    96: _fixed("oak_trapdoor"),
    97: _pick(["infested_stone", "infested_cobblestone", "infested_stone_bricks",
               "infested_mossy_stone_bricks", "infested_cracked_stone_bricks",
               "infested_chiseled_stone_bricks"], 7),
    98: _pick(["stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks",
               "chiseled_stone_bricks"], 3),
    99: lambda d: ("mushroom_stem" if d in (10, 15) else "brown_mushroom_block", {}),
    100: lambda d: ("mushroom_stem" if d in (10, 15) else "red_mushroom_block", {}),
    101: _fixed("iron_bars"),
    102: _fixed("glass_pane"),
    103: _fixed("melon"),
    104: _fixed("pumpkin_stem"),
    105: _fixed("melon_stem"),
    106: _fixed("vine"),
    107: _fixed("oak_fence_gate"),
    108: _fixed("brick_stairs"),
    109: _fixed("stone_brick_stairs"),
    110: _fixed("mycelium"),
    111: _fixed("lily_pad"),
    112: _fixed("nether_bricks"),
    113: _fixed("nether_brick_fence"),
    114: _fixed("nether_brick_stairs"),
    115: _fixed("nether_wart"),
    116: _fixed("enchanting_table"),
    117: _fixed("brewing_stand"),
    118: _fixed("cauldron"),
    119: _fixed("end_portal"),
    120: _fixed("end_portal_frame"),
    121: _fixed("end_stone"),
    122: _fixed("dragon_egg"),
    123: _fixed("redstone_lamp"),
    124: _fixed("redstone_lamp"),
    125: _dslab([w + "_slab" for w in WOODS]),
    126: _pick([w + "_slab" for w in WOODS], 7),
    127: _fixed("cocoa"),
    128: _fixed("sandstone_stairs"),
    129: _fixed("emerald_ore"),
    130: _fixed("ender_chest"),
    131: _fixed("tripwire_hook"),
    132: _fixed("tripwire"),
    133: _fixed("emerald_block"),
    134: _fixed("spruce_stairs"),
    135: _fixed("birch_stairs"),
    136: _fixed("jungle_stairs"),
    137: _fixed("command_block"),
    138: _fixed("beacon"),
    139: _pick(["cobblestone_wall", "mossy_cobblestone_wall"], 1),
    140: _fixed("flower_pot"),
    141: _fixed("carrots"),
    142: _fixed("potatoes"),
    143: _fixed("oak_button"),
    144: _fixed("skeleton_skull"),
    145: lambda d: (["anvil", "chipped_anvil", "damaged_anvil"][min((d >> 2) & 3, 2)], {}),
    146: _fixed("trapped_chest"),
    147: _fixed("light_weighted_pressure_plate"),
    148: _fixed("heavy_weighted_pressure_plate"),
    149: _fixed("comparator"),
    150: _fixed("comparator"),
    151: _fixed("daylight_detector"),
    152: _fixed("redstone_block"),
    153: _fixed("nether_quartz_ore"),
    154: _fixed("hopper"),
    155: lambda d: (["quartz_block", "chiseled_quartz_block"][d] if d < 2 else "quartz_pillar", {}),
    156: _fixed("quartz_stairs"),
    157: _fixed("activator_rail"),
    158: _fixed("dropper"),
    159: _color("{}_terracotta"),
    160: _color("{}_stained_glass_pane"),
    161: lambda d: (["acacia", "dark_oak"][d & 1] + "_leaves", {}),
    162: lambda d: (["acacia", "dark_oak"][d & 1] + "_log", {}),
    163: _fixed("acacia_stairs"),
    164: _fixed("dark_oak_stairs"),
    165: _fixed("slime_block"),
    166: _fixed("barrier"),
    167: _fixed("iron_trapdoor"),
    168: _pick(["prismarine", "prismarine_bricks", "dark_prismarine"], 3),
    169: _fixed("sea_lantern"),
    170: _fixed("hay_block"),
    171: _color("{}_carpet"),
    172: _fixed("terracotta"),
    173: _fixed("coal_block"),
    174: _fixed("packed_ice"),
    175: lambda d: None if d & 8 else (
        ["sunflower", "lilac", "tall_grass", "large_fern", "rose_bush", "peony"][min(d & 7, 5)], {}),
    176: _fixed("white_banner"),
    177: _fixed("white_banner"),
    178: _fixed("daylight_detector"),
    179: _pick(["red_sandstone", "chiseled_red_sandstone", "cut_red_sandstone"], 3),
    180: _fixed("red_sandstone_stairs"),
    181: lambda d: ("red_sandstone_slab", {"type": "double"}),
    182: _fixed("red_sandstone_slab"),
    183: _fixed("spruce_fence_gate"),
    184: _fixed("birch_fence_gate"),
    185: _fixed("jungle_fence_gate"),
    186: _fixed("dark_oak_fence_gate"),
    187: _fixed("acacia_fence_gate"),
    188: _fixed("spruce_fence"),
    189: _fixed("birch_fence"),
    190: _fixed("jungle_fence"),
    191: _fixed("dark_oak_fence"),
    192: _fixed("acacia_fence"),
    193: _door("spruce_door"),
    194: _door("birch_door"),
    195: _door("jungle_door"),
    196: _door("acacia_door"),
    197: _door("dark_oak_door"),
    198: _fixed("end_rod"),
    199: _fixed("chorus_plant"),
    200: _fixed("chorus_flower"),
    201: _fixed("purpur_block"),
    202: _fixed("purpur_pillar"),
    203: _fixed("purpur_stairs"),
    204: lambda d: ("purpur_slab", {"type": "double"}),
    205: _fixed("purpur_slab"),
    206: _fixed("end_stone_bricks"),
    207: _fixed("beetroots"),
    208: _fixed("dirt_path"),
    209: _fixed("end_gateway"),
    210: _fixed("repeating_command_block"),
    211: _fixed("chain_command_block"),
    212: _fixed("frosted_ice"),
    213: _fixed("magma_block"),
    214: _fixed("nether_wart_block"),
    215: _fixed("red_nether_bricks"),
    216: _fixed("bone_block"),
    217: _fixed("structure_void"),
    218: _fixed("observer"),
    255: _fixed("structure_block"),
}

for _i, _c in enumerate(COLORS):
    LEGACY[219 + _i] = _fixed(_c + "_shulker_box")
    LEGACY[235 + _i] = _fixed(_c + "_glazed_terracotta")
LEGACY[251] = _color("{}_concrete")
LEGACY[252] = _color("{}_concrete_powder")


def legacy_lookup(bid: int, data: int):
    """Vrátí (name, props), None (přeskočit horní půlky apod.) nebo "unknown"."""
    h = LEGACY.get(bid)
    if h is None:
        return "unknown"
    return h(data)
