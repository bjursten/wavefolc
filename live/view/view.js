// The house as a paper model, with the figures from /state. Everything about the house comes from house.json.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const COLORS = ['#e4572e', '#2a78d6', '#2e9d6b', '#a45bd1', '#d99a00'];
const WALL = 1.15, SPEED = 1.5;             // metres, metres per second

const house = await (await fetch('house')).json();
const [W, H] = house.size;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#e8e9e4');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.append(renderer.domElement);

const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.maxPolarAngle = 1.35;
controls.target.set(W / 2, 0, H / 2);
let dirty = true, touched = false;
function resize() {
  camera.aspect = innerWidth / innerHeight;
  renderer.setSize(innerWidth, innerHeight);
  camera.updateProjectionMatrix();
  dirty = true;
  if (touched) return;
  const corners = [0, W].flatMap((x) => [0, H].flatMap((z) => [0, WALL].map((y) => new THREE.Vector3(x, y, z))));
  for (let far = 8; far < 100; far *= 1.03) {       // as near as the whole house allows
    camera.position.set(W / 2 + far * 0.16, far * 0.8, H / 2 + far * 0.58);
    camera.lookAt(controls.target);
    camera.updateMatrixWorld();
    if (corners.every((c) => { const p = c.clone().project(camera); return Math.abs(p.x) < 0.92 && Math.abs(p.y) < 0.84; })) break;
  }
}
controls.addEventListener('start', () => { touched = true; });
controls.addEventListener('change', () => { dirty = true; });
addEventListener('resize', resize);
resize();

scene.add(new THREE.HemisphereLight('#ffffff', '#d8d2c4', 1.9));
const sun = new THREE.DirectionalLight('#fff3df', 1.9);
sun.position.set(W * 0.12, 12, H * 1.5);
sun.target.position.set(W / 2, 0, H / 2);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -W, right: W, top: H * 1.4, bottom: -H * 1.4, near: 1, far: 40 });
sun.shadow.normalBias = 0.03;
sun.shadow.radius = 5;
scene.add(sun, sun.target);

const paint = (color, more) => new THREE.MeshStandardMaterial({ color, roughness: 0.95, ...more });
function box(w, h, d, x, y, z, material, radius = 0) {
  const m = new THREE.Mesh(radius ? new RoundedBoxGeometry(w, h, d, 3, Math.min(radius, w / 2.1, h / 2.1, d / 2.1)) : new THREE.BoxGeometry(w, h, d), material);
  m.position.set(x, y + h / 2, z);
  m.castShadow = m.receiveShadow = true;
  scene.add(m);
  return m;
}

// the house
const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ opacity: 0.13 }));
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.2;
ground.receiveShadow = true;
scene.add(ground);
box(W + 0.24, 0.2, H + 0.24, W / 2, -0.2, H / 2, paint('#f6f4ee'));
Object.values(house.rooms).forEach(({ box: [x0, z0, x1, z1] }, i) => box(x1 - x0, 0.02, z1 - z0, (x0 + x1) / 2, 0, (z0 + z1) / 2, paint(['#e6d9c3', '#dfe0d8', '#ebe2d2'][i % 3])));
const white = paint('#fbfaf6'), cut = paint('#a9aca4');
for (const [x0, z0, x1, z1] of house.walls) {
  const w = Math.abs(x1 - x0) + 0.12, d = Math.abs(z1 - z0) + 0.12;
  box(w, WALL, d, (x0 + x1) / 2, 0, (z0 + z1) / 2, white);
  box(w, 0.012, d, (x0 + x1) / 2, WALL, (z0 + z1) / 2, cut).castShadow = false;
}
for (const f of house.furniture ?? []) {
  const [x, z] = f.at, [w, h, d] = f.size;
  box(w, h, d, x, f.y ?? 0, z, paint(f.color), 0.05);
  if (f.back) box(0.2, f.back[1], d, x + f.back[0], h - 0.05, z, paint(f.color), 0.05);
}

// the router, and a line to each device that is brighter the more its link varies
const line = {};
if (house.router) {
  const [x, z] = house.router;
  box(0.34, 0.07, 0.24, x, WALL, z, paint('#2c3236'), 0.03);
  const at = new THREE.Vector3(x, WALL + 0.06, z);
  for (const [name, [dx, dz]] of Object.entries(house.devices ?? {})) {
    const to = new THREE.Vector3(dx, 0.95, dz);
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, at.distanceTo(to), 6), new THREE.MeshBasicMaterial({ color: '#2a78d6', transparent: true, opacity: 0.1, depthWrite: false }));
    tube.position.lerpVectors(at, to, 0.5);
    tube.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), to.clone().sub(at).normalize());
    scene.add(tube);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), new THREE.MeshBasicMaterial({ color: '#2a78d6' }));
    dot.position.copy(to);
    scene.add(dot);
    line[name] = { tube, want: 0.1 };
  }
}

// ways through the doors
const inside = ([x, z]) => Object.keys(house.rooms).find((r) => { const [a, b, c, d] = house.rooms[r].box; return x >= a && x <= c && z >= b && z <= d; });
const apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
function route(from, to) {
  const goal = inside(to), open = [{ d: 0, room: inside(from) ?? goal, way: [from] }], seen = {};
  let best = { d: Infinity, way: [from, to] };
  while (open.length) {
    open.sort((a, b) => b.d - a.d);
    const { d, room, way } = open.pop(), here = way.at(-1);
    if (d >= best.d || seen[room + here] <= d) continue;
    seen[room + here] = d;
    if (room === goal && d + apart(here, to) < best.d) best = { d: d + apart(here, to), way: [...way, to] };
    for (const [a, b, x, z] of house.doors) {
      if (room === a || room === b) open.push({ d: d + apart(here, [x, z]), room: room === a ? b : a, way: [...way, [x, z]] });
    }
  }
  return best.way.slice(1);
}

