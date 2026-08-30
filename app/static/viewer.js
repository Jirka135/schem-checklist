// 3D voxel náhled schematiku (three.js). Vystavuje window.SchemViewer.
// Tvary bloků (schody, desky, ploty, ...), ambient occlusion, hover info.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

// barvy palety chceme 1:1 (flat voxely, žádné textury/světla)
THREE.ColorManagement.enabled = false;

const card = document.getElementById("viewer-card");
const wrap = document.getElementById("viewer-wrap");
const canvas = document.getElementById("viewer-canvas");
const note = document.getElementById("v-note");
const info = document.getElementById("v-info");
const modeSel = document.getElementById("v-mode");
const layerInput = document.getElementById("v-layer");
const layerLabel = document.getElementById("v-layer-label");

let renderer = null, scene = null, camera = null, controls = null;
let meshes = [], helper = null, dims = null, schemName = "schematik";
let voxGrid = null, voxPal = null; // pro hover picking

const capPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e9); // drží y <= c
const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 1e9); // drží y >= -c

// ---------------------------------------------------------------- tvary bloků
// Boxy v šestnáctinách bloku: [x0,y0,z0,x1,y1,z1]
const FULL_BOX = [0, 0, 0, 16, 16, 16];
const SHAPE_FULL = { boxes: [FULL_BOX], full: true };

const CHESTS = new Set(["chest", "trapped_chest", "ender_chest", "barrel"]);
const RAILS = new Set(["rail", "powered_rail", "detector_rail", "activator_rail"]);
const CROSS_RE = /(_sapling|_fungus|_roots|_bush|_orchid|_tulip|_daisy|_rose|_propagule)$/;
const CROSS_SET = new Set([
  "short_grass", "grass", "tall_grass", "fern", "large_fern", "dandelion", "poppy",
  "allium", "azure_bluet", "cornflower", "lily_of_the_valley", "wither_rose",
  "torchflower", "sunflower", "lilac", "peony", "pitcher_plant", "brown_mushroom",
  "red_mushroom", "wheat", "carrots", "potatoes", "beetroots", "nether_wart",
  "seagrass", "tall_seagrass", "kelp", "kelp_plant", "sugar_cane", "cobweb",
  "cave_vines", "cave_vines_plant", "weeping_vines", "weeping_vines_plant",
  "twisting_vines", "twisting_vines_plant", "nether_sprouts", "big_dripleaf",
  "small_dripleaf", "spore_blossom", "hanging_roots", "pink_petals",
  "sweet_berry_bush", "torchflower_crop", "pitcher_crop", "mangrove_propagule",
  "bamboo_sapling", "frogspawn", "melon_stem", "pumpkin_stem",
  "attached_melon_stem", "attached_pumpkin_stem", "cocoa", "dead_bush",
]);

const bx = (x0, y0, z0, x1, y1, z1) => [x0, y0, z0, x1, y1, z1];
const boxes = (...b) => ({ boxes: b });

function sideSlabBox(dir, t, y0 = 0, y1 = 16) {
  // deska tloušťky t přilepená na stěnu `dir`
  if (dir === "north") return bx(0, y0, 0, 16, y1, t);
  if (dir === "south") return bx(0, y0, 16 - t, 16, y1, 16);
  if (dir === "west") return bx(0, y0, 0, t, y1, 16);
  return bx(16 - t, y0, 0, 16, y1, 16); // east
}

const OPP = { north: "south", south: "north", west: "east", east: "west" };
const PERP = { north: ["west", "east"], south: ["east", "west"],
               west: ["south", "north"], east: ["north", "south"] };

function halfBox(dir, y0, y1, shrink = 0) {
  const s = shrink;
  if (dir === "north") return bx(s, y0, s, 16 - s, y1, 8);
  if (dir === "south") return bx(s, y0, 8, 16 - s, y1, 16 - s);
  if (dir === "west") return bx(s, y0, s, 8, y1, 16 - s);
  return bx(8, y0, s, 16 - s, y1, 16 - s); // east
}

