/**
 * Reusable 3D environments with grounded architecture, depth, shadows,
 * lighting presets, and clean vertical-camera sightlines.
 */
import * as THREE from '../vendor/three.module.min.js';
import {
  asphaltTexture,
  blueprintGridTexture,
  brickTexture,
  plasterWallTexture,
  tileFloorTexture,
  woodFloorTexture,
} from './materials.js';

function addBox(parent, w, h, d, mat, x, y, z, rx = 0, ry = 0, rz = 0, cast = false) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.rotation.set(rx, ry, rz);
  m.receiveShadow = true;
  m.castShadow = cast;
  parent.add(m);
  return m;
}

export function buildLighting(scene, preset = 'day', pcPower = false) {
  const cfg = {
    day: {
      bg: '#b9d4ee', fog: '#b9d4ee', fogNear: 14, fogFar: 42,
      hemiTop: '#dceeff', hemiBot: '#6e5c4a', hemiInt: 0.72,
      keyColor: '#fff2db', keyInt: 2.05, keyPos: [6, 9, 7],
      rimColor: '#88c2ff', rimInt: 0.55, rimPos: [-6, 5, -6],
    },
    golden: {
      bg: '#f2b880', fog: '#eba975', fogNear: 14, fogFar: 40,
      hemiTop: '#ffd9ad', hemiBot: '#5c4138', hemiInt: 0.75,
      keyColor: '#ffc884', keyInt: 2.35, keyPos: [8, 6, 7],
      rimColor: '#6fa4ff', rimInt: 0.7, rimPos: [-6, 5, -6],
    },
    dusk: {
      bg: '#344162', fog: '#2d3958', fogNear: 10, fogFar: 34,
      hemiTop: '#7f95c4', hemiBot: '#292228', hemiInt: 0.62,
      keyColor: '#ffbf87', keyInt: 1.4, keyPos: [5, 6, 6],
      rimColor: '#6daeff', rimInt: 0.9, rimPos: [-5, 4, -5],
    },
    dawn: {
      bg: '#95b2d4', fog: '#8fa9c9', fogNear: 12, fogFar: 36,
      hemiTop: '#cde0f5', hemiBot: '#5a4e47', hemiInt: 0.85,
      keyColor: '#ffe3bd', keyInt: 1.85, keyPos: [5, 7, 6],
      rimColor: '#a2c6f0', rimInt: 0.6, rimPos: [-4, 4, -5],
    },
    night: {
      bg: '#0c1222', fog: '#0d1324', fogNear: 8, fogFar: 28,
      hemiTop: '#2f456e', hemiBot: '#121520', hemiInt: 0.55,
      keyColor: '#8eb2ff', keyInt: 0.85, keyPos: [4, 7, 5],
      rimColor: '#48e0ff', rimInt: 0.95, rimPos: [-3, 3.5, -4],
    },
    neon_pc: {
      bg: '#111829', fog: '#111829', fogNear: 9, fogFar: 30,
      hemiTop: '#4c6fa8', hemiBot: '#1c1f2e', hemiInt: 0.72,
      keyColor: '#a9d0ff', keyInt: 1.25, keyPos: [4, 6.5, 5.5],
      rimColor: '#9088ff', rimInt: 0.45, rimPos: [-5, 4.5, -4],
    },
    noir: {
      bg: '#0c0f15', fog: '#0b0e14', fogNear: 7, fogFar: 22,
      hemiTop: '#2c3747', hemiBot: '#0f1014', hemiInt: 0.35,
      keyColor: '#ffca85', keyInt: 2.2, keyPos: [4.5, 6.5, 4.5],
      rimColor: '#5c7ea8', rimInt: 0.75, rimPos: [-5, 4, -4],
    },
    studio: {
      bg: '#162432', fog: '#162432', fogNear: 12, fogFar: 34,
      hemiTop: '#c2e4f5', hemiBot: '#293742', hemiInt: 0.8,
      keyColor: '#ffffff', keyInt: 2.0, keyPos: [5, 8, 6],
      rimColor: '#3edec7', rimInt: 0.85, rimPos: [-5, 4, -5],
    },
    clinic: {
      bg: '#d4e2ea', fog: '#d4e2ea', fogNear: 12, fogFar: 34,
      hemiTop: '#ffffff', hemiBot: '#8b9aa6', hemiInt: 0.9,
      keyColor: '#eef8ff', keyInt: 1.8, keyPos: [5, 8, 6],
      rimColor: '#5ecbff', rimInt: 0.6, rimPos: [-5, 4, -4],
    },
  }[preset] || {
    bg: '#b9d4ee', fog: '#b9d4ee', fogNear: 14, fogFar: 42,
    hemiTop: '#dceeff', hemiBot: '#6e5c4a', hemiInt: 0.75,
    keyColor: '#fff2db', keyInt: 1.9, keyPos: [6, 9, 7],
    rimColor: '#88c2ff', rimInt: 0.5, rimPos: [-6, 5, -6],
  };

  scene.background = new THREE.Color(cfg.bg);
  scene.fog = new THREE.Fog(cfg.fog, cfg.fogNear, cfg.fogFar);

  const hemi = new THREE.HemisphereLight(cfg.hemiTop, cfg.hemiBot, cfg.hemiInt);
  scene.add(hemi);

  const key = new THREE.DirectionalLight(cfg.keyColor, cfg.keyInt);
  key.position.set(...cfg.keyPos);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 28;
  key.shadow.camera.left = -8;
  key.shadow.camera.right = 8;
  key.shadow.camera.top = 8;
  key.shadow.camera.bottom = -8;
  key.shadow.bias = -0.0008;
  scene.add(key);

  const rim = new THREE.DirectionalLight(cfg.rimColor, cfg.rimInt);
  rim.position.set(...cfg.rimPos);
  scene.add(rim);

  // Authentic cyan PC screen bounce light on Daniel's face!
  if (pcPower) {
    const pcGlow = new THREE.PointLight('#64dcff', preset === 'night' ? 1.55 : 1.25, 5.5, 1.7);
    pcGlow.position.set(0.0, 1.48, -1.25);
    scene.add(pcGlow);
  }
}