// people
const ringShape = new THREE.RingGeometry(0.9, 1, 48).rotateX(-Math.PI / 2);
const flat = (color, opacity, more) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false, side: THREE.DoubleSide, ...more });
class Figure {
  constructor(color, at) {
    const skin = paint(color, { roughness: 0.6, transparent: true, opacity: 0 });
    this.body = new THREE.Group();
    const trunk = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.85, 6, 20), skin), head = new THREE.Mesh(new THREE.SphereGeometry(0.16, 24, 16), skin);
    trunk.position.y = 0.66;
    head.position.y = 1.5;
    trunk.castShadow = head.castShadow = true;
    this.body.add(trunk, head);
    this.waves = [0, 1, 2].map(() => new THREE.Mesh(ringShape, flat(color, 0)));
    this.all = [this.body, ...this.waves];
    scene.add(...this.all);
    Object.assign(this, { color, skin, trunk, head, at: [...at], way: [], goal: null, low: 0, power: 0, gone: false, phase: 0 });
  }

  aim(f) {
    const room = house.rooms[f.room], goal = !f.moving && room.seat ? room.seat : room.stand;
    this.moving = f.moving;
    this.seated = goal === room.seat;
    if (this.goal !== goal) {
      this.goal = goal;
      this.way = route(this.at, goal);
    }
  }

  step(dt) {
    let left = dt * Math.max(SPEED, this.way.reduce(([s, p], q) => [s + apart(p, q), q], [0, this.at])[0] / 2.5);
    while (this.way.length && left > 0) {
      const d = apart(this.at, this.way[0]);
      if (d <= left) this.at = [...this.way.shift()];
      else this.at = this.at.map((v, i) => v + (this.way[0][i] - v) * left / d);
      left -= d;
    }
    const toward = (v, goal, speed) => v + Math.sign(goal - v) * Math.min(Math.abs(goal - v), dt * speed);
    const active = !this.gone && (this.moving || this.way.length > 0);
    this.skin.opacity = toward(this.skin.opacity, this.gone ? 0 : 1, 2);
    this.low = toward(this.low, this.seated && !this.way.length ? 1 : 0, 3);
    this.power = toward(this.power, active ? 1 : 0, 1.5);
    this.phase += dt;
    this.body.position.set(this.at[0], this.low * 0.12 + Math.abs(Math.sin(this.phase * 6)) * 0.045 * this.power, this.at[1]);
    this.trunk.scale.y = 1 - this.low * 0.22;
    this.head.position.y = 1.5 - this.low * 0.27;
    this.waves.forEach((w, i) => {
      const t = (this.phase / 2.4 + i / 3) % 1;
      w.position.set(this.at[0], 0.035, this.at[1]);
      w.scale.setScalar(0.25 + t * 1.25);
      w.material.opacity = 0.75 * this.power * (1 - t) ** 1.5;
    });
    return active || this.way.length || this.power > 0 || (this.low > 0 && this.low < 1) || this.skin.opacity < 1;
  }

  remove() {
    scene.remove(...this.all);
  }
}

const figures = new Map(), truth = [];
async function ask() {
  try {
    const state = await (await fetch('state')).json();
    const now = new Set(state.figures.map((f) => f.id));
    for (const f of state.figures) {
      if (!figures.has(f.id)) {
        const taken = [...figures.values()].map((g) => g.color);
        figures.set(f.id, new Figure(COLORS.find((c) => !taken.includes(c)) ?? COLORS[0], house.rooms[f.room].stand));
      }
      figures.get(f.id).aim(f);
    }
    for (const [id, f] of figures) f.gone = !now.has(id);
    for (const [name, value] of Object.entries(state.links ?? {})) if (line[name]) line[name].want = 0.12 + 0.8 * Math.min(1, Math.max(0, value - 0.03) / 0.1);
    document.getElementById('note').hidden = !state.truth;
    (state.truth ?? []).forEach((p, i) => {
      if (!truth[i]) {
        truth[i] = { mesh: new THREE.Mesh(ringShape, flat('#16191b', 0.9, { depthTest: false })), at: [p.x, p.z] };
        truth[i].mesh.scale.setScalar(0.3);
        scene.add(truth[i].mesh);
      }
      truth[i].want = [p.x, p.z];
    });
  } catch { /* the server is away for a moment */ }
  dirty = true;
  setTimeout(ask, 500);
}
ask();

let before = performance.now();
renderer.setAnimationLoop((now) => {
  if (now - before < 30) return;            // about 30 pictures per second is enough, and none when nothing happens
  const dt = Math.min(0.2, (now - before) / 1000);
  before = now;
  controls.update();
  for (const [id, f] of figures) {
    if (f.step(dt)) dirty = true;
    if (f.gone && f.skin.opacity <= 0) {
      f.remove();
      figures.delete(id);
    }
  }
  for (const t of truth) {
    if (apart(t.at, t.want) > 0.01) dirty = true;
    t.at = t.at.map((v, i) => v + (t.want[i] - v) * Math.min(1, dt * 3));
    t.mesh.position.set(t.at[0], 0.05, t.at[1]);
  }
  for (const l of Object.values(line)) l.tube.material.opacity += (l.want - l.tube.material.opacity) * Math.min(1, dt * 4);
  if (dirty) renderer.render(scene, camera);
  dirty = false;
});
