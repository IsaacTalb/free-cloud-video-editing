/**
 * Detailed reusable 3D prop library. All props are grounded on y=0 in local space
 * and built purely from clean original Three.js geometry (no external downloads).
 */
import * as THREE from '../vendor/three.module.min.js';
import {
  clockTexture,
  contractTexture,
  fabricTexture,
  monitorScreenTexture,
  signTexture,
  woodFloorTexture,
} from './materials.js';

function shadow(mesh) {
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

export function createProp(spec) {
  const g = new THREE.Group();
  const type = spec.type;
  const state = spec.state || 'default';
  const color = spec.color || '#8a99ad';
  const label = spec.label || '';
  g.userData.type = type;
  g.userData.animators = [];

  switch (type) {
    case 'desk': {
      const topMat = new THREE.MeshStandardMaterial({ map: woodFloorTexture('#765238', 4, 1, 1), roughness: 0.62 });
      const legMat = new THREE.MeshStandardMaterial({ color: '#20242c', roughness: 0.42, metalness: 0.55 });
      const top = shadow(new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.08, 0.92), topMat));
      top.position.y = 0.78;
      g.add(top);
      for (const sx of [-0.94, 0.94]) {
        for (const sz of [-0.36, 0.36]) {
          const leg = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.76, 0.07), legMat));
          leg.position.set(sx, 0.38, sz);
          g.add(leg);
        }
      }
      // Subtle desk mat
      const mat = new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.012, 0.46), new THREE.MeshStandardMaterial({ color: '#1b202b', roughness: 0.92 }));
      mat.position.set(-0.02, 0.826, 0.14);
      mat.receiveShadow = true;
      g.add(mat);
      break;
    }

    case 'chair': {
      const seatMat = new THREE.MeshStandardMaterial({ color: '#232936', roughness: 0.75 });
      const trimMat = new THREE.MeshStandardMaterial({ color: '#ff5d47', roughness: 0.5 });
      const metalMat = new THREE.MeshStandardMaterial({ color: '#181b22', metalness: 0.7, roughness: 0.35 });
      const base = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.42, 8), metalMat));
      base.position.y = 0.21;
      g.add(base);
      for (let i = 0; i < 5; i++) {
        const a = (i / 5) * Math.PI * 2;
        const spoke = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.035, 0.32), metalMat));
        spoke.position.set(Math.sin(a) * 0.15, 0.04, Math.cos(a) * 0.15);
        spoke.rotation.y = a;
        g.add(spoke);
      }
      const seat = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.09, 0.54), seatMat));
      seat.position.y = 0.45;
      g.add(seat);
      const back = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.76, 0.09), seatMat));
      back.position.set(0, 0.84, -0.24);
      back.rotation.x = -0.06;
      g.add(back);
      const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.72, 0.10), trimMat);
      stripe.position.set(0, 0.84, -0.245);
      stripe.rotation.x = -0.06;
      g.add(stripe);
      break;
    }

    case 'gaming_pc': {
      const powered = state === 'on';
      const chassisMat = new THREE.MeshStandardMaterial({ color: '#181c24', roughness: 0.38, metalness: 0.55 });
      const body = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.54, 0.52), chassisMat));
      body.position.y = 0.27;
      g.add(body);
      // Tempered glass side panel showing interior glowing fans
      const glass = new THREE.Mesh(
        new THREE.BoxGeometry(0.018, 0.44, 0.42),
        new THREE.MeshStandardMaterial({ color: powered ? '#294868' : '#1e242e', transparent: true, opacity: 0.45, roughness: 0.1, metalness: 0.3 }),
      );
      glass.position.set(-0.142, 0.27, 0);
      g.add(glass);

      const fanMeshes = [];
      const rgbColors = ['#35e8ff', '#a855f7', '#ff5da2'];
      for (let i = 0; i < 3; i++) {
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(0.056, 0.011, 8, 20),
          new THREE.MeshStandardMaterial({
            color: powered ? rgbColors[i] : '#2b303a',
            emissive: powered ? rgbColors[i] : '#000000',
            emissiveIntensity: powered ? 1.5 : 0,
          }),
        );
        ring.position.set(0.0, 0.13 + i * 0.14, 0.266);
        g.add(ring);
        const blade = new THREE.Mesh(new THREE.BoxGeometry(0.088, 0.018, 0.014), new THREE.MeshStandardMaterial({ color: '#e6f3ff' }));
        blade.position.copy(ring.position);
        g.add(blade);
        fanMeshes.push(blade);
      }
      if (powered) {
        const strip = new THREE.Mesh(
          new THREE.BoxGeometry(0.022, 0.48, 0.022),
          new THREE.MeshStandardMaterial({ color: '#38e8ff', emissive: '#38e8ff', emissiveIntensity: 1.65 }),
        );
        strip.position.set(-0.135, 0.27, 0.252);
        g.add(strip);
      }
      g.userData.animators.push((t) => {
        if (!powered) return;
        fanMeshes.forEach((f, idx) => { f.rotation.z = t * (8.5 + idx * 0.7); });
      });
      break;
    }

    case 'monitor': {
      const standMat = new THREE.MeshStandardMaterial({ color: '#1b2029', metalness: 0.6, roughness: 0.4 });
      const foot = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.025, 0.22), standMat));
      foot.position.y = 0.0125;
      g.add(foot);
      const neck = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.28, 0.05), standMat));
      neck.position.set(0, 0.15, -0.04);
      g.add(neck);
      const frame = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.52, 0.04), standMat));
      frame.position.set(0, 0.39, 0);
      g.add(frame);

      const mode = state === 'off' ? 'off' : 'game';
      const screenTex = monitorScreenTexture(mode, 0);
      const screenMat = new THREE.MeshStandardMaterial({
        map: screenTex,
        emissiveMap: screenTex,
        emissive: new THREE.Color(mode === 'off' ? '#000000' : '#ffffff'),
        emissiveIntensity: mode === 'off' ? 0 : 0.95,
        roughness: 0.18,
      });
      const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.86, 0.46), screenMat);
      screen.position.set(0, 0.39, 0.022);
      g.add(screen);
      g.userData.animators.push((t) => {
        if (mode === 'off') return;
        // Slow subtle refresh at 2 Hz for deterministic fast CPU WebGL rendering
        const quant = Math.floor(t * 2) / 2;
        if (g.userData._lastScreenT !== quant) {
          g.userData._lastScreenT = quant;
          const nt = monitorScreenTexture(mode, quant);
          screenMat.map.dispose();
          screenMat.map = nt;
          screenMat.emissiveMap = nt;
          screenMat.needsUpdate = true;
        }
      });
      break;
    }

    case 'keyboard': {
      const base = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.032, 0.17), new THREE.MeshStandardMaterial({ color: '#1b1f27', roughness: 0.4 })));
      base.position.y = 0.016;
      g.add(base);
      const rgb = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.016, 0.13), new THREE.MeshStandardMaterial({ color: '#38e8ff', emissive: '#35c2ff', emissiveIntensity: 0.85 }));
      rgb.position.y = 0.032;
      g.add(rgb);
      break;
    }

    case 'mouse': {
      const m = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.036, 0.12), new THREE.MeshStandardMaterial({ color: '#1f2530', roughness: 0.35 })));
      m.position.y = 0.018;
      g.add(m);
      break;
    }

    case 'bed': {
      const frameMat = new THREE.MeshStandardMaterial({ map: woodFloorTexture('#6e4c35', 4, 1, 1), roughness: 0.72 });
      const mattressMat = new THREE.MeshStandardMaterial({ color: '#f3efe6', roughness: 0.92 });
      const blanketMat = new THREE.MeshStandardMaterial({ map: fabricTexture('#46748f', '#6498b5', 2, 2), roughness: 0.92 });
      const head = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.38, 1.05, 0.12), frameMat));
      head.position.set(0, 0.525, -1.04);
      g.add(head);
      const base = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.36, 0.28, 2.08), frameMat));
      base.position.set(0, 0.14, 0);
      g.add(base);
      const mat = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.28, 0.24, 1.98), mattressMat));
      mat.position.set(0, 0.38, 0.01);
      g.add(mat);
      const blanket = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.31, 0.16, 1.38), blanketMat));
      blanket.position.set(0, 0.50, 0.30);
      g.add(blanket);
      const pillow = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.15, 0.42), new THREE.MeshStandardMaterial({ color: '#faf7f0', roughness: 0.95 })));
      pillow.position.set(0, 0.57, -0.68);
      g.add(pillow);
      break;
    }

    case 'pillow': {
      const p = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.13, 0.36), new THREE.MeshStandardMaterial({ color: '#fbf8f2', roughness: 0.95 })));
      p.position.y = 0.065;
      g.add(p);
      break;
    }

    case 'door': {
      const frameMat = new THREE.MeshStandardMaterial({ color: '#503728', roughness: 0.72 });
      const leafMat = new THREE.MeshStandardMaterial({ map: woodFloorTexture('#8f6241', 3, 1, 2), roughness: 0.65 });
      const knobMat = new THREE.MeshStandardMaterial({ color: '#e6b84c', metalness: 0.85, roughness: 0.25 });
      // Outer jamb posts
      const postL = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.11, 2.38, 0.18), frameMat));
      postL.position.set(-0.58, 1.19, 0);
      g.add(postL);
      const postR = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.11, 2.38, 0.18), frameMat));
      postR.position.set(0.58, 1.19, 0);
      g.add(postR);
      const header = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.28, 0.12, 0.18), frameMat));
      header.position.set(0, 2.36, 0);
      g.add(header);
      // Hinged door leaf pivoted on left jamb
      const hinge = new THREE.Group();
      hinge.position.set(-0.525, 0, 0);
      g.add(hinge);
      const leaf = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.05, 2.28, 0.07), leafMat));
      leaf.position.set(0.525, 1.14, 0);
      hinge.add(leaf);
      const knob = shadow(new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 12), knobMat));
      knob.position.set(0.92, 1.05, 0.07);
      hinge.add(knob);
      g.userData.hinge = hinge;
      break;
    }

    case 'shop_counter': {
      const base = shadow(new THREE.Mesh(new THREE.BoxGeometry(2.9, 0.96, 0.82), new THREE.MeshStandardMaterial({ map: woodFloorTexture('#6e4830', 5, 2, 1), roughness: 0.7 })));
      base.position.y = 0.48;
      g.add(base);
      const top = shadow(new THREE.Mesh(new THREE.BoxGeometry(3.02, 0.08, 0.92), new THREE.MeshStandardMaterial({ color: '#ede4d3', roughness: 0.42 })));
      top.position.y = 0.98;
      g.add(top);
      break;
    }

    case 'cash_register': {
      const body = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.28, 0.38), new THREE.MeshStandardMaterial({ color: '#39404b', metalness: 0.4, roughness: 0.45 })));
      body.position.y = 0.14;
      g.add(body);
      const disp = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.10, 0.08), new THREE.MeshStandardMaterial({ color: '#1b2622', emissive: '#3ef095', emissiveIntensity: 0.5 }));
      disp.position.set(0, 0.34, -0.06);
      g.add(disp);
      break;
    }

    case 'sleep_vial': {
      const glow = state === 'glow' || true;
      const base = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.12, 0.05, 16), new THREE.MeshStandardMaterial({ color: '#d9a441', metalness: 0.75, roughness: 0.25 })));
      base.position.y = 0.025;
      g.add(base);
      const liquid = new THREE.Mesh(
        new THREE.CylinderGeometry(0.085, 0.085, 0.28, 16),
        new THREE.MeshStandardMaterial({
          color: '#5ecbff',
          emissive: '#2ea8ff',
          emissiveIntensity: glow ? 1.4 : 0.2,
          transparent: true,
          opacity: 0.85,
          roughness: 0.15,
        }),
      );
      liquid.position.y = 0.19;
      g.add(liquid);
      const cap = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.06, 16), new THREE.MeshStandardMaterial({ color: '#d9a441', metalness: 0.75, roughness: 0.28 })));
      cap.position.y = 0.36;
      g.add(cap);
      g.userData.animators.push((t) => {
        liquid.material.emissiveIntensity = 1.1 + Math.sin(t * 3.0) * 0.35;
      });
      break;
    }

    case 'money_stack': {
      const billMat = new THREE.MeshStandardMaterial({ color: '#58a86b', roughness: 0.82 });
      const bandMat = new THREE.MeshStandardMaterial({ color: '#f0df9c', roughness: 0.8 });
      for (let i = 0; i < 4; i++) {
        const b = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.042, 0.16), billMat));
        b.position.set((i % 2) * 0.04 - 0.02, 0.021 + i * 0.043, (i - 1.5) * 0.012);
        b.rotation.y = (i - 1.5) * 0.08;
        g.add(b);
      }
      const band = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.175, 0.17), bandMat);
      band.position.y = 0.088;
      g.add(band);
      break;
    }

    case 'contract': {
      const page = shadow(new THREE.Mesh(
        new THREE.BoxGeometry(0.30, 0.015, 0.38),
        new THREE.MeshStandardMaterial({ map: contractTexture(), roughness: 0.9 }),
      ));
      page.position.y = 0.01;
      g.add(page);
      break;
    }

    case 'sign_board': {
      const poleMat = new THREE.MeshStandardMaterial({ color: '#2b323e', metalness: 0.55, roughness: 0.45 });
      for (const sx of [-1.05, 1.05]) {
        const pole = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.75, 0.14), poleMat));
        pole.position.set(sx, 1.375, 0);
        g.add(pole);
      }
      const face = new THREE.MeshStandardMaterial({
        map: signTexture(label || 'SLEEP EXCHANGE', '#1c2b45', '#fff6dc', color || '#f4b942', ''),
        roughness: 0.42,
      });
      const board = shadow(new THREE.Mesh(new THREE.BoxGeometry(2.65, 1.0, 0.14), face));
      board.position.set(0, 2.55, 0.02);
      g.add(board);
      break;
    }

    case 'pc_box': {
      const box = shadow(new THREE.Mesh(
        new THREE.BoxGeometry(0.68, 0.72, 0.46),
        new THREE.MeshStandardMaterial({ color: '#c49663', roughness: 0.88 }),
      ));
      box.position.y = 0.36;
      g.add(box);
      const tape = new THREE.Mesh(new THREE.BoxGeometry(0.70, 0.08, 0.10), new THREE.MeshStandardMaterial({ color: '#e5d4b3', roughness: 0.75 }));
      tape.position.set(0, 0.68, 0);
      g.add(tape);
      if (label) {
        const tag = new THREE.Mesh(
          new THREE.PlaneGeometry(0.52, 0.22),
          new THREE.MeshStandardMaterial({ map: signTexture(label, '#f7f2e5', '#1d222b', '#e26a4a'), roughness: 0.8 }),
        );
        tag.position.set(0, 0.38, 0.235);
        g.add(tag);
      }
      break;
    }

    case 'energy_can': {
      const can = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.15, 14), new THREE.MeshStandardMaterial({ color: '#29cf7e', metalness: 0.5, roughness: 0.3 })));
      can.position.y = 0.075;
      g.add(can);
      break;
    }

    case 'mug': {
      const cup = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.048, 0.11, 14), new THREE.MeshStandardMaterial({ color: '#efe9dc', roughness: 0.35 })));
      cup.position.y = 0.055;
      g.add(cup);
      break;
    }

    case 'clock':
    case 'alarm_clock': {
      const body = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.12, 0.10), new THREE.MeshStandardMaterial({ color: '#1b1f28', roughness: 0.4 })));
      body.position.y = 0.06;
      g.add(body);
      const face = new THREE.Mesh(
        new THREE.PlaneGeometry(0.20, 0.088),
        new THREE.MeshStandardMaterial({
          map: clockTexture(label || '04:17'),
          emissive: new THREE.Color('#ff3e3e'),
          emissiveMap: clockTexture(label || '04:17'),
          emissiveIntensity: 1.25,
        }),
      );
      face.position.set(0, 0.06, 0.052);
      g.add(face);
      break;
    }

    case 'lamp': {
      const stand = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.14, 1.35, 12), new THREE.MeshStandardMaterial({ color: '#39322c', roughness: 0.55 })));
      stand.position.y = 0.675;
      g.add(stand);
      const shade = new THREE.Mesh(
        new THREE.CylinderGeometry(0.14, 0.28, 0.28, 16),
        new THREE.MeshStandardMaterial({ color: '#fae4b4', emissive: '#ffc970', emissiveIntensity: 0.85, roughness: 0.8 }),
      );
      shade.position.y = 1.44;
      g.add(shade);
      break;
    }

    case 'streetlamp': {
      const pole = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.11, 3.8, 10), new THREE.MeshStandardMaterial({ color: '#2b323d', metalness: 0.65, roughness: 0.4 })));
      pole.position.y = 1.9;
      g.add(pole);
      const globe = new THREE.Mesh(
        new THREE.BoxGeometry(0.32, 0.24, 0.32),
        new THREE.MeshStandardMaterial({ color: '#fff3ce', emissive: '#ffd27a', emissiveIntensity: 1.4 }),
      );
      globe.position.y = 3.92;
      g.add(globe);
      break;
    }

    case 'gear_assembly': {
      const gearGroup = new THREE.Group();
      gearGroup.position.y = 0.0;
      const g1 = buildGearMesh(0.55, 12, 0.14, '#3edec7');
      g1.position.set(-0.34, 0, 0);
      const g2 = buildGearMesh(0.38, 8, 0.14, '#ff9a48');
      g2.position.set(0.56, 0, 0);
      gearGroup.add(g1, g2);
      g.add(gearGroup);
      g.userData.animators.push((t) => {
        g1.rotation.z = t * 1.1;
        g2.rotation.z = -t * (1.1 * 12 / 8) + 0.25;
      });
      break;
    }

    case 'spinning_top': {
      const top = new THREE.Group();
      const cone = shadow(new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.48, 20), new THREE.MeshStandardMaterial({ color: '#58b8ff', roughness: 0.35, metalness: 0.2 })));
      cone.rotation.x = Math.PI;
      cone.position.y = 0.24;
      top.add(cone);
      const stem = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.28, 12), new THREE.MeshStandardMaterial({ color: '#ffd15e', metalness: 0.6, roughness: 0.3 })));
      stem.position.y = 0.56;
      top.add(stem);
      g.add(top);
      g.userData.animators.push((t) => {
        top.rotation.y = t * 9.0;
        top.rotation.z = Math.sin(t * 2.2) * 0.18;
      });
      break;
    }

    case 'planet':
    case 'globe': {
      const sphere = shadow(new THREE.Mesh(new THREE.SphereGeometry(0.52, 24, 24), new THREE.MeshStandardMaterial({ color: '#3b82c4', roughness: 0.55 })));
      g.add(sphere);
      // Stylized green land patches
      for (const [x, y, z, r] of [[0.2, 0.18, 0.46, 0.19], [-0.28, 0.08, 0.42, 0.16], [0.1, -0.22, 0.46, 0.15]]) {
        const land = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 12), new THREE.MeshStandardMaterial({ color: '#6cb376', roughness: 0.8 }));
        land.position.set(x, y, z);
        sphere.add(land);
      }
      g.userData.animators.push((t) => { sphere.rotation.y = t * 0.65; });
      break;
    }

    case 'magnet': {
      const barL = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.58, 0.16), new THREE.MeshStandardMaterial({ color: '#e04f4d', roughness: 0.4 })));
      barL.position.set(-0.22, 0.29, 0);
      const barR = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.58, 0.16), new THREE.MeshStandardMaterial({ color: '#4588dc', roughness: 0.4 })));
      barR.position.set(0.22, 0.29, 0);
      const base = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.18, 0.16), new THREE.MeshStandardMaterial({ color: '#586274', metalness: 0.6, roughness: 0.35 })));
      base.position.y = 0.09;
      g.add(barL, barR, base);
      break;
    }

    case 'car': {
      const body = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.46, 3.1), new THREE.MeshStandardMaterial({ color: color || '#d65249', roughness: 0.35, metalness: 0.35 })));
      body.position.y = 0.48;
      g.add(body);
      const cabin = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.36, 0.48, 1.55), new THREE.MeshStandardMaterial({ color: '#9cd0ea', roughness: 0.2, metalness: 0.5 })));
      cabin.position.set(0, 0.92, -0.15);
      g.add(cabin);
      const wheelMat = new THREE.MeshStandardMaterial({ color: '#1b1f26', roughness: 0.85 });
      for (const sx of [-0.78, 0.78]) {
        for (const sz of [-0.96, 0.96]) {
          const w = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.2, 16), wheelMat));
          w.rotation.z = Math.PI / 2;
          w.position.set(sx, 0.28, sz);
          g.add(w);
        }
      }
      break;
    }

    case 'tree': {
      const trunk = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.32, 1.4, 0.32), new THREE.MeshStandardMaterial({ color: '#6b4a33', roughness: 0.9 })));
      trunk.position.y = 0.7;
      g.add(trunk);
      const c1 = shadow(new THREE.Mesh(new THREE.BoxGeometry(1.35, 1.05, 1.35), new THREE.MeshStandardMaterial({ color: '#4f8556', roughness: 0.88 })));
      c1.position.y = 1.85;
      const c2 = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.75, 0.95), new THREE.MeshStandardMaterial({ color: '#639e67', roughness: 0.86 })));
      c2.position.y = 2.6;
      g.add(c1, c2);
      break;
    }

    case 'robot': {
      const body = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.62, 0.36), new THREE.MeshStandardMaterial({ color: '#c4ced9', metalness: 0.55, roughness: 0.35 })));
      body.position.y = 0.82;
      g.add(body);
      const head = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.38, 0.38), new THREE.MeshStandardMaterial({ color: '#dce4ee', metalness: 0.45, roughness: 0.3 })));
      head.position.y = 1.34;
      g.add(head);
      const visor = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.14, 0.04), new THREE.MeshStandardMaterial({ color: '#38e8ff', emissive: '#38e8ff', emissiveIntensity: 1.5 }));
      visor.position.set(0, 1.35, 0.195);
      g.add(visor);
      break;
    }

    case 'hat': {
      const brim = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.04, 18), new THREE.MeshStandardMaterial({ color: '#2b2d36', roughness: 0.8 })));
      const crown = shadow(new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.21, 0.28, 18), new THREE.MeshStandardMaterial({ color: '#2b2d36', roughness: 0.8 })));
      crown.position.y = 0.15;
      g.add(brim, crown);
      break;
    }


    // Topic-specific original props; keep all geometry grounded and bounded.
    case 'phone': {
      const frame = shadow(new THREE.Mesh(new THREE.BoxGeometry(.36,.70,.045),new THREE.MeshStandardMaterial({color:'#27313b',roughness:.4,metalness:.35})));
      frame.position.y=.35;g.add(frame);
      const screen=new THREE.Mesh(new THREE.PlaneGeometry(.30,.60),new THREE.MeshStandardMaterial({color:'#58b7de',emissive:'#245f94',emissiveIntensity:.25,roughness:.2}));
      screen.position.set(0,.36,.024);g.add(screen);break;
    }
    case 'battery': {
      const body=shadow(new THREE.Mesh(new THREE.CylinderGeometry(.21,.21,.62,24),new THREE.MeshStandardMaterial({color:'#7ebc92',metalness:.25,roughness:.45})));
      body.position.y=.31;g.add(body);
      const top=shadow(new THREE.Mesh(new THREE.CylinderGeometry(.11,.11,.075,16),new THREE.MeshStandardMaterial({color:'#d8b951',metalness:.55,roughness:.32})));
      top.position.y=.655;g.add(top);
      const base=shadow(new THREE.Mesh(new THREE.CylinderGeometry(.22,.22,.08,20),new THREE.MeshStandardMaterial({color:'#2d3d47',roughness:.5})));
      base.position.y=.04;g.add(base);break;
    }
    case 'fish':
    case 'chicken': {
      const fish=type==='fish',cream=new THREE.MeshStandardMaterial({color:fish?'#efae55':'#f4dfb6',roughness:.78}),accent=new THREE.MeshStandardMaterial({color:fish?'#d58040':'#e4a04e',roughness:.65}),black=new THREE.MeshStandardMaterial({color:'#20262e',roughness:.6});
      const body=shadow(new THREE.Mesh(new THREE.SphereGeometry(.30,24,18),cream));
      body.scale.set(fish?1.42:1.16,fish?.66:.9,fish?.60:.84);body.position.set(fish?0:-.06,fish?.28:.42,0);g.add(body);
      const head=shadow(new THREE.Mesh(new THREE.SphereGeometry(fish?.13:.20,20,16),cream));
      head.position.set(fish?.24:.20,fish?.29:.72,0);g.add(head);
      for(const sign of [-1,1]){
        const eye=new THREE.Mesh(new THREE.SphereGeometry(.027,10,8),black);eye.position.set(fish?.28:.245,fish?.31:.76,sign*(fish?.13:.169));g.add(eye);
      }
      if(fish){
        const tail=shadow(new THREE.Mesh(new THREE.ConeGeometry(.19,.30,3),accent));tail.rotation.z=Math.PI/2;tail.position.set(-.47,.28,0);tail.scale.z=.30;g.add(tail);
        const fin=shadow(new THREE.Mesh(new THREE.ConeGeometry(.12,.18,3),accent));fin.position.set(-.02,.49,0);fin.scale.z=.3;g.add(fin);
        g.userData.animators.push(t=>{tail.rotation.y=Math.sin(t*5)*.35;});
      }else{
        const beak=shadow(new THREE.Mesh(new THREE.ConeGeometry(.068,.16,12),accent));beak.position.set(.39,.71,0);beak.rotation.z=-Math.PI/2;g.add(beak);
        const comb=shadow(new THREE.Mesh(new THREE.SphereGeometry(.09,12,10),new THREE.MeshStandardMaterial({color:'#ce574a',roughness:.7})));comb.position.set(.20,.93,0);comb.scale.set(.7,1,.6);g.add(comb);
        for(const side of [-1,1]){
          const leg=shadow(new THREE.Mesh(new THREE.CylinderGeometry(.027,.034,.22,10),accent));leg.position.set(-.03,.12,side*.11);g.add(leg);
        }
      }break;
    }
    case 'box': {
      const cube=shadow(new THREE.Mesh(new THREE.BoxGeometry(.52,.48,.50),new THREE.MeshStandardMaterial({color:'#cfa979',roughness:.86})));
      cube.position.y=.24;g.add(cube);const tape=shadow(new THREE.Mesh(new THREE.BoxGeometry(.075,.012,.505),new THREE.MeshStandardMaterial({color:'#f1dfb1',roughness:.8})));
      tape.position.y=.487;g.add(tape);break;
    }
    case 'food': {
      const bread=new THREE.MeshStandardMaterial({color:'#eab05e',roughness:.86}),patty=new THREE.MeshStandardMaterial({color:'#70452c',roughness:.9});
      for(const [r,hh,yy,col] of [[.30,.12,.06,bread],[.29,.09,.165,patty],[.30,.06,.24,new THREE.MeshStandardMaterial({color:'#75a95f',roughness:.8})]]){
        const m=shadow(new THREE.Mesh(new THREE.CylinderGeometry(r,r,hh,24),col));m.position.y=yy;g.add(m);
      }
      const bun=shadow(new THREE.Mesh(new THREE.SphereGeometry(.30,24,18,0,Math.PI*2,0,Math.PI/2),bread));bun.scale.y=.54;bun.position.y=.27;g.add(bun);break;
    }

    default: {
      const block = shadow(new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.42), new THREE.MeshStandardMaterial({ color, roughness: 0.65 })));
      block.position.y = 0.21;
      g.add(block);
      break;
    }
  }

  return g;
}

function buildGearMesh(radius, teeth, thickness, color) {
  const grp = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color, metalness: 0.52, roughness: 0.32 });
  const rim = shadow(new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, thickness, 24), mat));
  rim.rotation.x = Math.PI / 2;
  grp.add(rim);
  const hub = shadow(new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.28, radius * 0.28, thickness * 1.4, 16), new THREE.MeshStandardMaterial({ color: '#1b222c', metalness: 0.7, roughness: 0.3 })));
  hub.rotation.x = Math.PI / 2;
  grp.add(hub);
  for (let i = 0; i < teeth; i++) {
    const a = (i / teeth) * Math.PI * 2;
    const t = shadow(new THREE.Mesh(new THREE.BoxGeometry(radius * 0.24, radius * 0.28, thickness * 0.92), mat));
    t.position.set(Math.cos(a) * (radius + radius * 0.08), Math.sin(a) * (radius + radius * 0.08), 0);
    t.rotation.z = a;
    grp.add(t);
  }
  return grp;
}
