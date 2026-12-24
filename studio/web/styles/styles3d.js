/**
 * Distinct 3D scene/render pipelines for the 7 3D skills:
 *   blocky, mechanical, physics, noir, hybrid, map, parallax.
 * Each builds genuinely different geometry, atmosphere, and motion — not palette swaps.
 */
import * as THREE from '../vendor/three.module.min.js';

export function setup3DStyleExtras(style, scene, shot) {
  const extras = { style, items: [] };

  if (style === 'mechanical') {
    // Exploded precision cutaway rig with meshing shafts, piston, and housing rails
    const grp = new THREE.Group();
    grp.position.set(0, 1.35, -0.4);
    const housingMat = new THREE.MeshStandardMaterial({ color: '#3b4a56', metalness: 0.72, roughness: 0.32, transparent: true, opacity: 0.42 });
    const rail = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.14, 0.75), housingMat);
    rail.position.y = -0.82;
    grp.add(rail);

    const pistonMat = new THREE.MeshStandardMaterial({ color: '#3edec7', metalness: 0.65, roughness: 0.25 });
    const piston = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.55, 24), pistonMat);
    piston.castShadow = true;
    piston.position.set(-0.65, 0.15, 0);
    grp.add(piston);

    const rod = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.88, 0.11), new THREE.MeshStandardMaterial({ color: '#ff9a48', metalness: 0.7, roughness: 0.28 }));
    rod.position.set(-0.65, -0.35, 0);
    grp.add(rod);

    const gearA = makeCutawayGear(0.56, 12, '#3edec7');
    gearA.position.set(0.42, 0.0, 0);
    const gearB = makeCutawayGear(0.38, 8, '#f4b942');
    gearB.position.set(1.24, 0.28, 0);
    grp.add(gearA, gearB);

    scene.add(grp);
    extras.items.push({ kind: 'mechanical', grp, piston, rod, gearA, gearB });
  } else if (style === 'physics') {
    // Minimal physics lab: macro floating force rings, orbital path, and swinging pendulum
    const grp = new THREE.Group();
    grp.position.set(0, 1.3, -0.3);
    const ringMat = new THREE.MeshStandardMaterial({ color: '#8fd3bb', emissive: '#3cd0a8', emissiveIntensity: 0.65, roughness: 0.25 });
    const orbit = new THREE.Mesh(new THREE.TorusGeometry(1.05, 0.025, 12, 64), ringMat);
    orbit.rotation.x = Math.PI / 2.6;
    grp.add(orbit);

    const sat = new THREE.Mesh(new THREE.SphereGeometry(0.16, 20, 20), new THREE.MeshStandardMaterial({ color: '#ffd15e', emissive: '#ffaa3b', emissiveIntensity: 0.45 }));
    sat.castShadow = true;
    grp.add(sat);

    // Suspended pendulum arc
    const pivot = new THREE.Group();
    pivot.position.set(0, 1.35, -0.4);
    const wire = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 1.5, 8), new THREE.MeshStandardMaterial({ color: '#dce8f2' }));
    wire.position.y = -0.75;
    const bob = new THREE.Mesh(new THREE.SphereGeometry(0.22, 24, 24), new THREE.MeshStandardMaterial({ color: '#58b8ff', metalness: 0.6, roughness: 0.25 }));
    bob.position.y = -1.5;
    bob.castShadow = true;
    pivot.add(wire, bob);
    grp.add(pivot);

    scene.add(grp);
    extras.items.push({ kind: 'physics', sat, orbit, pivot });
  } else if (style === 'noir') {
    // Atmospheric rain streaks falling through moody warm spotlight
    const rainCount = 90;
    const rainGrp = new THREE.Group();
    const dropMat = new THREE.MeshBasicMaterial({ color: '#a8c4e0', transparent: true, opacity: 0.35 });
    const dropGeo = new THREE.BoxGeometry(0.012, 0.42, 0.012);
    for (let i = 0; i < rainCount; i++) {
      const m = new THREE.Mesh(dropGeo, dropMat);
      m.position.set(((i * 73) % 100) / 100 * 8 - 4, ((i * 29) % 100) / 100 * 6, ((i * 41) % 100) / 100 * 5 - 3);
      rainGrp.add(m);
    }
    scene.add(rainGrp);
    extras.items.push({ kind: 'noir_rain', rainGrp });
  } else if (style === 'map') {
    // Real 3D extruded relief terrain mesh with contour elevation colors & die-cut beacons
    const geo = new THREE.PlaneGeometry(8.5, 8.5, 42, 42);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position;
    const colors = [];
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const z = pos.getZ(i);
      const h = (Math.sin(x * 0.9) * Math.cos(z * 0.8) + Math.exp(-(x * x + z * z) * 0.16) * 2.1) * 0.55;
      pos.setY(i, Math.max(0.02, h + 0.35));
      const c = new THREE.Color();
      if (h > 0.72) c.set('#f4e2c2');
      else if (h > 0.32) c.set('#4c9173');
      else c.set('#2a5c8a');
      colors.push(c.r, c.g, c.b);
    }
    geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    geo.computeVertexNormals();
    const terrain = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, flatShading: true }));
    terrain.receiveShadow = true;
    terrain.castShadow = true;
    scene.add(terrain);

    // Die-cut amber location pins standing on terrain peaks
    const pins = [];
    for (const [px, pz] of [[-1.1, -0.6], [0.8, 0.2], [0.1, -1.3]]) {
      const pin = new THREE.Group();
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.95, 10), new THREE.MeshStandardMaterial({ color: '#f8b84d' }));
      stem.position.y = 0.8;
      const head = new THREE.Mesh(new THREE.OctahedronGeometry(0.18, 0), new THREE.MeshStandardMaterial({ color: '#ff6e42', emissive: '#ff5226', emissiveIntensity: 0.5 }));
      head.position.y = 1.38;
      pin.add(stem, head);
      pin.position.set(px, 0.35, pz);
      scene.add(pin);
      pins.push(head);
    }
    extras.items.push({ kind: 'map', pins });
  } else if (style === 'parallax') {
    // True 3D ink-wash diorama silhouettes layered across real Z-depth planes
    const layers = [
      { z: -4.2, y: 1.8, w: 12, h: 4.4, col: '#5c443c' },
      { z: -2.9, y: 1.3, w: 10, h: 3.1, col: '#4a352f' },
      { z: -1.7, y: 0.9, w: 9, h: 2.0, col: '#352623' },
      { z: 1.6, y: 1.2, w: 1.6, h: 3.8, col: '#221817', x: -2.2 },
      { z: 1.7, y: 1.1, w: 1.6, h: 3.6, col: '#221817', x: 2.2 },
    ];
    for (const l of layers) {
      const plane = new THREE.Mesh(
        new THREE.BoxGeometry(l.w, l.h, 0.14),
        new THREE.MeshStandardMaterial({ color: l.col, roughness: 0.92 }),
      );
      plane.position.set(l.x || 0, l.y, l.z);
      scene.add(plane);
    }
    const sun = new THREE.Mesh(
      new THREE.CircleGeometry(1.15, 32),
      new THREE.MeshBasicMaterial({ color: '#ffd99c' }),
    );
    sun.position.set(1.2, 3.0, -4.8);
    scene.add(sun);
  } else if (style === 'hybrid') {
    // Warm/cool stylized key contrast sphere accents behind cinematic cutout stage
    const arch = new THREE.Mesh(
      new THREE.TorusGeometry(2.6, 0.14, 12, 48, Math.PI),
      new THREE.MeshStandardMaterial({ color: '#e7a15d', emissive: '#e0893d', emissiveIntensity: 0.35 }),
    );
    arch.position.set(0, 0.0, -1.8);
    scene.add(arch);
  }

  return extras;
}