function quarterBox(d1, d2, y0, y1) {
  const b1 = halfBox(d1, y0, y1), b2 = halfBox(d2, y0, y1);
  return bx(Math.max(b1[0], b2[0]), y0, Math.max(b1[2], b2[2]),
            Math.min(b1[3], b2[3]), y1, Math.min(b1[5], b2[5]));
}

function stairShape(p) {
  const top = p.half === "top";
  const f = OPP[p.facing] ? p.facing : "north";
  const slab = top ? bx(0, 8, 0, 16, 16, 16) : bx(0, 0, 0, 16, 8, 16);
  const ry0 = top ? 0 : 8, ry1 = top ? 8 : 16;
  const sh = p.shape || "straight";
  const out = [slab];
  if (sh === "outer_left") out.push(quarterBox(f, PERP[f][0], ry0, ry1));
  else if (sh === "outer_right") out.push(quarterBox(f, PERP[f][1], ry0, ry1));
  else {
    out.push(halfBox(f, ry0, ry1));
    if (sh === "inner_left") out.push(quarterBox(OPP[f], PERP[f][0], ry0 + 0.02, ry1 - 0.02));
    if (sh === "inner_right") out.push(quarterBox(OPP[f], PERP[f][1], ry0 + 0.02, ry1 - 0.02));
  }
  return { boxes: out };
}

function connections(p) {
  return ["north", "south", "west", "east"].filter(
    d => p[d] && p[d] !== "false" && p[d] !== "none");
}

function fenceShape(p) {
  // střed + tenké rameno ke každé napojené stěně
  return { boxes: [bx(6, 0, 6, 10, 16, 10), ...connections(p).map(d => fenceArm(d))] };
}

function fenceArm(d, w = 7, y0 = 6, y1 = 15) {
  if (d === "north") return bx(w, y0, 0, 16 - w, y1, 8);
  if (d === "south") return bx(w, y0, 8, 16 - w, y1, 16);
  if (d === "west") return bx(0, y0, w, 8, y1, 16 - w);
  return bx(8, y0, w, 16, y1, 16 - w);
}

function wallShape(p) {
  const out = [];
  const conns = connections(p);
  if (p.up !== "false") out.push(bx(4, 0, 4, 12, 16, 12));
  for (const d of conns) out.push(fenceArm(d, 5, 0, 14));
  if (!out.length) out.push(bx(4, 0, 4, 12, 16, 12));
  return { boxes: out };
}

function paneShape(p) {
  const conns = connections(p);
  const out = [bx(7, 0, 7, 9, 16, 9)];
  for (const d of conns) out.push(fenceArm(d, 7, 0, 16));
  if (!conns.length) return boxes(bx(7, 0, 0, 9, 16, 16)); // samostatná tabule
  return { boxes: out };
}

