// 3D voxel náhled schematiku (three.js). Vystavuje window.SchemViewer.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

// barvy palety chceme 1:1 (flat voxely, žádné textury/světla)
THREE.ColorManagement.enabled = false;

const card = document.getElementById("viewer-card");
const wrap = document.getElementById("viewer-wrap");
const canvas = document.getElementById("viewer-canvas");
const note = document.getElementById("v-note");
const modeSel = document.getElementById("v-mode");
const layerInput = document.getElementById("v-layer");
const layerLabel = document.getElementById("v-layer-label");

let renderer = null, scene = null, camera = null, controls = null;
let meshes = [], helper = null, dims = null, schemName = "schematik";

const capPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e9); // drží y <= c
const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 1e9); // drží y >= -c

const FACES = [
  { d: [0, 1, 0],  c: [[0, 1, 1], [1, 1, 1], [1, 1, 0], [0, 1, 0]], s: 1.0 },
  { d: [0, -1, 0], c: [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], s: 0.55 },
  { d: [0, 0, 1],  c: [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], s: 0.8 },
  { d: [0, 0, -1], c: [[1, 0, 0], [0, 0, 0], [0, 1, 0], [1, 1, 0]], s: 0.8 },
  { d: [1, 0, 0],  c: [[1, 0, 1], [1, 0, 0], [1, 1, 0], [1, 1, 1]], s: 0.7 },
  { d: [-1, 0, 0], c: [[0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0]], s: 0.7 },
];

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
    helper.geometry?.dispose?.();
    helper = null;
  }
}

function buildMeshes(v, grid) {
  const { sx, sy, sz } = v;
  const pal = v.palette;
  const n = pal.length;
  const cr = new Float32Array(n), cg = new Float32Array(n), cb = new Float32Array(n);
  const occl = new Uint8Array(n), trans = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const hex = pal[i].color || "#888888";
    cr[i] = parseInt(hex.slice(1, 3), 16) / 255;
    cg[i] = parseInt(hex.slice(3, 5), 16) / 255;
    cb[i] = parseInt(hex.slice(5, 7), 16) / 255;
    trans[i] = pal[i].t ? 1 : 0;
    occl[i] = i > 0 && !pal[i].t ? 1 : 0;
  }
  const at = (x, y, z) =>
    (x < 0 || y < 0 || z < 0 || x >= sx || y >= sy || z >= sz) ? 0 : grid[(y * sz + z) * sx + x];

  const acc = () => ({ pos: [], col: [], idx: [], count: 0 });
  const oAcc = acc(), tAcc = acc();

  let i = 0;
  for (let y = 0; y < sy; y++) {
    for (let z = 0; z < sz; z++) {
      for (let x = 0; x < sx; x++, i++) {
        const p = grid[i];
        if (!p) continue;
        const isT = trans[p];
        const a = isT ? tAcc : oAcc;
        for (const f of FACES) {
          const nb = at(x + f.d[0], y + f.d[1], z + f.d[2]);
          const visible = isT ? (nb === 0 || (nb !== p && !occl[nb])) : !occl[nb];
          if (!visible) continue;
          const r = cr[p] * f.s, g = cg[p] * f.s, b = cb[p] * f.s;
          const base = a.count;
          for (const c of f.c) {
            a.pos.push(x + c[0], y + c[1], z + c[2]);
            a.col.push(r, g, b);
          }
          a.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
          a.count += 4;
        }
      }
    }
  }

  const mk = (a, transparent) => {
    if (!a.count) return;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(a.pos, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(a.col, 3));
    geo.setIndex(a.idx);
    const mat = new THREE.MeshBasicMaterial({
      vertexColors: true,
      side: THREE.DoubleSide,
      clippingPlanes: [capPlane, floorPlane],
      ...(transparent ? { transparent: true, opacity: 0.55, depthWrite: false } : {}),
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
  clearMeshes();
  dims = { sx: v.sx, sy: v.sy, sz: v.sz };
  buildMeshes(v, decode(v));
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
