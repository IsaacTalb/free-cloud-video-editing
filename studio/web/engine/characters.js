/**
 * Articulated 3D character rig system (original blocky/stylized game-like rigs).
 *
 * Hierarchy:
 *   root -> pelvis -> torso -> neck -> head (face canvas texture + hair/hat)
 *                  -> leftShoulder -> leftArm -> leftElbow -> leftForearm -> leftHand (socket)
 *                  -> rightShoulder -> rightArm -> rightElbow -> rightForearm -> rightHand (socket)
 *                  -> leftHip -> leftThigh -> leftKnee -> leftShin -> leftFoot
 *                  -> rightHip -> rightThigh -> rightKnee -> rightShin -> rightFoot
 *
 * Consistent between shots: each character ID builds with exact colors, outfit,
 * hair silhouette, and proportions.
 */
import * as THREE from '../vendor/three.module.min.js';

function drawFaceCanvas(ctx, def, expr, fatigue, blink, mouthOpen) {
  const W = 256;
  const H = 256;
  ctx.clearRect(0, 0, W, H);
  // Base skin
  ctx.fillStyle = def.skin || '#f0c29e';
  ctx.fillRect(0, 0, W, H);

  // Subtle warm cheek/nose shading
  const cheek = ctx.createRadialGradient(W * 0.5, H * 0.58, 12, W * 0.5, H * 0.58, 120);
  cheek.addColorStop(0, 'rgba(180,100,65,0.06)');
  cheek.addColorStop(1, 'rgba(120,65,35,0.16)');
  ctx.fillStyle = cheek;
  ctx.fillRect(0, 0, W, H);

  // Subtle blocky nose bridge shadow
  ctx.fillStyle = 'rgba(130,80,55,0.22)';
  ctx.fillRect(118, 126, 20, 22);

  // Progressive fatigue pale tint & dark eye bags!
  const f = Math.max(0, Math.min(1, fatigue || 0));
  if (f > 0.08) {
    ctx.fillStyle = `rgba(125,132,155,${f * 0.24})`;
    ctx.fillRect(0, 0, W, H);
  }

  const eyeY = 112;
  const leftX = 82;
  const rightX = 174;

  // Eye bags under eyes (scales clearly with fatigue)
  if (f > 0.15 || expr === 'tired' || expr === 'exhausted' || expr === 'glazed') {
    const bagAlpha = Math.max(f, expr === 'exhausted' || expr === 'glazed' ? 0.92 : 0.55);
    for (const ex of [leftX, rightX]) {
      const grad = ctx.createRadialGradient(ex, eyeY + 22, 6, ex, eyeY + 22, 34);
      grad.addColorStop(0, `rgba(62,48,82,${0.62 * bagAlpha})`);
      grad.addColorStop(0.65, `rgba(88,66,92,${0.32 * bagAlpha})`);
      grad.addColorStop(1, 'rgba(88,66,92,0)');
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(ex, eyeY + 21, 32, 18, 0, 0, Math.PI * 2);
      ctx.fill();
      // Distinct dark crease line under each eye
      ctx.strokeStyle = `rgba(48,34,62,${0.65 * bagAlpha})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(ex, eyeY + 8, 22, Math.PI * 0.18, Math.PI * 0.82);
      ctx.stroke();
    }
  }

  const asleep = expr === 'asleep' || expr === 'snoring';
  const shocked = expr === 'shocked' || expr === 'horrified';
  const happy = expr === 'happy' || expr === 'excited' || expr === 'relieved';
  const smug = expr === 'smug';
  const exhausted = expr === 'exhausted' || expr === 'glazed' || f > 0.72;
  const deadpan = expr === 'deadpan' || expr === 'skeptical';

  // Eyes
  for (let i = 0; i < 2; i++) {
    const ex = i === 0 ? leftX : rightX;
    if (asleep || blink > 0.72) {
      ctx.strokeStyle = '#1b1d24';
      ctx.lineWidth = 7;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.arc(ex, eyeY + (asleep ? 4 : 2), 20, Math.PI * 0.1, Math.PI * 0.9);
      ctx.stroke();
    } else if (shocked) {
      // Wide shocked white sclera + tiny pupil
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#1a1c22';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.ellipse(ex, eyeY, 24, 29, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#12151c';
      ctx.beginPath();
      ctx.arc(ex, eyeY, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex - 3, eyeY - 3, 3, 0, Math.PI * 2);
      ctx.fill();
    } else {
      // Stylized expressive blocky-cartoon eyes
      const eyeH = exhausted ? 15 : deadpan ? 16 : happy ? 22 : 24;
      const eyeW = 20;
      ctx.fillStyle = f > 0.45 ? '#f5dede' : '#ffffff';
      ctx.strokeStyle = '#1b1e26';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.roundRect(ex - eyeW, eyeY - eyeH * 0.5, eyeW * 2, eyeH, 8);
      ctx.fill();
      ctx.stroke();

      // Subtle red fatigue veins on high exhaustion
      if (f > 0.55) {
        ctx.strokeStyle = `rgba(210,55,55,${(f - 0.35) * 0.9})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(ex - eyeW + 3, eyeY + 2);
        ctx.lineTo(ex - 8, eyeY);
        ctx.moveTo(ex + eyeW - 3, eyeY - 2);
        ctx.lineTo(ex + 9, eyeY);
        ctx.stroke();
      }

      // Pupil
      const px = ex + (smug ? 4 : 0);
      const py = eyeY + (exhausted ? 3 : 0);
      ctx.fillStyle = '#141720';
      ctx.beginPath();
      ctx.arc(px, py, exhausted ? 6 : 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(px - 3, py - 3, 2.8, 0, Math.PI * 2);
      ctx.fill();

      // Droopy heavy eyelids when tired/deadpan
      if (exhausted || deadpan || smug) {
        ctx.fillStyle = def.skin || '#f0c29e';
        ctx.fillRect(ex - eyeW - 2, eyeY - eyeH * 0.5 - 4, eyeW * 2 + 4, exhausted ? 13 : 9);
        ctx.strokeStyle = '#1b1e26';
        ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.moveTo(ex - eyeW - 1, eyeY - eyeH * 0.5 + (exhausted ? 9 : 5));
        ctx.lineTo(ex + eyeW + 1, eyeY - eyeH * 0.5 + (exhausted ? 9 : 5));
        ctx.stroke();
      }
    }

    // Expressive eyebrows
    ctx.strokeStyle = def.hair || '#2a201b';
    ctx.lineWidth = 9;
    ctx.lineCap = 'round';
    ctx.beginPath();
    if (shocked) {
      ctx.moveTo(ex - 22, eyeY - 38);
      ctx.quadraticCurveTo(ex, eyeY - 52, ex + 22, eyeY - 38);
    } else if (expr === 'determined' || expr === 'angry') {
      const dir = i === 0 ? 1 : -1;
      ctx.moveTo(ex - 22 * dir, eyeY - 32);
      ctx.lineTo(ex + 22 * dir, eyeY - 22);
    } else if (expr === 'worried' || expr === 'sad' || exhausted) {
      const dir = i === 0 ? 1 : -1;
      ctx.moveTo(ex - 20 * dir, eyeY - 20);
      ctx.lineTo(ex + 20 * dir, eyeY - 32);
    } else if (smug || expr === 'curious') {
      const lift = i === 1 ? -10 : 2;
      ctx.moveTo(ex - 20, eyeY - 28 + lift);
      ctx.lineTo(ex + 20, eyeY - 31 + lift);
    } else {
      ctx.moveTo(ex - 20, eyeY - 28);
      ctx.lineTo(ex + 20, eyeY - 28);
    }
    ctx.stroke();
  }

  // Mouth (driven by expression + lip-sync mouthOpen)
  const my = 180;
  ctx.strokeStyle = '#201816';
  ctx.lineWidth = 6;
  ctx.lineCap = 'round';
  ctx.beginPath();
  if (asleep) {
    // Peaceful tiny open snoring mouth
    const r = expr === 'snoring' ? 11 + mouthOpen * 8 : 6;
    ctx.fillStyle = '#5a2325';
    ctx.ellipse(128, my + 2, r, r * 0.72, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (shocked) {
    ctx.fillStyle = '#4e1d22';
    ctx.ellipse(128, my + 4, 24, 28, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#f8f5ef';
    ctx.fillRect(111, my - 18, 34, 9);
  } else if (mouthOpen > 0.12) {
    // Active lip-sync speaking mouth
    ctx.fillStyle = '#4c1e22';
    ctx.beginPath();
    ctx.roundRect(104, my - 8, 48, 12 + mouthOpen * 22, 10);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#f8f5ef';
    ctx.fillRect(110, my - 6, 36, 6);
  } else if (happy || expr === 'excited') {
    ctx.fillStyle = '#ffffff';
    ctx.arc(128, my - 6, 26, 0.12 * Math.PI, 0.88 * Math.PI);
    if (expr === 'excited') {
      ctx.fillStyle = '#4c1e22';
      ctx.fill();
    }
    ctx.stroke();
  } else if (smug) {
    ctx.moveTo(106, my + 2);
    ctx.quadraticCurveTo(132, my + 6, 152, my - 10);
    ctx.stroke();
  } else if (exhausted || expr === 'sad' || expr === 'worried') {
    ctx.moveTo(102, my + 12);
    ctx.quadraticCurveTo(128, my - 4, 154, my + 12);
    ctx.stroke();
  } else {
    // Clean deadpan line
    ctx.moveTo(106, my + 2);
    ctx.lineTo(150, my + 2);
    ctx.stroke();
  }

  // Sweat drop when exhausted/horrified
  if (expr === 'horrified' || (expr === 'exhausted' && f > 0.85)) {
    ctx.fillStyle = '#7ad4ff';
    ctx.beginPath();
    ctx.moveTo(212, 66);
    ctx.quadraticCurveTo(226, 90, 212, 104);
    ctx.quadraticCurveTo(198, 90, 212, 66);
    ctx.fill();
  }
}

export function createCharacterRig(def) {
  const root = new THREE.Group();
  root.name = `char_${def.id}`;

  const skinMat = new THREE.MeshStandardMaterial({ color: def.skin || '#f0c29e', roughness: 0.72, metalness: 0.02 });
  const shirtMat = new THREE.MeshStandardMaterial({ color: def.shirt || '#3568b8', roughness: 0.82, metalness: 0.02 });
  const pantsMat = new THREE.MeshStandardMaterial({ color: def.pants || '#2b323f', roughness: 0.86, metalness: 0.02 });
  const shoeMat = new THREE.MeshStandardMaterial({ color: def.shoes || '#1b2028', roughness: 0.65, metalness: 0.05 });
  const hairMat = new THREE.MeshStandardMaterial({ color: def.hair || '#2a201b', roughness: 0.78, metalness: 0.04 });
  const accentMat = new THREE.MeshStandardMaterial({ color: def.accent || '#ff9a48', roughness: 0.55, metalness: 0.08 });

  // Dynamic face canvas
  const faceCanvas = document.createElement('canvas');
  faceCanvas.width = 256;
  faceCanvas.height = 256;
  const faceCtx = faceCanvas.getContext('2d');
  const faceTex = new THREE.CanvasTexture(faceCanvas);
  faceTex.colorSpace = THREE.SRGBColorSpace;
  const faceMat = new THREE.MeshStandardMaterial({ map: faceTex, roughness: 0.70, metalness: 0.02 });

  const enableShadow = (mesh) => {
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    return mesh;
  };

  // Pelvis / Hips pivot at ~0.78m height so feet sit squarely at y=0
  const pelvis = new THREE.Group();
  pelvis.position.set(0, 0.76, 0);
  root.add(pelvis);

  const hipBlock = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.16, 0.28), pantsMat));
  hipBlock.position.y = 0.02;
  pelvis.add(hipBlock);

  // Torso
  const torso = new THREE.Group();
  torso.position.set(0, 0.08, 0);
  pelvis.add(torso);

  const torsoMesh = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.62, 0.30), shirtMat));
  torsoMesh.position.y = 0.31;
  torso.add(torsoMesh);

  // Outfit details for distinct, original character silhouettes
  if (def.outfit === 'hoodie') {
    // Hood rim behind neck
    const hood = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.12, 0.24), shirtMat));
    hood.position.set(0, 0.60, -0.09);
    torso.add(hood);
    // Front pocket
    const pocket = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.16, 0.04), new THREE.MeshStandardMaterial({ color: shiftHex(def.shirt, -18), roughness: 0.85 })));
    pocket.position.set(0, 0.16, 0.16);
    torso.add(pocket);
    // Drawstrings
    const stringMat = new THREE.MeshStandardMaterial({ color: '#f0efe9', roughness: 0.9 });
    for (const sx of [-0.07, 0.07]) {
      const s = new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.18, 0.02), stringMat);
      s.position.set(sx, 0.48, 0.16);
      torso.add(s);
    }
  } else if (def.outfit === 'suit') {
    const shirtFront = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.46, 0.03), new THREE.MeshStandardMaterial({ color: '#f5f4ef', roughness: 0.7 }));
    shirtFront.position.set(0, 0.38, 0.15);
    torso.add(shirtFront);
    const tie = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.36, 0.04), accentMat);
    tie.position.set(0, 0.34, 0.162);
    torso.add(tie);
  } else if (def.outfit === 'pajamas') {
    for (const sx of [-0.14, 0, 0.14]) {
      const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.60, 0.31), new THREE.MeshStandardMaterial({ color: '#8ac2aa', roughness: 0.88 }));
      stripe.position.set(sx, 0.31, 0);
      torso.add(stripe);
    }
    const collar = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.32), new THREE.MeshStandardMaterial({ color: '#eef3ef', roughness: 0.88 }));
    collar.position.set(0, 0.60, 0.01);
    torso.add(collar);
  }

  // Neck + Head
  const neck = new THREE.Group();
  neck.position.set(0, 0.64, 0);
  torso.add(neck);

  const headMaterials = [skinMat, skinMat, skinMat, skinMat, faceMat, skinMat];
  const head = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.44, 0.44), headMaterials));
  head.position.set(0, 0.24, 0);
  neck.add(head);

  // Stylized blocky hair
  if (def.hair_style !== 'bald') {
    const cap = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.49, 0.14, 0.48), hairMat));
    cap.position.set(0, 0.43, -0.01);
    neck.add(cap);
    const backHair = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.30, 0.12), hairMat));
    backHair.position.set(0, 0.28, -0.19);
    neck.add(backHair);
    if (def.hair_style === 'messy') {
      const tuft1 = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.11, 0.22), hairMat));
      tuft1.position.set(-0.11, 0.48, 0.13);
      tuft1.rotation.z = 0.22;
      neck.add(tuft1);
      const tuft2 = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.09, 0.18), hairMat));
      tuft2.position.set(0.12, 0.47, 0.14);
      tuft2.rotation.z = -0.18;
      neck.add(tuft2);
    } else if (def.hair_style === 'side_part') {
      const sweep = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.08, 0.14), hairMat));
      sweep.position.set(0.06, 0.45, 0.18);
      sweep.rotation.z = -0.08;
      neck.add(sweep);
    }
  }

  // Arms with shoulder + elbow pivots + hand prop socket
  function buildArm(side) {
    const shoulder = new THREE.Group();
    shoulder.position.set(side * 0.38, 0.54, 0);
    torso.add(shoulder);

    const upper = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.32, 0.20), shirtMat));
    upper.position.y = -0.14;
    shoulder.add(upper);

    const elbow = new THREE.Group();
    elbow.position.set(0, -0.30, 0);
    shoulder.add(elbow);

    const forearm = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.185, 0.26, 0.185), shirtMat));
    forearm.position.y = -0.12;
    elbow.add(forearm);

    const hand = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.14, 0.16), skinMat));
    hand.position.y = -0.27;
    elbow.add(hand);

    const socket = new THREE.Group();
    socket.position.set(0, -0.32, 0.09);
    elbow.add(socket);

    return { shoulder, elbow, hand, socket };
  }

  // Legs with hip + knee pivots + grounded shoe
  function buildLeg(side) {
    const hip = new THREE.Group();
    hip.position.set(side * 0.14, -0.02, 0);
    pelvis.add(hip);

    const thigh = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.36, 0.22), pantsMat));
    thigh.position.y = -0.18;
    hip.add(thigh);

    const knee = new THREE.Group();
    knee.position.set(0, -0.36, 0);
    hip.add(knee);

    const shin = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.20, 0.30, 0.20), pantsMat));
    shin.position.y = -0.15;
    knee.add(shin);

    const foot = enableShadow(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.12, 0.31), shoeMat));
    foot.position.set(0, -0.32, 0.045);
    knee.add(foot);

    return { hip, knee, foot };
  }

  const leftArm = buildArm(-1);
  const rightArm = buildArm(1);
  const leftLeg = buildLeg(-1);
  const rightLeg = buildLeg(1);

  const rig = {
    id: def.id,
    def,
    root,
    pelvis,
    torso,
    neck,
    head,
    leftArm,
    rightArm,
    leftLeg,
    rightLeg,
    heldMesh: null,
    heldType: null,
    _lastFaceKey: '',
    setFace(expr, fatigue, blink, mouthOpen) {
      const mBucket = Math.round(mouthOpen * 8) / 8;
      const bBucket = blink > 0.72 ? 1 : 0;
      const fBucket = Math.round((fatigue || 0) * 10) / 10;
      const key = `${expr}|${fBucket}|${bBucket}|${mBucket}`;
      if (key !== this._lastFaceKey) {
        drawFaceCanvas(faceCtx, def, expr, fBucket, bBucket, mBucket);
        faceTex.needsUpdate = true;
        this._lastFaceKey = key;
      }
    },
  };

  drawFaceCanvas(faceCtx, def, 'neutral', 0, 0, 0);
  faceTex.needsUpdate = true;
  return rig;
}