function shapeFor(item, p) {
  p = p || {};
  if (item === "water" || item === "lava" || item === "bubble_column")
    return { fluid: true, boxes: [FULL_BOX] };
  if (item.endsWith("_slab")) {
    if (p.type === "double") return SHAPE_FULL;
    return boxes(p.type === "top" ? bx(0, 8, 0, 16, 16, 16) : bx(0, 0, 0, 16, 8, 16));
  }
  if (item.endsWith("_stairs")) return stairShape(p);
  if (item.endsWith("_carpet") || item === "lily_pad" || item === "redstone_wire"
      || item === "tripwire" || item === "frogspawn")
    return boxes(bx(0, 0, 0, 16, 1, 16));
  if (RAILS.has(item)) return boxes(bx(0, 0.5, 0, 16, 2, 16));
  if (item === "snow") {
    const n = Math.max(1, Math.min(8, parseInt(p.layers || "1", 10) || 1));
    return n >= 8 ? SHAPE_FULL : boxes(bx(0, 0, 0, 16, 2 * n, 16));
  }
  if (item.endsWith("_pressure_plate")) return boxes(bx(1, 0, 1, 15, 1, 15));
  if (item.endsWith("_button")) return boxes(bx(5, 0, 6, 11, 2, 10));
  if (item === "lever") return boxes(bx(5, 0, 4, 11, 3, 12), bx(7, 3, 7, 9, 10, 9));
  if (item.endsWith("_fence_gate")) {
    const axis = (p.facing === "west" || p.facing === "east") ? "x" : "z";
    if (p.open === "true") return boxes(bx(0, 5, 6, 2, 16, 10), bx(14, 5, 6, 16, 16, 10));
    return boxes(axis === "z" ? bx(0, 5, 6, 16, 16, 10) : bx(6, 5, 0, 10, 16, 16));
  }
  if (item.endsWith("_fence")) return fenceShape(p);
  if (item.endsWith("_wall")) return wallShape(p);
  if (item.endsWith("_pane") || item === "iron_bars") return paneShape(p);
  if (item === "chain" || item === "end_rod" || item === "lightning_rod")
    return boxes(bx(6.5, 0, 6.5, 9.5, 16, 9.5));
  if (item.endsWith("_door")) {
    if (p.open === "true") {
      const d = p.hinge === "right" ? PERP[p.facing || "north"][1] : PERP[p.facing || "north"][0];
      return boxes(sideSlabBox(OPP[d] ? d : "west", 3));
    }
    return boxes(sideSlabBox(OPP[p.facing] || "south", 3));
  }
  if (item.endsWith("_trapdoor")) {
    if (p.open === "true") return boxes(sideSlabBox(OPP[p.facing] || "north", 3));
    return boxes(p.half === "top" ? bx(0, 13, 0, 16, 16, 16) : bx(0, 0, 0, 16, 3, 16));
  }
  if (item === "torch" || item === "soul_torch" || item === "redstone_torch")
    return boxes(bx(7, 0, 7, 9, 10, 9));
  if (item.endsWith("wall_torch")) {
    // facing = směr od stěny, na které visí → posuneme k protější stěně
    const off = { north: [0, 5], south: [0, -5], west: [5, 0], east: [-5, 0] }[p.facing] || [0, 0];
    return boxes(bx(7 + off[0], 3, 7 + off[1], 9 + off[0], 13, 9 + off[1]));
  }
  if (item === "lantern" || item === "soul_lantern")
    return boxes(p.hanging === "true" ? bx(5, 5, 5, 11, 13, 11) : bx(5, 0, 5, 11, 8, 11));
  if (CHESTS.has(item)) return boxes(bx(1, 0, 1, 15, 14, 15));
  if (item.endsWith("_bed")) return boxes(bx(0, 0, 0, 16, 9, 16));
  if (item === "farmland" || item === "dirt_path") return boxes(bx(0, 0, 0, 16, 15, 16));
  if (item === "cake" || item.endsWith("candle_cake")) return boxes(bx(1, 0, 1, 15, 8, 15));
  if (item === "candle" || item.endsWith("_candle")) return boxes(bx(6, 0, 6, 10, 7, 10));
  if (item === "sea_pickle") return boxes(bx(6, 0, 6, 10, 6, 10));
  if (item === "turtle_egg") return boxes(bx(5, 0, 5, 11, 7, 11));
  if (item === "flower_pot") return boxes(bx(5, 0, 5, 11, 6, 11));
  if (item.startsWith("potted_"))
    return { boxes: [bx(5, 0, 5, 11, 6, 11)], cross: { y0: 4, h: 10, inset: 4 } };
  if (item.endsWith("_head") || item.endsWith("_skull")) return boxes(bx(4, 0, 4, 12, 8, 12));
  if (item === "ladder" || item === "vine" || item.endsWith("_wall_sign")
      || item.endsWith("_wall_hanging_sign") || item.endsWith("_wall_banner")
      || item.endsWith("_wall_fan"))
    return boxes(sideSlabBox(OPP[p.facing] || "north", 1.5));
  if (item === "glow_lichen" || item === "sculk_vein" || item === "resin_clump") {
    const out = [];
    for (const d of connections(p)) out.push(sideSlabBox(d, 1));
    if (p.down === "true") out.push(bx(0, 0, 0, 16, 1, 16));
    if (p.up === "true") out.push(bx(0, 15, 0, 16, 16, 16));
    return out.length ? { boxes: out } : boxes(bx(0, 0, 0, 16, 1, 16));
  }
  if (item.endsWith("_hanging_sign")) return boxes(bx(2, 4, 7, 14, 14, 9));
  if (item.endsWith("_sign")) return boxes(bx(7, 0, 7, 9, 9, 9), bx(2, 9, 6.7, 14, 16, 9.3));
  if (item.endsWith("_banner")) return boxes(bx(1, 0, 7, 15, 16, 9));
  if (item === "bamboo") return boxes(bx(6.5, 0, 6.5, 9.5, 16, 9.5));
  if (item === "pointed_dripstone" || item.endsWith("amethyst_bud") || item === "amethyst_cluster")
    return { cross: { y0: 0, h: 11, inset: 3 } };
  if (item === "hopper")
    return boxes(bx(0, 10, 0, 16, 16, 16), bx(4, 4, 4, 12, 10, 12), bx(6, 0, 6, 10, 4, 10));
  if (item === "anvil" || item === "chipped_anvil" || item === "damaged_anvil")
    return boxes(bx(2, 0, 2, 14, 4, 14), bx(4, 4, 4, 12, 10, 12), bx(3, 10, 4, 13, 16, 12));
  if (item === "campfire" || item === "soul_campfire") return boxes(bx(0, 0, 0, 16, 7, 16));
  if (item === "daylight_detector") return boxes(bx(0, 0, 0, 16, 6, 16));
  if (item === "enchanting_table") return boxes(bx(0, 0, 0, 16, 12, 16));
  if (item === "stonecutter") return boxes(bx(0, 0, 0, 16, 9, 16));
  if (item === "grindstone") return boxes(bx(2, 2, 2, 14, 14, 14));
  if (item === "lectern") return boxes(bx(0, 0, 0, 16, 2, 16), bx(4, 2, 4, 12, 15, 12));
  if (item === "conduit") return boxes(bx(5, 5, 5, 11, 11, 11));
  if (item === "scaffolding")
    return boxes(bx(0, 14, 0, 16, 16, 16), bx(0, 0, 0, 2, 14, 2), bx(14, 0, 0, 16, 14, 2),
                 bx(0, 0, 14, 2, 14, 16), bx(14, 0, 14, 16, 14, 16));
  if (item === "piston_head")
    return boxes(bx(0, 12, 0, 16, 16, 16), bx(6, 0, 6, 10, 12, 10));
  if (item === "repeater" || item === "comparator") return boxes(bx(0, 0, 0, 16, 2, 16));
  if (CROSS_SET.has(item) || CROSS_RE.test(item) || item.endsWith("_coral"))
    return { cross: { y0: 0, h: 13, inset: 2 } };
  return SHAPE_FULL;
}

