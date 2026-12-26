/**
 * Deterministic Three.js + 2D-canvas hybrid studio driver.
 * Exposes window.STUDIO.load(plan, width, height) and window.STUDIO.renderFrame(t).
 * Zero eval, zero innerHTML, zero untrusted code execution.
 */
import * as THREE from '../vendor/three.module.min.js';
import { createCharacterRig, applyCharacterPose } from './characters.js';
import { buildEnvironment, buildLighting } from './environments.js';
import { createProp } from './props.js';
import { drawCaptions } from './captions.js';
import { setup3DStyleExtras, update3DStyleExtras } from '../styles/styles3d.js';
import { renderStickmanFrame } from '../styles/stickman.js';
import { render2DStyleFrame } from '../styles/styles2d.js';

const TWO_D_STYLES = new Set(['whiteboard', 'paint', 'deadpan', 'puzzle', 'editorial', 'stickman', 'stickman-pop', 'stickman-retro']);

const state = {
  plan: null,
  width: 720,
  height: 1280,
  renderer: null,
  glCanvas: null,
  overlayCanvas: null,
  overlayCtx: null,
  compCanvas: null,
  compCtx: null,
  activeShotIdx: -1,
  scene: null,
  camera: null,
  actors: {},
  props: [],
  styleExtras: null,
  shotStarts: [],
  totalDuration: 0,
  usingWebGL: false,
  webglRendererName: 'none',
};

function easeInOut(t) {
  const x = Math.max(0, Math.min(1, t));
  return x * x * (3 - 2 * x);
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function initRenderer(width, height) {
  state.width = width;
  state.height = height;

  state.glCanvas = document.getElementById('gl');
  state.glCanvas.width = width;
  state.glCanvas.height = height;

  state.overlayCanvas = document.getElementById('overlay');
  state.overlayCanvas.width = width;
  state.overlayCanvas.height = height;
  state.overlayCtx = state.overlayCanvas.getContext('2d');

  state.compCanvas = document.getElementById('composite');
  state.compCanvas.width = width;
  state.compCanvas.height = height;
  state.compCtx = state.compCanvas.getContext('2d');

  if (!state.renderer) {
    state.renderer = new THREE.WebGLRenderer({
      canvas: state.glCanvas,
      antialias: width >= 1080,
      alpha: false,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    state.renderer.shadowMap.enabled = true;
    state.renderer.shadowMap.type = width >= 1080 ? THREE.PCFSoftShadowMap : THREE.PCFShadowMap;
    state.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    state.renderer.toneMappingExposure = 1.08;
    state.renderer.outputColorSpace = THREE.SRGBColorSpace;
    const gl = state.renderer.getContext();
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    state.usingWebGL = true;
    state.webglRendererName = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  }
  state.renderer.setSize(width, height, false);
  state.renderer.setPixelRatio(1);
}

function buildShotScene(shot) {
  if (state.scene) {
    state.scene.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (m.map) m.map.dispose();
          if (m.emissiveMap) m.emissiveMap.dispose();
          m.dispose();
        }
      }
    });
  }

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(shot.fov || 42, state.width / state.height, 0.1, 100);
  camera.position.set(...(shot.camera_pos || [0, 2.2, 5.5]));
  camera.lookAt(...(shot.camera_target || [0, 1.3, 0]));

  const style = state.plan.style;
  buildLighting(scene, shot.lighting || 'day', Boolean(shot.pc_power));
  if (state.width < 1080) scene.traverse(o => { if (o.isLight && o.shadow) o.shadow.mapSize.set(512, 512); });

  const env = buildEnvironment(shot.location || 'room');
  scene.add(env);

  // Place deterministic props
  const props = [];
  for (const pSpec of shot.props || []) {
    const pMesh = createProp(pSpec);
    pMesh.position.set(...(pSpec.position || [0, 0, 0]));
    pMesh.rotation.y = pSpec.rotation_y || 0;
    const sc = pSpec.scale || 1;
    pMesh.scale.set(sc, sc, sc);
    pMesh.userData.spec = pSpec;
    scene.add(pMesh);
    props.push(pMesh);
  }

  // Place consistent articulated character rigs
  const actors = {};
  const charDefs = state.plan.characters || {};
  for (const aSpec of shot.actors || []) {
    const def = charDefs[aSpec.id];
    if (!def) continue;
    const rig = createCharacterRig(def);
    rig.root.position.set(...(aSpec.position || [0, 0, 0]));
    rig.root.rotation.y = aSpec.rotation_y || 0;
    if (aSpec.holding) {
      const held = createProp({ type: aSpec.holding, state: 'glow' });
      held.scale.set(0.68, 0.68, 0.68);
      rig.rightArm.socket.add(held);
      rig.heldMesh = held;
      rig.heldType = aSpec.holding;
    }
    scene.add(rig.root);
    actors[aSpec.id] = { rig, spec: aSpec };
  }

  // Style-specific 3D stage architecture (distinct geometry per skill!)
  const styleExtras = setup3DStyleExtras(style, scene, shot);

  state.scene = scene;
  state.camera = camera;
  state.actors = actors;
  state.props = props;
  state.styleExtras = styleExtras;
}