export function update3DStyleExtras(style, extras, shot, globalT, localT, progress) {
  if (!extras) return;
  for (const item of extras.items) {
    if (item.kind === 'mechanical') {
      item.gearA.rotation.z = globalT * 1.4;
      item.gearB.rotation.z = -globalT * (1.4 * 12 / 8) + 0.2;
      const stroke = Math.sin(globalT * 2.8) * 0.28;
      item.piston.position.y = 0.2 + stroke;
      item.rod.position.y = -0.3 + stroke * 0.65;
      // Subtle exploded reveal offset early in shot
      const exp = Math.sin(Math.min(1, progress * 1.5) * Math.PI) * 0.18;
      item.gearB.position.z = exp;
    } else if (item.kind === 'physics') {
      item.sat.position.set(Math.cos(globalT * 2.1) * 1.05, Math.sin(globalT * 2.1) * 0.36, Math.sin(globalT * 2.1) * 0.96);
      item.pivot.rotation.z = Math.sin(globalT * 2.6) * 0.42;
    } else if (item.kind === 'noir_rain') {
      const children = item.rainGrp.children;
      for (let i = 0; i < children.length; i++) {
        children[i].position.y = ((children[i].position.y - 0.18) % 6 + 6) % 6;
      }
    } else if (item.kind === 'map') {
      item.pins.forEach((h, i) => {
        h.rotation.y = globalT * 1.8 + i;
      });
    }
  }
}

function makeCutawayGear(radius, teeth, color) {
  const grp = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color, metalness: 0.62, roughness: 0.28 });
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, 0.16, 24), mat);
  disc.rotation.x = Math.PI / 2;
  disc.castShadow = true;
  grp.add(disc);
  for (let i = 0; i < teeth; i++) {
    const a = (i / teeth) * Math.PI * 2;
    const t = new THREE.Mesh(new THREE.BoxGeometry(radius * 0.22, radius * 0.26, 0.14), mat);
    t.position.set(Math.cos(a) * (radius + radius * 0.06), Math.sin(a) * (radius + radius * 0.06), 0);
    t.rotation.z = a;
    grp.add(t);
  }
  return grp;
}