// ---------------------------------------------------------------- renderer

function ensureRenderer() {
  if (renderer) return true;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  } catch {
    return false;
  }
  renderer.localClippingEnabled = true;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0b0d10);
  camera = new THREE.PerspectiveCamera(55, 1, 0.1, 4000);
  controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  resize();
  new ResizeObserver(resize).observe(wrap);
  canvas.addEventListener("pointermove", onHover);
  canvas.addEventListener("pointerleave", () => { info.hidden = true; });
  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(scene, camera);
  });
  return true;
}

function resize() {
  if (!renderer) return;
  const w = Math.max(50, wrap.clientWidth);
  const h = Math.max(200, Math.min(480, Math.round(w * 0.62)));
  renderer.setSize(w, h, false);
  canvas.style.height = h + "px";
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

function decode(v) {
  const bin = atob(v.data);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return v.bits === 16 ? new Uint16Array(bytes.buffer) : bytes;
}

function clearMeshes() {
  for (const m of meshes) {
    scene.remove(m);
    m.geometry.dispose();
    m.material.dispose();
  }
  meshes = [];
  if (helper) {
    scene.remove(helper);
    helper = null;
  }
}

// ---------------------------------------------------------------- meshing

const FACE_DEFS = [ // [axis, dir, shade]
  { a: 1, d: 1, s: 1.0 },
  { a: 1, d: -1, s: 0.55 },
  { a: 2, d: 1, s: 0.8 },
  { a: 2, d: -1, s: 0.8 },
  { a: 0, d: 1, s: 0.7 },
  { a: 0, d: -1, s: 0.7 },
];
const AO_F = [1.0, 0.72, 0.56, 0.44];

function jitter(x, y, z) {
  let h = (x * 374761393 + y * 668265263 + z * 2147483647) | 0;
  h = (h ^ (h >> 13)) * 1274126177;
  h = (h ^ (h >> 16)) >>> 0;
  return 0.94 + (h % 1000) / 1000 * 0.1;
}

function buildMeshes(v, grid) {
  const { sx, sy, sz } = v;
  const pal = v.palette;
  const n = pal.length;
  const cr = new Float32Array(n), cg = new Float32Array(n), cb = new Float32Array(n);
  const occl = new Uint8Array(n), trans = new Uint8Array(n);
  const shapes = new Array(n);
  for (let i = 0; i < n; i++) {
    const hex = pal[i].color || "#888888";
    cr[i] = parseInt(hex.slice(1, 3), 16) / 255;
    cg[i] = parseInt(hex.slice(3, 5), 16) / 255;
    cb[i] = parseInt(hex.slice(5, 7), 16) / 255;
    trans[i] = pal[i].t ? 1 : 0;
    shapes[i] = i === 0 ? null : shapeFor(pal[i].item, pal[i].props);
    occl[i] = (i > 0 && !pal[i].t && shapes[i].full) ? 1 : 0;
  }
  const at = (x, y, z) =>
    (x < 0 || y < 0 || z < 0 || x >= sx || y >= sy || z >= sz) ? 0 : grid[(y * sz + z) * sx + x];
  const solid = (x, y, z) => occl[at(x, y, z)];

  const acc = () => ({ pos: [], col: [], idx: [], count: 0 });
  const oAcc = acc(), tAcc = acc();

  // quad s per-vertex AO; corners = 4×[x,y,z] světové souřadnice
  function quad(a, corners, r, g, b, ao) {
    const base = a.count;
    for (let k = 0; k < 4; k++) {
      a.pos.push(corners[k][0], corners[k][1], corners[k][2]);
      const f = ao ? ao[k] : 1;
      a.col.push(r * f, g * f, b * f);
    }
    if (ao && ao[0] + ao[2] < ao[1] + ao[3]) {
      a.idx.push(base + 1, base + 2, base + 3, base + 1, base + 3, base);
    } else {
      a.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }
    a.count += 4;
  }

  // rohy stěny boxu pro osu a a směr d; box = [x0,y0,z0,x1,y1,z1] ve světě
  function faceCorners(box, a, d) {
    const [x0, y0, z0, x1, y1, z1] = box;
    if (a === 1) { // y
      const y = d > 0 ? y1 : y0;
      return d > 0
        ? [[x0, y, z1], [x1, y, z1], [x1, y, z0], [x0, y, z0]]
        : [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]];
    }
    if (a === 2) { // z
      const z = d > 0 ? z1 : z0;
      return d > 0
        ? [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]
        : [[x1, y0, z], [x0, y0, z], [x0, y1, z], [x1, y1, z]];
    }
    const x = d > 0 ? x1 : x0; // x
    return d > 0
      ? [[x, y0, z1], [x, y0, z0], [x, y1, z0], [x, y1, z1]]
      : [[x, y0, z0], [x, y0, z1], [x, y1, z1], [x, y1, z0]];
  }

  // AO pro roh stěny: vzorkuje 2 hrany + roh ve vrstvě za stěnou
  function aoCorner(x, y, z, a, d, cu, cv) {
    const nb = [0, 0, 0];
    nb[a] = d;
    const u = a === 0 ? 1 : 0;
    const vv = a === 2 ? 1 : 2;
    const du = [0, 0, 0], dv = [0, 0, 0];
    du[u] = cu ? 1 : -1;
    dv[vv] = cv ? 1 : -1;
    const s1 = solid(x + nb[0] + du[0], y + nb[1] + du[1], z + nb[2] + du[2]);
    const s2 = solid(x + nb[0] + dv[0], y + nb[1] + dv[1], z + nb[2] + dv[2]);
    const sc = solid(x + nb[0] + du[0] + dv[0], y + nb[1] + du[1] + dv[1], z + nb[2] + du[2] + dv[2]);
    return AO_F[(s1 && s2) ? 3 : s1 + s2 + sc];
  }

  let i = 0;
  for (let y = 0; y < sy; y++) {
    for (let z = 0; z < sz; z++) {
      for (let x = 0; x < sx; x++, i++) {
        const p = grid[i];
        if (!p) continue;
        const isT = trans[p];
        const a = isT ? tAcc : oAcc;
        const sh = shapes[p];
        const j = jitter(x, y, z);
        const R = cr[p] * j, G = cg[p] * j, B = cb[p] * j;

        if (sh.cross) {
          const c = sh.cross;
          const i0 = c.inset / 16, i1 = 1 - c.inset / 16;
          const yy0 = y + c.y0 / 16, yy1 = y + (c.y0 + c.h) / 16;
          quad(a, [[x + i0, yy0, z + i0], [x + i1, yy0, z + i1], [x + i1, yy1, z + i1], [x + i0, yy1, z + i0]], R * 0.92, G * 0.92, B * 0.92, null);
          quad(a, [[x + i0, yy0, z + i1], [x + i1, yy0, z + i0], [x + i1, yy1, z + i0], [x + i0, yy1, z + i1]], R * 0.92, G * 0.92, B * 0.92, null);
          if (!sh.boxes) continue;
        }
        if (!sh.boxes) continue;

        let fluidTop = 16;
        if (sh.fluid && at(x, y + 1, z) !== p) fluidTop = 14;

        for (const b of sh.boxes) {
          const y1 = sh.fluid ? fluidTop : b[4];
          const wb = [x + b[0] / 16, y + b[1] / 16, z + b[2] / 16,
                      x + b[3] / 16, y + y1 / 16, z + b[5] / 16];
          for (const fd of FACE_DEFS) {
            const { a: ax, d, s } = fd;
            // je stěna boxu zarovnaná s hranicí voxelu?
            const lo = [b[0], b[1], b[2]], hi = [b[3], y1, b[5]];
            const flush = d > 0 ? hi[ax] >= 16 : lo[ax] <= 0;
            if (flush) {
              const nx = x + (ax === 0 ? d : 0), ny = y + (ax === 1 ? d : 0), nz = z + (ax === 2 ? d : 0);
              const nb = at(nx, ny, nz);
              if (occl[nb]) continue;               // zakrytá plným blokem
              if (isT && nb === p) continue;        // sklo/voda vedle sebe
              if (sh.fluid && nb === p) continue;
            }
            const corners = faceCorners(wb, ax, d);
            let ao = null;
            if (flush && sh.full) {
              ao = [1, 1, 1, 1];
              const u = ax === 0 ? 1 : 0;   // tangenty stěny
              const vv = ax === 2 ? 1 : 2;
              for (let k = 0; k < 4; k++) {
                const cc = corners[k];
                const cu = (u === 1 ? cc[1] - y : cc[0] - x) > 0.5;
                const cv = (vv === 1 ? cc[1] - y : cc[2] - z) > 0.5;
                ao[k] = aoCorner(x, y, z, ax, d, cu, cv);
              }
            }
            quad(a, corners, R * s, G * s, B * s, ao);
          }
        }
      }
    }
  }

  const mk = (aa, transparent) => {
    if (!aa.count) return;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(aa.pos, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(aa.col, 3));
    geo.setIndex(aa.idx);
    const mat = new THREE.MeshBasicMaterial({
      vertexColors: true,
      side: THREE.DoubleSide,
      clippingPlanes: [capPlane, floorPlane],
      ...(transparent ? { transparent: true, opacity: 0.6, depthWrite: false } : {}),
    });
    const mesh = new THREE.Mesh(geo, mat);
    scene.add(mesh);
    meshes.push(mesh);
  };
  mk(oAcc, false);
  mk(tAcc, true);

  const gsize = Math.max(sx, sz);
  helper = new THREE.GridHelper(gsize, Math.min(gsize, 64), 0x2e3a4e, 0x1b2230);
  helper.position.set(sx / 2, 0, sz / 2);
  scene.add(helper);
}