function findShotAt(t) {
  const clamped = Math.max(0, Math.min(state.totalDuration - 0.0001, t));
  for (let i = 0; i < state.plan.shots.length; i++) {
    const start = state.shotStarts[i];
    const end = start + state.plan.shots[i].duration;
    if (clamped >= start && clamped < end) {
      return { idx: i, shot: state.plan.shots[i], localT: clamped - start };
    }
  }
  const last = state.plan.shots.length - 1;
  return { idx: last, shot: state.plan.shots[last], localT: state.plan.shots[last].duration };
}

function renderFrame(t) {
  const { idx, shot, localT } = findShotAt(t);
  const progress = Math.max(0, Math.min(1, localT / Math.max(0.001, shot.duration)));
  const e = easeInOut(progress);
  const style = state.plan.style;
  const ctx = state.compCtx;
  const octx = state.overlayCtx;
  ctx.clearRect(0, 0, state.width, state.height);
  octx.clearRect(0, 0, state.width, state.height);

  if (TWO_D_STYLES.has(style)) {
    const draw = style.startsWith('stickman') ? renderStickmanFrame : render2DStyleFrame;
    draw(ctx, state.width, state.height, style, shot, idx, state.plan.shots.length, localT, t, progress);
    drawCaptions(ctx, state.width, state.height, shot, t, localT, style);
    return { shotIdx: idx, mode: '2d-canvas' };
  }

  if (idx !== state.activeShotIdx) {
    buildShotScene(shot);
    state.activeShotIdx = idx;
  }

  // Camera motion (motivated cuts, smooth hold or ease)
  const cp0 = shot.camera_pos || [0, 2.2, 5.5];
  const cp1 = shot.camera_end_pos || cp0;
  const ct0 = shot.camera_target || [0, 1.3, 0];
  const ct1 = shot.camera_end_target || ct0;
  const camEase = ['hold','static'].includes(shot.camera_move) ? 0 : easeInOut(Math.min(1, progress / 0.92));
  state.camera.position.set(lerp(cp0[0], cp1[0], camEase), lerp(cp0[1], cp1[1], camEase), lerp(cp0[2], cp1[2], camEase));
  state.camera.lookAt(lerp(ct0[0], ct1[0], camEase), lerp(ct0[1], ct1[1], camEase), lerp(ct0[2], ct1[2], camEase));

  // Animate hinged doors smoothly
  const doorOpen = lerp(shot.door_open || 0, shot.door_end_open ?? shot.door_open ?? 0, easeInOut(Math.min(1, Math.max(0, (progress - 0.15) / 0.72))));
  for (const pMesh of state.props) {
    if (pMesh.userData.hinge) {
      pMesh.userData.hinge.rotation.y = doorOpen * -1.45;
    }
    const spec = pMesh.userData.spec;
    if (spec.end_position) {
      pMesh.position.set(
        lerp(spec.position[0], spec.end_position[0], e),
        lerp(spec.position[1], spec.end_position[1], e),
        lerp(spec.position[2], spec.end_position[2], e),
      );
    }
    for (const anim of pMesh.userData.animators || []) {
      anim(t, localT, progress);
    }
  }

  // Animate articulated characters with pose switching, fatigue, and facial acting
  for (const entry of Object.values(state.actors)) {
    const { rig, spec } = entry;
    const p0 = spec.position || [0, 0, 0];
    const p1 = spec.end_position || p0;
    const moveT = easeInOut(Math.min(1, progress / 0.85));
    rig.root.position.set(lerp(p0[0], p1[0], moveT), lerp(p0[1], p1[1], moveT), lerp(p0[2], p1[2], moveT));
    rig.root.rotation.y = lerp(spec.rotation_y || 0, spec.end_rotation_y ?? spec.rotation_y ?? 0, moveT);

    // Switch to end_pose / end_expression midway for clear beat acting!
    const actSwitch = progress >= 0.48;
    const curPose = actSwitch ? (spec.end_pose || spec.pose) : spec.pose;
    const curExpr = actSwitch ? (spec.end_expression || spec.expression) : spec.expression;
    const { blink, mouthOpen } = applyCharacterPose(rig, curPose, localT, t, spec.fatigue || 0, Boolean(spec.speaking));
    rig.setFace(curExpr, spec.fatigue || 0, blink, mouthOpen);
  }

  update3DStyleExtras(style, state.styleExtras, shot, t, localT, progress);

  state.renderer.render(state.scene, state.camera);
  ctx.drawImage(state.glCanvas, 0, 0);

  // Subtle noir vignette & film border
  if (style === 'noir') {
    const v = ctx.createRadialGradient(state.width / 2, state.height / 2, state.width * 0.25, state.width / 2, state.height / 2, state.height * 0.65);
    v.addColorStop(0, 'rgba(0,0,0,0)');
    v.addColorStop(1, 'rgba(0,0,0,0.52)');
    ctx.fillStyle = v;
    ctx.fillRect(0, 0, state.width, state.height);
  }

  drawCaptions(ctx, state.width, state.height, shot, t, localT, style);

  // Minimal fade-in on very first 0.25s only if explicitly requested
  if (shot.transition === 'fade_in' && localT < 0.35) {
    ctx.fillStyle = `rgba(0,0,0,${1 - localT / 0.35})`;
    ctx.fillRect(0, 0, state.width, state.height);
  }

  return { shotIdx: idx, mode: 'webgl2' };
}