export function buildEnvironment(location) {
  const g = new THREE.Group();
  g.name = `env_${location}`;

  switch (location) {
    case 'town_plaza':
    case 'street': {
      // Road / plaza ground
      const groundMat = new THREE.MeshStandardMaterial({ map: asphaltTexture(5, 5), roughness: 0.92 });
      const plaza = new THREE.Mesh(new THREE.PlaneGeometry(36, 36), groundMat);
      plaza.rotation.x = -Math.PI / 2;
      plaza.receiveShadow = true;
      g.add(plaza);

      // Raised stone sidewalk
      const walkMat = new THREE.MeshStandardMaterial({ map: tileFloorTexture('#cbc4b7', '#bdb4a4', 6, 3), roughness: 0.85 });
      addBox(g, 20, 0.12, 6.5, walkMat, 0, -0.05, -2.5);

      // Blocky town buildings in background for genuine depth & skyline
      const bSpecs = [
        [-4.8, 3.6, -4.6, 3.2, 7.2, 3.0, '#9d5d4b'],
        [-1.3, 2.7, -5.2, 3.5, 5.4, 2.8, '#536d8a'],
        [2.6, 3.2, -5.0, 3.6, 6.4, 3.0, '#c69e6b'],
        [6.1, 2.9, -4.8, 3.2, 5.8, 2.8, '#5d7a6e'],
      ];
      for (const [bx, by, bz, bw, bh, bd, col] of bSpecs) {
        const bMat = new THREE.MeshStandardMaterial({ map: brickTexture(col, '#d4cab8', 2, 3), roughness: 0.86 });
        addBox(g, bw, bh, bd, bMat, bx, by, bz, 0, 0, 0, true);
        // Glowing warm shop/apartment windows
        const winMat = new THREE.MeshStandardMaterial({ color: '#ffd996', emissive: '#ffbd5c', emissiveIntensity: 0.55, roughness: 0.2 });
        for (let wy = 1.6; wy < bh - 0.8; wy += 1.55) {
          for (const wx of [-bw * 0.26, bw * 0.26]) {
            addBox(g, 0.65, 0.85, 0.08, winMat, bx + wx, wy, bz + bd / 2 + 0.02);
          }
        }
      }
      // Subtle curb line
      addBox(g, 20, 0.14, 0.18, new THREE.MeshStandardMaterial({ color: '#e5dfd2', roughness: 0.85 }), 0, 0.01, 0.72);
      break;
    }

    case 'shop': {
      // Checkered retail floor + warm accent wall + display shelves
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.MeshStandardMaterial({ map: tileFloorTexture('#ded7ca', '#c7beae', 5, 5), roughness: 0.72 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);

      const wallMat = new THREE.MeshStandardMaterial({ map: plasterWallTexture('#33455c', '#2c3d52', 2, 1), roughness: 0.85 });
      addBox(g, 11, 4.6, 0.25, wallMat, 0, 2.3, -2.8);
      addBox(g, 0.25, 4.6, 9, wallMat, -4.4, 2.3, 0.6);
      addBox(g, 0.25, 4.6, 9, wallMat, 4.4, 2.3, 0.6);

      // Trim baseboard
      const trimMat = new THREE.MeshStandardMaterial({ color: '#d9a441', roughness: 0.5, metalness: 0.3 });
      addBox(g, 10.6, 0.16, 0.3, trimMat, 0, 0.08, -2.76);

      // Glowing back shelves filled with tiny sleep bottles (tells the town's rule visually!)
      const shelfMat = new THREE.MeshStandardMaterial({ color: '#262d38', roughness: 0.55 });
      const bottleMat = new THREE.MeshStandardMaterial({ color: '#5ecbff', emissive: '#2ea8ff', emissiveIntensity: 1.05, transparent: true, opacity: 0.88 });
      for (const sy of [1.4, 2.15, 2.9]) {
        addBox(g, 5.2, 0.08, 0.42, shelfMat, 0, sy, -2.52);
        for (let bx = -2.1; bx <= 2.1; bx += 0.6) {
          const b = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.28, 12), bottleMat);
          b.position.set(bx, sy + 0.18, -2.48);
          g.add(b);
        }
      }
      break;
    }

    case 'bedroom':
    case 'room': {
      // Cozy hardwood floor + plaster walls + window showing sky/night
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.MeshStandardMaterial({ map: woodFloorTexture('#8a5f3e', 8, 3, 3), roughness: 0.72 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);

      const wallMat = new THREE.MeshStandardMaterial({ map: plasterWallTexture('#364458', null, 2, 1), roughness: 0.9 });
      addBox(g, 9.5, 4.4, 0.25, wallMat, 0, 2.2, -2.4);
      addBox(g, 0.25, 4.4, 9.0, wallMat, -3.8, 2.2, 0.8);
      addBox(g, 0.25, 4.4, 9.0, wallMat, 3.8, 2.2, 0.8);

      // Baseboards
      const baseMat = new THREE.MeshStandardMaterial({ color: '#212733', roughness: 0.75 });
      addBox(g, 9.4, 0.15, 0.3, baseMat, 0, 0.075, -2.36);

      // Rug underneath desk chair
      const rug = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.02, 2.1), new THREE.MeshStandardMaterial({ color: '#454e63', roughness: 0.95 }));
      rug.position.set(0, 0.01, -0.8);
      rug.receiveShadow = true;
      g.add(rug);

      // Bedroom wall poster + shelf
      const poster = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.35, 0.04), new THREE.MeshStandardMaterial({ color: '#263852', roughness: 0.6 }));
      poster.position.set(-1.95, 2.2, -2.26);
      g.add(poster);
      const posterArt = new THREE.Mesh(new THREE.PlaneGeometry(0.96, 1.2), new THREE.MeshStandardMaterial({ color: '#ff7b54', emissive: '#e04f4d', emissiveIntensity: 0.18 }));
      posterArt.position.set(-1.95, 2.2, -2.235);
      g.add(posterArt);

      // Night window on left wall
      const winFrame = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.5, 1.6), new THREE.MeshStandardMaterial({ color: '#222630', roughness: 0.6 }));
      winFrame.position.set(-3.66, 2.15, -0.9);
      g.add(winFrame);
      const winGlass = new THREE.Mesh(new THREE.PlaneGeometry(1.42, 1.32), new THREE.MeshStandardMaterial({ color: '#1b3159', emissive: '#284a82', emissiveIntensity: 0.7 }));
      winGlass.rotation.y = Math.PI / 2;
      winGlass.position.set(-3.59, 2.15, -0.9);
      g.add(winGlass);
      break;
    }

    case 'dorm': {
      // Shared college dorm with warm wood floor, cream/slate walls, roommate zone
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.MeshStandardMaterial({ map: woodFloorTexture('#9c704c', 8, 3, 3), roughness: 0.75 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);

      const wallMat = new THREE.MeshStandardMaterial({ map: plasterWallTexture('#cfc9bd', null, 2, 1), roughness: 0.88 });
      // Back wall built in two segments flanking door opening at x=-0.5..0.5 if needed, or clean backdrop
      addBox(g, 9.6, 4.4, 0.25, wallMat, 0, 2.2, -2.35);
      addBox(g, 0.25, 4.4, 8.8, wallMat, -3.8, 2.2, 0.8);
      addBox(g, 0.25, 4.4, 8.8, wallMat, 3.8, 2.2, 0.8);

      // Cozy window behind Leo's bed casting morning dawn light!
      const win = new THREE.Mesh(new THREE.PlaneGeometry(1.55, 1.25), new THREE.MeshStandardMaterial({ color: '#d9ecff', emissive: '#ffe7be', emissiveIntensity: 0.9 }));
      win.position.set(1.55, 2.38, -2.21);
      g.add(win);
      const wfMat = new THREE.MeshStandardMaterial({ color: '#46382f' });
      addBox(g, 1.69, 0.08, 0.08, wfMat, 1.55, 3.02, -2.19);
      addBox(g, 1.69, 0.08, 0.08, wfMat, 1.55, 1.74, -2.19);
      addBox(g, 0.08, 1.36, 0.08, wfMat, 0.74, 2.38, -2.19);
      addBox(g, 0.08, 1.36, 0.08, wfMat, 2.36, 2.38, -2.19);
      addBox(g, 0.04, 1.25, 0.05, wfMat, 1.55, 2.38, -2.20);
      addBox(g, 1.55, 0.04, 0.05, wfMat, 1.55, 2.38, -2.20);

      // Rug between the door & roommate bed
      const rug = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.02, 1.8), new THREE.MeshStandardMaterial({ color: '#708578', roughness: 0.95 }));
      rug.position.set(0.3, 0.01, -0.5);
      rug.receiveShadow = true;
      g.add(rug);
      break;
    }

    case 'school':
    case 'classroom': {
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.MeshStandardMaterial({ map: tileFloorTexture('#d7d6ce', '#c7c6bc', 5, 5), roughness: 0.8 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);
      const wall = new THREE.MeshStandardMaterial({ map: plasterWallTexture('#e5e3d8', null, 2, 1), roughness: 0.88 });
      addBox(g, 11, 4.6, 0.25, wall, 0, 2.3, -2.6);
      // Green chalkboard
      addBox(g, 4.4, 2.0, 0.1, new THREE.MeshStandardMaterial({ color: '#2b5441', roughness: 0.9 }), 0, 2.15, -2.44);
      addBox(g, 4.58, 0.12, 0.16, new THREE.MeshStandardMaterial({ color: '#7b5539' }), 0, 1.15, -2.4);
      break;
    }

    case 'noir_office': {
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.MeshStandardMaterial({ map: woodFloorTexture('#4b382c', 6, 3, 3), roughness: 0.72 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);
      const wall = new THREE.MeshStandardMaterial({ map: plasterWallTexture('#252a35', null, 2, 1), roughness: 0.9 });
      addBox(g, 10, 4.6, 0.25, wall, 0, 2.3, -2.5);
      // Venetian blind light slats on back wall
      const slatMat = new THREE.MeshStandardMaterial({ color: '#f4c27c', emissive: '#ffbe6e', emissiveIntensity: 0.7 });
      for (let y = 1.4; y < 3.2; y += 0.26) {
        addBox(g, 2.0, 0.08, 0.03, slatMat, -1.6, y, -2.35);
      }
      break;
    }

    case 'blueprint_lab':
    case 'map_table': {
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 24), new THREE.MeshStandardMaterial({ map: blueprintGridTexture(), roughness: 0.78 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);
      break;
    }

    case 'studio':
    default: {
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 24), new THREE.MeshStandardMaterial({ map: tileFloorTexture('#243642', '#1c2b36', 6, 6), roughness: 0.72 }));
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      g.add(floor);
      const back = new THREE.Mesh(new THREE.PlaneGeometry(24, 12), new THREE.MeshStandardMaterial({ color: '#182632', roughness: 0.9 }));
      back.position.set(0, 6, -5.5);
      g.add(back);
      break;
    }
  }

  return g;
}