// ---------------------------------------------------------------- hover picking (DDA)

const _ray = new THREE.Raycaster();
const _ndc = new THREE.Vector2();

function visibleYRange() {
  const mode = modeSel.value;
  const L = Math.max(1, Math.min(dims.sy, parseInt(layerInput.value, 10) || 1));
  if (mode === "upto") return [0, L];
  if (mode === "single") return [L - 1, L];
  return [0, dims.sy];
}

function onHover(ev) {
  if (!dims || !voxGrid) return;
  const rect = canvas.getBoundingClientRect();
  _ndc.set(((ev.clientX - rect.left) / rect.width) * 2 - 1,
           -((ev.clientY - rect.top) / rect.height) * 2 + 1);
  _ray.setFromCamera(_ndc, camera);
  const hit = ddaPick(_ray.ray.origin, _ray.ray.direction);
  if (!hit) {
    info.hidden = true;
    return;
  }
  const [x, y, z, p] = hit;
  const it = voxPal[p].item;
  const nice = it.replace(/_/g, " ").replace(/^\w/, c => c.toUpperCase());
  info.textContent = `${nice} · x${x} z${z} · vrstva ${y + 1}`;
  info.hidden = false;
}

function ddaPick(ro, rd) {
  const { sx, sy, sz } = dims;
  const [minY, maxY] = visibleYRange();
  // posun na hranici AABB
  let t = 0;
  const inv = [1 / rd.x, 1 / rd.y, 1 / rd.z];
  const o = [ro.x, ro.y, ro.z], dmax = [sx, sy, sz];
  let tmin = 0, tmax = Infinity;
  for (let a = 0; a < 3; a++) {
    const t1 = (0 - o[a]) * inv[a], t2 = (dmax[a] - o[a]) * inv[a];
    tmin = Math.max(tmin, Math.min(t1, t2));
    tmax = Math.min(tmax, Math.max(t1, t2));
  }
  if (tmax < tmin) return null;
  t = Math.max(tmin + 1e-4, 0);
  let x = Math.floor(o[0] + rd.x * t), y = Math.floor(o[1] + rd.y * t), z = Math.floor(o[2] + rd.z * t);
  const step = [Math.sign(rd.x), Math.sign(rd.y), Math.sign(rd.z)];
  const tDelta = [Math.abs(inv[0]), Math.abs(inv[1]), Math.abs(inv[2])];
  const tSide = [
    rd.x !== 0 ? ((step[0] > 0 ? x + 1 - (o[0] + rd.x * t) : (o[0] + rd.x * t) - x) * tDelta[0]) : Infinity,
    rd.y !== 0 ? ((step[1] > 0 ? y + 1 - (o[1] + rd.y * t) : (o[1] + rd.y * t) - y) * tDelta[1]) : Infinity,
    rd.z !== 0 ? ((step[2] > 0 ? z + 1 - (o[2] + rd.z * t) : (o[2] + rd.z * t) - z) * tDelta[2]) : Infinity,
  ];
  for (let steps = 0; steps < 2048; steps++) {
    if (x < 0 || y < 0 || z < 0 || x >= sx || y >= sy || z >= sz) return null;
    if (y >= minY && y < maxY) {
      const p = voxGrid[(y * sz + z) * sx + x];
      if (p) return [x, y, z, p];
    }
    const m = Math.min(tSide[0], tSide[1], tSide[2]);
    if (m === tSide[0]) { x += step[0]; tSide[0] += tDelta[0]; }
    else if (m === tSide[1]) { y += step[1]; tSide[1] += tDelta[1]; }
    else { z += step[2]; tSide[2] += tDelta[2]; }
  }
  return null;
}

