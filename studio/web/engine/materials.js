/**
 * Procedural PBR CanvasTexture library (100% offline, deterministic, original).
 */
import * as THREE from '../vendor/three.module.min.js';

function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

function hash2(x, y, seed = 1) {
  const n = Math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453;
  return n - Math.floor(n);
}

function toTexture(canvas, repeatX = 1, repeatY = 1, isColor = true) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  if (isColor) tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

export function woodFloorTexture(base = '#9a6d48', plankCount = 8, repeatX = 2, repeatY = 2) {
  const c = makeCanvas(512, 512);
  const ctx = c.getContext('2d');
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 512, 512);
  const ph = 512 / plankCount;
  for (let row = 0; row < plankCount; row++) {
    const shade = (hash2(row, 1, 7) - 0.5) * 26;
    ctx.fillStyle = shiftColor(base, shade);
    ctx.fillRect(0, row * ph, 512, ph);
    // Fine grain lines
    ctx.strokeStyle = 'rgba(42,24,12,0.14)';
    ctx.lineWidth = 1.5;
    for (let g = 0; g < 10; g++) {
      const gy = row * ph + 3 + (g / 10) * (ph - 6);
      ctx.beginPath();
      ctx.moveTo(0, gy);
      for (let x = 0; x <= 512; x += 32) {
        ctx.lineTo(x, gy + Math.sin(x * 0.02 + row * 1.7 + g) * 2.2);
      }
      ctx.stroke();
    }
    // Seam horizontal
    ctx.fillStyle = 'rgba(30,18,10,0.42)';
    ctx.fillRect(0, row * ph, 512, 2);
    // Seam vertical staggered
    const vx = Math.floor(((row * 173 + 90) % 440) + 36);
    ctx.fillRect(vx, row * ph, 2, ph);
  }
  return toTexture(c, repeatX, repeatY, true);
}

export function plasterWallTexture(base = '#d8d2c7', stripe = null, repeatX = 2, repeatY = 1) {
  const c = makeCanvas(512, 512);
  const ctx = c.getContext('2d');
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 512, 512);
  if (stripe) {
    ctx.fillStyle = stripe;
    for (let x = 0; x < 512; x += 64) {
      ctx.fillRect(x, 0, 26, 512);
    }
  }
  // Subtle stucco speckles
  for (let i = 0; i < 1800; i++) {
    const x = hash2(i, 3, 11) * 512;
    const y = hash2(i, 5, 13) * 512;
    const a = 0.02 + hash2(i, 9, 17) * 0.04;
    ctx.fillStyle = i % 2 === 0 ? `rgba(255,255,255,${a})` : `rgba(20,20,28,${a})`;
    ctx.fillRect(x, y, 3, 3);
  }
  return toTexture(c, repeatX, repeatY, true);
}

export function brickTexture(base = '#9a5846', mortar = '#d2c8b8', repeatX = 3, repeatY = 2) {
  const c = makeCanvas(512, 512);
  const ctx = c.getContext('2d');
  ctx.fillStyle = mortar;
  ctx.fillRect(0, 0, 512, 512);
  const rows = 10;
  const cols = 4;
  const bh = 512 / rows;
  const bw = 512 / cols;
  for (let r = 0; r < rows; r++) {
    const off = (r % 2) * (bw * 0.5);
    for (let col = -1; col <= cols; col++) {
      const shade = (hash2(col + 5, r, 21) - 0.5) * 34;
      ctx.fillStyle = shiftColor(base, shade);
      ctx.fillRect(col * bw + off + 3, r * bh + 3, bw - 6, bh - 6);
    }
  }
  return toTexture(c, repeatX, repeatY, true);
}

export function tileFloorTexture(a = '#dfd9ce', b = '#cbc2b2', repeatX = 4, repeatY = 4) {
  const c = makeCanvas(256, 256);
  const ctx = c.getContext('2d');
  const s = 64;
  for (let y = 0; y < 4; y++) {
    for (let x = 0; x < 4; x++) {
      ctx.fillStyle = (x + y) % 2 === 0 ? a : b;
      ctx.fillRect(x * s, y * s, s, s);
      ctx.strokeStyle = 'rgba(0,0,0,0.12)';
      ctx.lineWidth = 2;
      ctx.strokeRect(x * s + 1, y * s + 1, s - 2, s - 2);
    }
  }
  return toTexture(c, repeatX, repeatY, true);
}

export function fabricTexture(base = '#477694', stripe = '#5c91b2', repeatX = 2, repeatY = 2) {
  const c = makeCanvas(256, 256);
  const ctx = c.getContext('2d');
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 256, 256);
  ctx.fillStyle = stripe;
  for (let y = 0; y < 256; y += 32) {
    ctx.globalAlpha = 0.25;
    ctx.fillRect(0, y, 256, 12);
  }
  ctx.globalAlpha = 0.08;
  for (let i = 0; i < 256; i += 4) {
    ctx.fillStyle = '#000';
    ctx.fillRect(i, 0, 1, 256);
    ctx.fillRect(0, i, 256, 1);
  }
  ctx.globalAlpha = 1;
  return toTexture(c, repeatX, repeatY, true);
}

export function asphaltTexture(repeatX = 4, repeatY = 4) {
  const c = makeCanvas(512, 512);
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#363b42';
  ctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 5000; i++) {
    const x = hash2(i, 1, 31) * 512;
    const y = hash2(i, 2, 37) * 512;
    const l = Math.floor(42 + hash2(i, 3, 41) * 32);
    ctx.fillStyle = `rgb(${l},${l + 2},${l + 6})`;
    ctx.fillRect(x, y, 2, 2);
  }
  return toTexture(c, repeatX, repeatY, true);
}