window.STUDIO = {
  load(plan, width = 720, height = 1280) {
    state.plan = plan;
    state.activeShotIdx = -1;
    state.shotStarts = [];
    let acc = 0;
    for (const s of plan.shots) {
      state.shotStarts.push(acc);
      acc += s.duration;
    }
    state.totalDuration = acc;
    if (!TWO_D_STYLES.has(plan.style)) {
      initRenderer(width, height);
    } else {
      state.width = width;
      state.height = height;
      state.overlayCanvas = document.getElementById('overlay');
      state.overlayCanvas.width = width;
      state.overlayCanvas.height = height;
      state.overlayCtx = state.overlayCanvas.getContext('2d');
      state.compCanvas = document.getElementById('composite');
      state.compCanvas.width = width;
      state.compCanvas.height = height;
      state.compCtx = state.compCanvas.getContext('2d');
    }
    return {
      ok: true,
      style: plan.style,
      mode: TWO_D_STYLES.has(plan.style) ? '2d-canvas' : 'webgl2',
      renderer: state.webglRendererName,
      totalDuration: acc,
      shots: plan.shots.length,
    };
  },
  renderFrame(t) {
    return renderFrame(t);
  },
  getDataURL(format = 'image/jpeg', quality = 0.92) {
    return state.compCanvas.toDataURL(format, quality);
  },
  info() {
    return {
      usingWebGL: state.usingWebGL,
      renderer: state.webglRendererName,
      totalDuration: state.totalDuration,
    };
  },
};