export function applyCharacterPose(rig, pose, localT, globalT, fatigue = 0, speaking = false) {
  const { pelvis, torso, neck, leftArm, rightArm, leftLeg, rightLeg } = rig;

  // Reset base transform
  pelvis.position.set(0, 0.76, 0);
  pelvis.rotation.set(0, 0, 0);
  torso.rotation.set(0, 0, 0);
  neck.rotation.set(0, 0, 0);
  leftArm.shoulder.rotation.set(0, 0, 0.08);
  leftArm.elbow.rotation.set(-0.1, 0, 0);
  rightArm.shoulder.rotation.set(0, 0, -0.08);
  rightArm.elbow.rotation.set(-0.1, 0, 0);
  leftLeg.hip.rotation.set(0, 0, 0);
  leftLeg.knee.rotation.set(0, 0, 0);
  rightLeg.hip.rotation.set(0, 0, 0);
  rightLeg.knee.rotation.set(0, 0, 0);

  const breath = Math.sin(globalT * 2.1 + (rig.id.length * 0.7));
  torso.rotation.x += breath * 0.02;

  switch (pose) {
    case 'walk':
    case 'stand_tired': {
      const slow = pose === 'stand_tired' ? 0.55 : 1.0;
      const ph = globalT * (pose === 'stand_tired' ? 3.2 : 5.4);
      const sw = Math.sin(ph) * (0.48 * slow);
      leftLeg.hip.rotation.x = sw;
      leftLeg.knee.rotation.x = Math.max(0, -sw * 0.7);
      rightLeg.hip.rotation.x = -sw;
      rightLeg.knee.rotation.x = Math.max(0, sw * 0.7);
      leftArm.shoulder.rotation.x = -sw * 0.75;
      rightArm.shoulder.rotation.x = sw * 0.75;
      pelvis.position.y = 0.76 + Math.abs(Math.sin(ph)) * 0.045 * slow;
      if (pose === 'stand_tired') {
        torso.rotation.x = 0.24;
        neck.rotation.x = 0.16;
      }
      break;
    }
    case 'run': {
      const ph = globalT * 9.5;
      const sw = Math.sin(ph) * 0.85;
      leftLeg.hip.rotation.x = sw;
      leftLeg.knee.rotation.x = Math.max(0.1, -sw * 0.9);
      rightLeg.hip.rotation.x = -sw;
      rightLeg.knee.rotation.x = Math.max(0.1, sw * 0.9);
      leftArm.shoulder.rotation.x = -sw * 0.95;
      leftArm.elbow.rotation.x = -0.8;
      rightArm.shoulder.rotation.x = sw * 0.95;
      rightArm.elbow.rotation.x = -0.8;
      torso.rotation.x = 0.22;
      pelvis.position.y = 0.78 + Math.abs(Math.sin(ph)) * 0.09;
      break;
    }
    case 'sit':
    case 'sit_type': {
      pelvis.position.set(0, 0.50, 0);
      leftLeg.hip.rotation.x = -1.48;
      leftLeg.knee.rotation.x = 1.48;
      rightLeg.hip.rotation.x = -1.48;
      rightLeg.knee.rotation.x = 1.48;
      if (pose === 'sit_type') {
        const tap = Math.sin(globalT * 13.0);
        torso.rotation.x = 0.12 + fatigue * 0.22;
        neck.rotation.x = 0.08 + fatigue * 0.1;
        leftArm.shoulder.rotation.set(-0.92 + tap * 0.06, 0.18, 0.08);
        leftArm.elbow.rotation.set(-0.52, 0, 0);
        rightArm.shoulder.rotation.set(-0.92 - tap * 0.06, -0.18, -0.08);
        rightArm.elbow.rotation.set(-0.52, 0, 0);
      } else {
        leftArm.shoulder.rotation.set(-0.4, 0, 0.1);
        rightArm.shoulder.rotation.set(-0.4, 0, -0.1);
      }
      break;
    }
    case 'slump': {
      pelvis.position.set(0, 0.50, 0);
      leftLeg.hip.rotation.x = -1.45;
      leftLeg.knee.rotation.x = 1.42;
      rightLeg.hip.rotation.x = -1.45;
      rightLeg.knee.rotation.x = 1.42;
      torso.rotation.x = 0.28;
      neck.rotation.x = 0.10 + Math.sin(globalT * 1.4) * 0.03;
      leftArm.shoulder.rotation.set(-0.55, 0.1, -0.18);
      rightArm.shoulder.rotation.set(-0.55, -0.1, 0.18);
      break;
    }
    case 'collapse_desk': {
      pelvis.position.set(0, 0.48, 0);
      leftLeg.hip.rotation.x = -1.48;
      leftLeg.knee.rotation.x = 1.46;
      rightLeg.hip.rotation.x = -1.48;
      rightLeg.knee.rotation.x = 1.46;
      torso.rotation.x = 0.96;
      neck.rotation.set(0.18, -0.35, 0.15);
      leftArm.shoulder.rotation.set(-1.35, 0.3, 0.25);
      rightArm.shoulder.rotation.set(-1.35, -0.3, -0.25);
      break;
    }
    case 'sleep': {
      // Lying flat on back along Z axis: head toward -Z pillow, feet toward +Z footboard
      pelvis.position.set(0, 0.57, 0.08);
      pelvis.rotation.set(-Math.PI / 2, 0, 0);
      torso.rotation.x = Math.sin(globalT * 1.6) * 0.022;
      neck.rotation.set(0.18, -0.35, 0);
      leftArm.shoulder.rotation.set(0.05, 0, 0.28);
      rightArm.shoulder.rotation.set(-0.18, 0, -0.22);
      break;
    }
    case 'open_door': {
      const reach = Math.min(1, localT * 1.1);
      torso.rotation.x = 0.14;
      rightArm.shoulder.rotation.set(-1.18 * reach - 0.1, -0.15, -0.05);
      rightArm.elbow.rotation.set(-0.28, 0, 0);
      leftArm.shoulder.rotation.set(0.08, 0, 0.14);
      break;
    }
    case 'shock': {
      const pop = Math.sin(Math.min(1, localT * 3.5) * Math.PI) * 0.08;
      pelvis.position.y = 0.78 + pop;
      torso.rotation.x = -0.16;
      neck.rotation.x = -0.10;
      leftArm.shoulder.rotation.set(-0.95, 0, 0.85);
      leftArm.elbow.rotation.set(-0.55, 0, 0);
      rightArm.shoulder.rotation.set(-0.95, 0, -0.85);
      rightArm.elbow.rotation.set(-0.55, 0, 0);
      break;
    }
    case 'point': {
      rightArm.shoulder.rotation.set(-1.38, -0.12, -0.14);
      rightArm.elbow.rotation.set(-0.1, 0, 0);
      leftArm.shoulder.rotation.set(0.08, 0, 0.16);
      torso.rotation.y = -0.18;
      neck.rotation.y = 0.16;
      break;
    }
    case 'hand_over':
    case 'hold_prop': {
      rightArm.shoulder.rotation.set(-0.88, -0.22, -0.12);
      rightArm.elbow.rotation.set(-0.55, 0, 0);
      leftArm.shoulder.rotation.set(-0.68, 0.2, 0.12);
      leftArm.elbow.rotation.set(-0.48, 0, 0);
      break;
    }
    case 'celebrate': {
      const bounce = Math.abs(Math.sin(globalT * 6.5)) * 0.07;
      pelvis.position.y = 0.76 + bounce;
      leftArm.shoulder.rotation.set(-2.45, 0, -0.78);
      rightArm.shoulder.rotation.set(-2.45, 0, 0.78);
      torso.rotation.x = -0.05;
      break;
    }
    case 'facepalm': {
      rightArm.shoulder.rotation.set(-1.82, 0.35, -0.22);
      rightArm.elbow.rotation.set(-1.25, 0, 0);
      leftArm.shoulder.rotation.set(0.08, 0, 0.12);
      torso.rotation.x = 0.18;
      neck.rotation.x = 0.24;
      break;
    }
    case 'shrug': {
      leftArm.shoulder.rotation.set(-0.32, 0, 0.62);
      leftArm.elbow.rotation.set(-1.0, 0, 0);
      rightArm.shoulder.rotation.set(-0.32, 0, -0.62);
      rightArm.elbow.rotation.set(-1.0, 0, 0);
      neck.rotation.z = 0.12;
      break;
    }
    case 'think': {
      rightArm.shoulder.rotation.set(-1.35, 0.42, -0.1);
      rightArm.elbow.rotation.set(-1.15, 0, 0);
      leftArm.shoulder.rotation.set(-0.5, 0.1, 0.18);
      neck.rotation.set(-0.08, 0.12, 0.08);
      break;
    }
    case 'look_around': {
      neck.rotation.y = Math.sin(globalT * 1.9) * 0.46;
      torso.rotation.y = Math.sin(globalT * 1.0) * 0.15;
      break;
    }
    case 'talk': {
      const g = Math.sin(globalT * 4.2);
      rightArm.shoulder.rotation.set(-0.55 + g * 0.18, -0.15, -0.22);
      rightArm.elbow.rotation.set(-0.65, 0, 0);
      leftArm.shoulder.rotation.set(-0.35 - g * 0.12, 0.12, 0.18);
      leftArm.elbow.rotation.set(-0.45, 0, 0);
      break;
    }
    default: {
      if (fatigue > 0.5) {
        torso.rotation.x = fatigue * 0.18;
        neck.rotation.x = fatigue * 0.12;
      }
      break;
    }
  }

  // Natural deterministic blink cycle (every ~3.4s)
  const blinkPhase = (globalT + rig.id.length * 0.83) % 3.4;
  const blink = blinkPhase > 3.24 ? 1.0 : 0.0;
  const mouthOpen = speaking ? Math.max(0, Math.sin(globalT * 15.0) * 0.5 + 0.35) : 0;
  return { blink, mouthOpen };
}

function shiftHex(hex, delta) {
  const h = (hex || '#3568b8').replace('#', '');
  const n = parseInt(h, 16);
  const r = Math.max(0, Math.min(255, ((n >> 16) & 255) + delta));
  const g = Math.max(0, Math.min(255, ((n >> 8) & 255) + delta));
  const b = Math.max(0, Math.min(255, (n & 255) + delta));
  return (r << 16) | (g << 8) | b;
}