// ---------------------------------------------------------------- kamera + vrstvy

function fit(iso = true) {
  if (!dims) return;
  const c = new THREE.Vector3(dims.sx / 2, dims.sy / 2, dims.sz / 2);
  const m = Math.max(dims.sx, dims.sy, dims.sz);
  controls.target.copy(c);
  if (iso) {
    camera.position.set(c.x + m * 1.15, c.y + m * 0.85 + 2, c.z + m * 1.15);
  } else {
    camera.position.set(c.x, c.y + m * 1.7 + 4, c.z + 0.001);
  }
  camera.far = m * 12 + 200;
  camera.updateProjectionMatrix();
  controls.update();
}

function applyLayers() {
  if (!dims) return;
  const mode = modeSel.value;
  const L = Math.max(1, Math.min(dims.sy, parseInt(layerInput.value, 10) || 1));
  layerInput.disabled = mode === "all";
  layerLabel.textContent = mode === "all" ? `${dims.sy} vrstev` : `vrstva ${L} / ${dims.sy}`;
  if (mode === "all") {
    capPlane.constant = 1e9;
    floorPlane.constant = 1e9;
  } else if (mode === "upto") {
    capPlane.constant = L;
    floorPlane.constant = 1e9;
  } else {
    capPlane.constant = L;
    floorPlane.constant = -(L - 1);
  }
}