export function signTexture(text, bg = '#1e2c44', fg = '#fff4d4', accent = '#f5b841', sub = '') {
  const c = makeCanvas(512, 192);
  const ctx = c.getContext('2d');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 512, 192);
  ctx.strokeStyle = accent;
  ctx.lineWidth = 10;
  ctx.strokeRect(10, 10, 492, 172);
  ctx.fillStyle = accent;
  ctx.fillRect(24, 24, 464, 10);
  ctx.fillStyle = fg;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const clean = String(text || 'EXCHANGE').slice(0, 24);
  ctx.font = clean.length > 14 ? 'bold 42px Inter, DejaVu Sans, sans-serif' : 'bold 54px Inter, DejaVu Sans, sans-serif';
  ctx.fillText(clean, 256, sub ? 88 : 102);
  if (sub) {
    ctx.fillStyle = accent;
    ctx.font = 'bold 26px Inter, DejaVu Sans, sans-serif';
    ctx.fillText(String(sub).slice(0, 28), 256, 140);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function monitorScreenTexture(mode = 'game', time = 0) {
  const c = makeCanvas(512, 288);
  const ctx = c.getContext('2d');
  if (mode === 'off') {
    ctx.fillStyle = '#0c0f15';
    ctx.fillRect(0, 0, 512, 288);
    ctx.fillStyle = '#18202c';
    ctx.fillRect(0, 0, 180, 288);
  } else {
    // Crisp stylized sci-fi racing/arena game frame (no copyrighted UI)
    const grd = ctx.createLinearGradient(0, 0, 0, 288);
    grd.addColorStop(0, '#10254b');
    grd.addColorStop(0.55, '#1d5d8c');
    grd.addColorStop(1, '#36d6ff');
    ctx.fillStyle = grd;
    ctx.fillRect(0, 0, 512, 288);

    // Moving horizon grid
    const shift = (time * 80) % 40;
    ctx.strokeStyle = 'rgba(130,245,255,0.45)';
    ctx.lineWidth = 2;
    for (let y = 155; y < 288; y += 22) {
      const yy = 155 + ((y - 155 + shift * 0.4) % 133);
      ctx.beginPath();
      ctx.moveTo(0, yy);
      ctx.lineTo(512, yy);
      ctx.stroke();
    }
    for (let x = -4; x <= 4; x++) {
      ctx.beginPath();
      ctx.moveTo(256 + x * 24, 150);
      ctx.lineTo(256 + x * 130, 288);
      ctx.stroke();
    }
    // Neon sun
    ctx.fillStyle = '#ff9d4a';
    ctx.beginPath();
    ctx.arc(256, 118, 42, 0, Math.PI * 2);
    ctx.fill();
    // Stylized player craft silhouette
    const bob = Math.sin(time * 4.5) * 8;
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.moveTo(256 + Math.sin(time * 2.1) * 36, 198 + bob);
    ctx.lineTo(222 + Math.sin(time * 2.1) * 36, 248 + bob);
    ctx.lineTo(290 + Math.sin(time * 2.1) * 36, 248 + bob);
    ctx.closePath();
    ctx.fill();
    // Top minimal HUD bars
    ctx.fillStyle = 'rgba(10,18,32,0.58)';
    ctx.fillRect(16, 14, 140, 20);
    ctx.fillStyle = '#4bf59c';
    ctx.fillRect(20, 18, 108, 12);
    ctx.fillStyle = 'rgba(10,18,32,0.58)';
    ctx.fillRect(390, 14, 106, 20);
    ctx.fillStyle = '#ffd15c';
    ctx.fillRect(396, 18, 72, 12);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function clockTexture(label = '04:17') {
  const c = makeCanvas(256, 128);
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#0d1016';
  ctx.fillRect(0, 0, 256, 128);
  ctx.fillStyle = '#ff4b4b';
  ctx.font = 'bold 68px monospace';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(String(label).slice(0, 8), 128, 68);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function contractTexture() {
  const c = makeCanvas(256, 320);
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#f8f2e2';
  ctx.fillRect(0, 0, 256, 320);
  ctx.strokeStyle = '#c2b59b';
  ctx.lineWidth = 6;
  ctx.strokeRect(8, 8, 240, 304);
  ctx.fillStyle = '#252a34';
  ctx.font = 'bold 26px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('SLEEP', 128, 52);
  ctx.fillText('CONTRACT', 128, 82);
  ctx.fillStyle = '#6c727f';
  for (let y = 118; y < 230; y += 22) {
    ctx.fillRect(34, y, 188, 6);
  }
  ctx.strokeStyle = '#b9372c';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(42, 272);
  ctx.bezierCurveTo(85, 242, 125, 286, 206, 254);
  ctx.stroke();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function blueprintGridTexture() {
  const c = makeCanvas(512, 512);
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#112548';
  ctx.fillRect(0, 0, 512, 512);
  ctx.strokeStyle = 'rgba(130, 195, 255, 0.16)';
  ctx.lineWidth = 1.5;
  for (let i = 0; i <= 512; i += 32) {
    ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 512); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(512, i); ctx.stroke();
  }
  ctx.strokeStyle = 'rgba(160, 215, 255, 0.34)';
  ctx.lineWidth = 2.5;
  for (let i = 0; i <= 512; i += 128) {
    ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 512); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(512, i); ctx.stroke();
  }
  return toTexture(c, 3, 3, true);
}

export function shiftColor(hex, delta) {
  const h = hex.replace('#', '');
  const n = parseInt(h, 16);
  const r = Math.max(0, Math.min(255, ((n >> 16) & 255) + delta));
  const g = Math.max(0, Math.min(255, ((n >> 8) & 255) + delta));
  const b = Math.max(0, Math.min(255, (n & 255) + delta));
  return `rgb(${Math.round(r)},${Math.round(g)},${Math.round(b)})`;
}
