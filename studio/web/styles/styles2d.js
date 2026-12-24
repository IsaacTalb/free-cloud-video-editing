/**
 * Distinct procedural animated 2D render pipelines for the 5 illustrated/editorial skills:
 *   whiteboard, paint, deadpan, puzzle, editorial.
 * Every style uses its own layout grammar, texture treatment, and animation language —
 * never a flat palette swap or generic icon card.
 */

function wobbleLine(ctx, x1, y1, x2, y2, seed, amp = 2.0, progress = 1.0) {
  const p = Math.max(0, Math.min(1, progress));
  if (p <= 0) return;
  const ex = x1 + (x2 - x1) * p;
  const ey = y1 + (y2 - y1) * p;
  const steps = Math.max(4, Math.floor(Math.hypot(ex - x1, ey - y1) / 20));
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  for (let i = 1; i <= steps; i++) {
    const f = i / steps;
    const wx = x1 + (ex - x1) * f + Math.sin(f * 13 + seed) * amp;
    const wy = y1 + (ey - y1) * f + Math.cos(f * 17 + seed) * amp;
    ctx.lineTo(wx, wy);
  }
  ctx.stroke();
}

export function render2DStyleFrame(ctx, w, h, style, shot, idx, total, localT, globalT, progress) {
  const ease = progress * progress * (3 - 2 * progress);

  if (style === 'whiteboard') {
    // Progressive ink strokes on warm textured paper with blue & orange visual proof
    ctx.fillStyle = '#f5f2e8';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(180,174,158,0.28)';
    ctx.lineWidth = 2;
    for (let y = h * 0.14; y < h * 0.68; y += h * 0.045) {
      ctx.beginPath(); ctx.moveTo(w * 0.07, y); ctx.lineTo(w * 0.93, y); ctx.stroke();
    }
    ctx.strokeStyle = '#d48d7e';
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(w * 0.09, h * 0.10); ctx.lineTo(w * 0.09, h * 0.68); ctx.stroke();

    // Progressive animated stick-diagram proof drawing
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = '#255fe1';
    ctx.lineWidth = Math.max(5, w * 0.011);
    const drawP = Math.min(1, progress * 1.65);
    wobbleLine(ctx, w * 0.18, h * 0.56, w * 0.82, h * 0.56, 1, 2, drawP);
    wobbleLine(ctx, w * 0.18, h * 0.56, w * 0.18, h * 0.24, 2, 2, drawP);

    // Animated curve
    ctx.strokeStyle = '#e56f2a';
    ctx.lineWidth = Math.max(6, w * 0.013);
    ctx.beginPath();
    const steps = 40;
    const maxS = Math.floor(steps * Math.min(1, Math.max(0, (progress - 0.12) * 1.5)));
    for (let i = 0; i <= maxS; i++) {
      const f = i / steps;
      const x = w * (0.2 + f * 0.6);
      const y = h * (0.52 - Math.pow(f, 1.35) * 0.24 + Math.sin(f * 6 + idx) * 0.015);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();

    // Expressive ink stick presenter reacting to the beat
    drawInkPresenter(ctx, w * 0.30, h * 0.44, w * 0.11, globalT, '#1d2430', '#255fe1');
    return;
  }

  if (style === 'paint') {
    // Bold hand-drawn wobble comedy canvas with exaggerated expressive cartoon character
    ctx.fillStyle = '#fcfaf4';
    ctx.fillRect(0, 0, w, h);
    // Floor horizon line
    ctx.strokeStyle = '#1e222b';
    ctx.lineWidth = Math.max(5, w * 0.010);
    wobbleLine(ctx, w * 0.06, h * 0.57, w * 0.94, h * 0.57, idx + Math.floor(globalT * 6), 3.0, 1.0);

    // Exaggerated cartoon speaker bouncing on beat
    const cx = w * 0.5;
    const cy = h * 0.41 + Math.abs(Math.sin(globalT * 5.2)) * -h * 0.018;
    const r = w * 0.19;
    ctx.strokeStyle = '#181c22';
    ctx.lineWidth = Math.max(6, w * 0.013);
    ctx.fillStyle = '#f8d2b2';
    ctx.beginPath();
    ctx.ellipse(cx, cy - r * 0.55, r * 0.62, r * 0.58, Math.sin(globalT * 4) * 0.05, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // Expressive huge cartoon eyes
    for (const sx of [-0.22, 0.22]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(cx + r * sx, cy - r * 0.62, r * 0.17, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#181c22';
      ctx.beginPath();
      ctx.arc(cx + r * sx + Math.sin(globalT * 2) * 5, cy - r * 0.62, r * 0.07, 0, Math.PI * 2);
      ctx.fill();
    }
    // Deadpan or open shock mouth
    const shock = (shot.beat === 'twist' || shot.beat === 'payoff' || idx % 2 === 1);
    ctx.beginPath();
    if (shock) {
      ctx.fillStyle = '#e34d48';
      ctx.ellipse(cx, cy - r * 0.28, r * 0.18, r * 0.13, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.moveTo(cx - r * 0.22, cy - r * 0.28);
      ctx.lineTo(cx + r * 0.22, cy - r * 0.26);
      ctx.stroke();
    }
    // Arms waving
    wobbleLine(ctx, cx - r * 0.2, cy + r * 0.18, cx - r * 0.9, cy - r * (0.1 + Math.sin(globalT * 7) * 0.25), 5, 2.5);
    wobbleLine(ctx, cx + r * 0.2, cy + r * 0.18, cx + r * 0.9, cy - r * (0.2 - Math.sin(globalT * 7) * 0.25), 6, 2.5);
    // Torso & legs
    wobbleLine(ctx, cx, cy + r * 0.04, cx, cy + r * 0.85, 7, 2.0);
    wobbleLine(ctx, cx, cy + r * 0.85, cx - r * 0.35, cy + r * 1.4, 8, 2.0);
    wobbleLine(ctx, cx, cy + r * 0.85, cx + r * 0.35, cy + r * 1.4, 9, 2.0);
    return;
  }

  if (style === 'deadpan') {
    // Classroom essay layout: matte grey-cream board with two side-by-side option cards
    ctx.fillStyle = '#e7e6de';
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = '#30393e';
    ctx.fillRect(w * 0.08, h * 0.16, w * 0.84, h * 0.38);
    ctx.strokeStyle = '#b59c55';
    ctx.lineWidth = Math.max(6, w * 0.01);
    ctx.strokeRect(w * 0.08, h * 0.16, w * 0.84, h * 0.38);

    // Split option comparison animation
    ctx.fillStyle = '#f1efe7';
    ctx.fillRect(w * 0.13, h * 0.21, w * 0.34, h * 0.28 * Math.min(1, progress * 2));
    ctx.fillStyle = '#b59c55';
    ctx.fillRect(w * 0.53, h * 0.21, w * 0.34, h * 0.28 * Math.min(1, Math.max(0, (progress - 0.18) * 2)));

    ctx.fillStyle = '#2b3538';
    ctx.font = `900 ${Math.round(w * 0.055)}px Inter, sans-serif`;
    ctx.textAlign = 'center';
    ctx.fillText('A', w * 0.30, h * 0.36);
    ctx.fillStyle = '#1f2326';
    ctx.fillText('B', w * 0.70, h * 0.36);

    // Host silhouette below board
    drawInkPresenter(ctx, w * 0.5, h * 0.62, w * 0.09, globalT, '#2b3538', '#b59c55');
    return;
  }

  if (style === 'puzzle') {
    // Navy blueprint logic lab: intuitive trap vs animated proof
    ctx.fillStyle = '#0e1d3d';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(130,195,255,0.14)';
    ctx.lineWidth = 1.5;
    const step = w * 0.06;
    for (let x = 0; x < w; x += step) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
    }
    for (let y = 0; y < h; y += step) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    }

    // Two crisp framed test chambers
    const boxY = h * 0.19;
    const boxH = h * 0.42;
    ctx.strokeStyle = '#6ba8e5';
    ctx.lineWidth = 4;
    ctx.strokeRect(w * 0.08, boxY, w * 0.39, boxH);
    ctx.strokeStyle = '#ffc246';
    ctx.strokeRect(w * 0.53, boxY, w * 0.39, boxH);

    // Left: trap oscillating wrong
    const trapY = boxY + boxH * (0.35 + Math.sin(globalT * 3.5) * 0.22);
    ctx.fillStyle = '#e35e54';
    ctx.beginPath(); ctx.arc(w * 0.275, trapY, w * 0.055, 0, Math.PI * 2); ctx.fill();

    // Right: proof converging cleanly
    const proofY = boxY + boxH * (0.72 - ease * 0.38);
    ctx.fillStyle = '#4be3a8';
    ctx.beginPath(); ctx.arc(w * 0.725, proofY, w * 0.055, 0, Math.PI * 2); ctx.fill();

    ctx.fillStyle = '#eaf5ff';
    ctx.font = `bold ${Math.round(w * 0.036)}px Inter, sans-serif`;
    ctx.textAlign = 'center';
    ctx.fillText('TRAP', w * 0.275, boxY + h * 0.045);
    ctx.fillStyle = '#ffc246';
    ctx.fillText('PROOF', w * 0.725, boxY + h * 0.045);
    return;
  }

  // 'editorial': paper collage, yellow highlights, verified animated bar chart
  ctx.fillStyle = '#ede6d4';
  ctx.fillRect(0, 0, w, h);
  // Layered collage paper card
  ctx.save();
  ctx.translate(w * 0.5, h * 0.41);
  ctx.rotate(-0.025 + Math.sin(idx) * 0.015);
  ctx.fillStyle = '#f9f6ee';
  ctx.shadowColor = 'rgba(0,0,0,0.18)';
  ctx.shadowBlur = 24;
  ctx.shadowOffsetY = 12;
  ctx.fillRect(-w * 0.39, -h * 0.24, w * 0.78, h * 0.48);
  ctx.restore();

  // Animated yellow highlighter sweep bar
  ctx.fillStyle = '#e9cb25';
  ctx.fillRect(w * 0.14, h * 0.21, w * 0.72 * Math.min(1, progress * 1.9), h * 0.048);

  // Match-cut data comparison bars
  const vals = [0.36, 0.78, 0.54, 0.92];
  for (let i = 0; i < vals.length; i++) {
    const bx = w * (0.19 + i * 0.17);
    const bh = h * 0.24 * vals[i] * ease;
    ctx.fillStyle = i === 3 ? '#d94d3b' : '#262d38';
    ctx.fillRect(bx, h * 0.57 - bh, w * 0.11, bh);
  }
  ctx.strokeStyle = '#262d38';
  ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(w * 0.16, h * 0.57); ctx.lineTo(w * 0.84, h * 0.57); ctx.stroke();
}

function drawInkPresenter(ctx, x, y, r, t, ink, accent) {
  ctx.save();
  ctx.strokeStyle = ink;
  ctx.lineWidth = Math.max(4, r * 0.12);
  ctx.lineCap = 'round';
  ctx.fillStyle = '#f8f5ec';
  ctx.beginPath(); ctx.arc(x, y - r * 0.8, r * 0.45, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x, y - r * 0.35); ctx.lineTo(x, y + r * 0.65); ctx.stroke();
  ctx.strokeStyle = accent;
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + r * 0.72, y - r * (0.25 + Math.sin(t * 4) * 0.18)); ctx.stroke();
  ctx.strokeStyle = ink;
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - r * 0.55, y + r * 0.28); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x, y + r * 0.65); ctx.lineTo(x - r * 0.35, y + r * 1.25); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x, y + r * 0.65); ctx.lineTo(x + r * 0.35, y + r * 1.25); ctx.stroke();
  ctx.restore();
}