function show(v, name) {
  schemName = name || "schematik";
  card.hidden = false;
  if (!ensureRenderer()) {
    showNote("WebGL není v tomhle prohlížeči dostupné.");
    return;
  }
  canvas.hidden = false;
  note.hidden = true;
  info.hidden = true;
  clearMeshes();
  dims = { sx: v.sx, sy: v.sy, sz: v.sz };
  voxGrid = decode(v);
  voxPal = v.palette;
  buildMeshes(v, voxGrid);
  layerInput.max = String(dims.sy);
  layerInput.value = String(dims.sy);
  modeSel.value = "all";
  applyLayers();
  resize();
  fit(true);
}

function showNote(msg) {
  card.hidden = false;
  canvas.hidden = true;
  info.hidden = true;
  note.textContent = msg;
  note.hidden = false;
}

function hide() {
  card.hidden = true;
}

modeSel.addEventListener("change", applyLayers);
layerInput.addEventListener("input", applyLayers);
document.getElementById("v-iso").addEventListener("click", () => fit(true));
document.getElementById("v-top").addEventListener("click", () => fit(false));
document.getElementById("v-png").addEventListener("click", () => {
  if (!renderer) return;
  renderer.render(scene, camera);
  const a = document.createElement("a");
  a.href = renderer.domElement.toDataURL("image/png");
  a.download = schemName + "-3d.png";
  a.click();
});

window.SchemViewer = { show, showNote, hide };
