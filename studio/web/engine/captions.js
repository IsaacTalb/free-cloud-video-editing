/**
 * Mobile-first 9:16 caption compositor.
 * - Clean safe-zone positioning (no overlap with bottom Shorts UI or top notch)
 * - Speech-timed chunk highlighting when caption_chunks are supplied
 * - Zero generic progress bars or ugly boxy chrome on cinematic storytime shots
 */
export function drawCaptions(ctx, width, height, shot, globalTime, shotLocalTime, style) {
  const rawText = (shot.caption !== undefined ? shot.caption : shot.narration) || '';
  const text = String(rawText).trim();
  const isSilent = Boolean(shot.is_silent_beat);
  const cinematic = style === 'blocky' || style === 'noir' || style === 'hybrid' || style === 'parallax';

  // Subtle top filmic safe vignette only for cinematic shots (no bars/badges cluttering frame)
  if (cinematic) {
    const botGrad = ctx.createLinearGradient(0, height * 0.68, 0, height);
    botGrad.addColorStop(0, 'rgba(0,0,0,0)');
    botGrad.addColorStop(1, 'rgba(5,8,14,0.62)');
    ctx.fillStyle = botGrad;
    ctx.fillRect(0, height * 0.68, width, height * 0.32);
  }

  // Silence hold beats show no loud caption box — keep the reaction frame pure!
  if (isSilent || !text || text === '...') {
    return;
  }

  // Pick speech-timed active phrase if available
  let display = text;
  let activeWordIdx = -1;
  const chunks = Array.isArray(shot.caption_chunks) ? shot.caption_chunks : [];
  if (chunks.length > 0) {
    const hit = chunks.find((c) => globalTime >= c.start - 0.04 && globalTime <= c.end + 0.14);
    if (hit) {
      display = hit.text;
      const ws = display.split(/\s+/);
      const frac = Math.max(0, Math.min(0.999, (globalTime - hit.start) / Math.max(0.1, hit.end - hit.start)));
      activeWordIdx = Math.floor(frac * ws.length);
    } else if (globalTime < chunks[0].start) {
      // Wait cleanly for the narrator to start speaking
      return;
    } else {
      const prior = chunks.filter(c => c.end < globalTime).pop();
      if (!prior || globalTime > prior.end + 0.35) return;
      display = prior.text;
    }
  } else {
    // Fallback chunking if caption_chunks haven't been attached
    const words = text.split(/\s+/);
    if (words.length > 7) {
      const perChunk = 5;
      const count = Math.ceil(words.length / perChunk);
      const progress = Math.max(0, Math.min(0.999, shotLocalTime / Math.max(0.2, shot.duration - (shot.hold_tail || 0))));
      const ci = Math.min(count - 1, Math.floor(progress * count));
      display = words.slice(ci * perChunk, (ci + 1) * perChunk).join(' ');
    }
  }

  ctx.save();
  const fontSize = Math.round(width * (display.length > 28 ? 0.056 : 0.068));
  ctx.font = `900 ${fontSize}px Inter, "DejaVu Sans", sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  const maxLineW = width * 0.82;
  const lines = wrapWords(ctx, display, maxLineW).slice(0, 3);
  const lineH = fontSize * 1.24;
  const centerY = height * 0.785;
  const startY = centerY - ((lines.length - 1) * lineH) / 2;

  if (style === 'stickman-pop') {
    const pillW=Math.min(width*.92,Math.max(...lines.map(line=>ctx.measureText(line).width))+width*.085);
    const pillH=lines.length*lineH+height*.020;
    ctx.fillStyle='#fff8e8';ctx.strokeStyle='#d3bea2';ctx.lineWidth=Math.max(1,width*.0025);
    ctx.beginPath();ctx.roundRect((width-pillW)/2,centerY-pillH/2,pillW,pillH,width*.027);
    ctx.fill();ctx.stroke();
  }
  const isLightPaper = style === 'whiteboard' || style === 'paint' || style === 'editorial' || style === 'deadpan' || style === 'stickman' || style === 'stickman-pop';
  const strokeColor = isLightPaper ? 'rgba(255,255,255,0.92)' : 'rgba(8,10,16,0.95)';
  const fillColor = isLightPaper ? '#1b2029' : '#fffaf0';
  const hiColor = style === 'editorial' ? '#1b2029' : '#ffd55e';

  let runningWord = 0;
  for (let li = 0; li < lines.length; li++) {
    const line = lines[li];
    const y = startY + li * lineH;
    const words = line.split(/\s+/);

    if (style === 'editorial') {
      const tw = ctx.measureText(line).width + 32;
      ctx.fillStyle = '#f2d335';
      ctx.fillRect((width - tw) / 2, y - lineH * 0.44, tw, lineH * 0.88);
    }

    if (activeWordIdx >= 0 && style !== 'editorial' && !style.startsWith('stickman')) {
      // Draw per-word highlight cleanly centered
      const spaceW = ctx.measureText(' ').width;
      const totalW = words.reduce((acc, w) => acc + ctx.measureText(w).width, 0) + spaceW * Math.max(0, words.length - 1);
      let cursorX = (width - totalW) / 2;
      for (let wi = 0; wi < words.length; wi++) {
        const w = words[wi];
        const ww = ctx.measureText(w).width;
        const cx = cursorX + ww / 2;
        ctx.lineJoin = 'round';
        ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.2));
        ctx.strokeStyle = strokeColor;
        ctx.strokeText(w, cx, y);
        ctx.fillStyle = runningWord === activeWordIdx ? hiColor : fillColor;
        ctx.fillText(w, cx, y);
        cursorX += ww + spaceW;
        runningWord++;
      }
    } else {
      ctx.lineJoin = 'round';
      ctx.lineWidth = (style === 'editorial' || style === 'stickman-pop') ? 0 : Math.max(6, Math.round(fontSize * 0.2));
      if (ctx.lineWidth > 0) {
        ctx.strokeStyle = strokeColor;
        ctx.strokeText(line, width / 2, y);
      }
      ctx.fillStyle = fillColor;
      ctx.fillText(line, width / 2, y);
    }
  }

  ctx.restore();
}

function wrapWords(ctx, text, maxWidth) {
  const words = text.split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = '';
  for (const w of words) {
    const cand = cur ? `${cur} ${w}` : w;
    if (cur && ctx.measureText(cand).width > maxWidth) {
      lines.push(cur);
      cur = w;
    } else {
      cur = cand;
    }
  }
  if (cur) lines.push(cur);
  return lines;
}
