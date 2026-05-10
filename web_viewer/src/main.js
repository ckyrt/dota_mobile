import './styles.css';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

const GLTF_ROOT = '/gltf/heroes_20';

const state = {
  heroes: [],
  mixer: null,
  actions: [],
  currentScene: null,
  clock: new THREE.Clock(),
};

const els = {
  canvas: document.querySelector('#viewerCanvas'),
  heroSelect: document.querySelector('#heroSelect'),
  animationSelect: document.querySelector('#animationSelect'),
  playButton: document.querySelector('#playButton'),
  pauseButton: document.querySelector('#pauseButton'),
  status: document.querySelector('#status'),
  modelPath: document.querySelector('#modelPath'),
  animationCount: document.querySelector('#animationCount'),
  textureCount: document.querySelector('#textureCount'),
};

const renderer = new THREE.WebGLRenderer({ canvas: els.canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x10151b);

const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 200);
camera.position.set(3.6, 2.4, 4.6);

const controls = new OrbitControls(camera, els.canvas);
controls.target.set(0, 1.0, 0);
controls.enableDamping = true;

scene.add(new THREE.HemisphereLight(0xe8f5ff, 0x26301f, 2.0));

const key = new THREE.DirectionalLight(0xffffff, 2.8);
key.position.set(4, 8, 5);
scene.add(key);

const grid = new THREE.GridHelper(8, 16, 0x41525f, 0x26333c);
scene.add(grid);

const loader = new GLTFLoader();

function resize() {
  const rect = els.canvas.getBoundingClientRect();
  renderer.setSize(rect.width, rect.height, false);
  camera.aspect = rect.width / rect.height;
  camera.updateProjectionMatrix();
}

window.addEventListener('resize', resize);

async function fetchJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

async function loadIndex() {
  const report = await fetchJson(`${GLTF_ROOT}/conversion_report.json`);
  return report.filter((item) => item.status === 'ok').map((item) => item.name).sort();
}

function fillHeroSelect() {
  els.heroSelect.replaceChildren(
    ...state.heroes.map((name) => {
      const option = document.createElement('option');
      option.value = name;
      option.textContent = name;
      return option;
    }),
  );
}

function fillAnimationSelect(animations) {
  els.animationSelect.replaceChildren(
    ...animations.map((clip, index) => {
      const option = document.createElement('option');
      option.value = String(index);
      option.textContent = `${clip.name || `Animation ${index + 1}`} (${clip.duration.toFixed(2)}s)`;
      return option;
    }),
  );
}

function fillAnimationSelectFromGltfJson(gltfJson) {
  const animations = gltfJson.animations || [];
  els.animationSelect.replaceChildren(
    ...animations.map((animation, index) => {
      const option = document.createElement('option');
      option.value = String(index);
      option.textContent = animation.name || `Animation ${index + 1}`;
      return option;
    }),
  );
  els.animationCount.textContent = String(animations.length);
}

function disposeCurrent() {
  if (!state.currentScene) return;
  state.currentScene.traverse((node) => {
    if (node.geometry) node.geometry.dispose();
    if (node.material) {
      const materials = Array.isArray(node.material) ? node.material : [node.material];
      for (const material of materials) material.dispose();
    }
  });
  scene.remove(state.currentScene);
  state.currentScene = null;
  state.mixer = null;
  state.actions = [];
}

function frameObject(object) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const radius = Math.max(size.x, size.y, size.z, 1);
  controls.target.copy(center);
  camera.position.set(center.x + radius * 1.2, center.y + radius * 0.85, center.z + radius * 1.55);
  camera.near = Math.max(radius / 100, 0.01);
  camera.far = radius * 20;
  camera.updateProjectionMatrix();
  controls.update();
}

function playAnimation(index) {
  if (!state.mixer || !state.actions.length) return;
  for (const action of state.actions) action.stop();
  const action = state.actions[index];
  action.reset();
  action.play();
}

function applyWar3MaterialRules(root) {
  root.traverse((node) => {
    if (!node.isMesh) return;

    const materials = Array.isArray(node.material) ? node.material : [node.material];
    for (const material of materials) {
      const filterMode = material.userData?.war3FilterMode;
      const replaceableId = material.userData?.war3ReplaceableId;

      material.side = THREE.FrontSide;
      material.depthWrite = true;
      material.transparent = false;
      material.alphaTest = 0;
      material.blending = THREE.NormalBlending;

      if (filterMode === 1) {
        material.transparent = false;
        material.alphaTest = 0.35;
        material.depthWrite = true;
      } else if (filterMode === 2) {
        material.transparent = true;
        material.blending = THREE.NormalBlending;
        material.depthWrite = false;
      } else if (filterMode === 3 || filterMode === 4 || replaceableId === 2) {
        material.transparent = true;
        material.side = THREE.DoubleSide;
        material.blending = THREE.AdditiveBlending;
        material.depthWrite = false;
        material.color.set(0xffffff);
      } else if (filterMode === 5 || filterMode === 6) {
        material.transparent = true;
        material.blending = THREE.MultiplyBlending;
        material.depthWrite = false;
      }

      material.needsUpdate = true;
    }
  });
}

async function loadHero(name) {
  disposeCurrent();
  els.status.textContent = `Loading ${name}...`;

  const gltfUrl = `${GLTF_ROOT}/${name}/${name}.gltf`;
  const gltfJson = await fetchJson(gltfUrl);
  fillAnimationSelectFromGltfJson(gltfJson);

  let gltf;
  try {
    gltf = await loader.loadAsync(gltfUrl);
  } catch (error) {
    els.status.textContent = `GLTFLoader failed: ${error.message}`;
    throw error;
  }
  state.currentScene = gltf.scene;
  applyWar3MaterialRules(gltf.scene);
  scene.add(gltf.scene);

  state.mixer = new THREE.AnimationMixer(gltf.scene);
  state.actions = gltf.animations.map((clip) => state.mixer.clipAction(clip));
  fillAnimationSelect(gltf.animations);
  playAnimation(0);

  frameObject(gltf.scene);

  els.modelPath.textContent = gltfUrl;
  els.animationCount.textContent = String(gltf.animations.length);
  els.textureCount.textContent = 'BLP pending';
  els.status.textContent = `Loaded ${name} as glTF.`;
}

function animate() {
  resize();
  const delta = state.clock.getDelta();
  if (state.mixer) state.mixer.update(delta);
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(animate);
}

async function main() {
  state.heroes = await loadIndex();
  fillHeroSelect();
  await loadHero(state.heroes[0]);

  els.heroSelect.addEventListener('change', (event) => {
    loadHero(event.target.value).catch((error) => {
      els.status.textContent = error.message;
    });
  });

  els.animationSelect.addEventListener('change', (event) => {
    playAnimation(Number(event.target.value));
  });

  els.playButton.addEventListener('click', () => {
    if (state.mixer) state.mixer.timeScale = 1;
  });

  els.pauseButton.addEventListener('click', () => {
    if (state.mixer) state.mixer.timeScale = 0;
  });

  requestAnimationFrame(animate);
}

main().catch((error) => {
  els.status.textContent = error.message;
});
