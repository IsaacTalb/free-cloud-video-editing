/** Five narrative-aware original canvas treatments. All quantities/labels come from the shot. */
import { shotSubjects, shotAction, clearWords, explicitNumbers, textFit, drawSubject } from './subjects.js';

function round(ctx,x,y,w,h,r,fill,stroke=null,line=2){
  ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill();
  if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=line;ctx.stroke();}
}
function stroke(ctx,pts,color,width=2){
  ctx.beginPath();pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
  ctx.strokeStyle=color;ctx.lineWidth=width;ctx.lineCap='round';ctx.lineJoin='round';ctx.stroke();
}
function arrow(ctx,x,y,w,dir,color,p){
  const len=w*Math.max(.1,p);ctx.save();ctx.translate(x,y);ctx.scale(dir,1);
  stroke(ctx,[[-len/2,0],[len/2,0]],color,Math.max(3,w*.09));
  stroke(ctx,[[len/2-w*.18,-w*.13],[len/2,0],[len/2-w*.18,w*.13]],color,Math.max(3,w*.08));ctx.restore();
}
function note(ctx,t,x,y,w,h,fill,ink,size){
  round(ctx,x,y,w,h,8,fill);textFit(ctx,t,x+w/2,y+h/2,w*.88,size,3,ink);
}
function dotPaper(ctx,w,h,color){
  ctx.fillStyle=color;
  for(let x=w*.05;x<w*.98;x+=w*.055)for(let y=h*.06;y<h*.68;y+=w*.055){ctx.globalAlpha=.18;ctx.fillRect(x,y,1.5,1.5);}
  ctx.globalAlpha=1;
}
function stageSubjects(ctx,w,h,subjects,action,style,p,t){
  const colors={
    whiteboard:['#255fe1','#243341'], paint:['#e34d48','#181c22'],
    deadpan:['#b59c55','#263036'], puzzle:['#ffc246','#c7d9ec'],
    editorial:['#e9cb25','#263039'],
  }[style];
  const [accent,ink]=colors,items=subjects.slice(0,2),n=items.length;
  if(!n)return false;
  const center=style==='deadpan'?.335:(style==='editorial'?.4:.395);
  const size=w*(n===1?.63:.38);
  for(let i=0;i<n;i++){
    let x=w*(n===1?.5:(i===0?.29:.71)),y=h*center;
    const motion=Math.sin(t*4.0+i)*.019*h;
    if(action==='motion')x+=(i===0?-1:1)*w*.035*Math.sin(t*3);
    if(action==='impact')y+=Math.abs(motion)*2;
    if(action==='reveal')y-=h*.035*(1-p);
    if(style==='paint')y+=motion*.45;
    // Hand-drawn stage stays uncluttered; focal objects replace the repetitive generic presenter.
    ctx.save();
    if(style==='whiteboard'){const a=Math.max(.10,Math.min(1,p*1.9-i*.18));ctx.globalAlpha=a;}
    drawSubject(ctx,items[i].key,x,y,size,accent,ink,t+i*.23,style==='whiteboard');
    ctx.restore();
    if(style!=='paint'){
      const labelY=(center+.15)*h;
      textFit(ctx,items[i].label,x,labelY,w*(n===1?.62:.35),w*.044,1,style==='puzzle'?'#eaf5ff':'#30383a');
    }
  }
  if(n===2&&style!=='deadpan'){
    if(action==='exchange'||action==='motion'||action==='reveal')arrow(ctx,w*.5,h*center,w*.09,1,accent,p);
    if(action==='question')textFit(ctx,'?',w*.5,h*center,w*.12,w*.085,1,accent);
  }
  return true;
}

export function render2DStyleFrame(ctx,w,h,style,shot,idx,total,localT,globalT,progress) {
  const p=Math.max(0,Math.min(1,progress)),ease=p*p*(3-2*p);
  const subjects=shotSubjects(shot),action=shotAction(shot);
  ctx.textBaseline='middle';

  if(style==='whiteboard'){
    ctx.fillStyle='#faf7ed';ctx.fillRect(0,0,w,h);dotPaper(ctx,w,h,'#a89e8c');
    stroke(ctx,[[w*.08,h*.10],[w*.08,h*.66]],'#dc9b8f',2);
    const noteLabel=action==='question'?'QUESTION':'ILLUSTRATION';
    textFit(ctx,noteLabel,w*.51,h*.145,w*.75,w*.038,1,'#536370');
    round(ctx,w*.12,h*.20,w*.81,h*.39,9,'#fffdf3','#d9d4c6');
    if(!stageSubjects(ctx,w,h,subjects,action,style,ease,globalT))
      textFit(ctx,clearWords(shot),w*.52,h*.40,w*.70,w*.061,4,'#243341');
    ctx.globalAlpha=Math.min(1,p*2);stroke(ctx,[[w*.18,h*.62],[w*(.18+.66*ease),h*.62]],'#255fe1',w*.009);
    ctx.globalAlpha=1;return;
  }

  if(style==='paint'){
    ctx.fillStyle='#fffaf1';ctx.fillRect(0,0,w,h);
    const horizon=h*.57;ctx.fillStyle='#f4e7d5';ctx.fillRect(0,horizon,w,h*.12);
    stroke(ctx,[[w*.04,horizon],[w*.31,horizon+3],[w*.57,horizon-2],[w*.94,horizon+2]],'#22272e',w*.007);
    for(let i=0;i<5;i++){
      const shift=w*.015*Math.sin(idx+i);
      stroke(ctx,[[w*(.1+i*.17)+shift,horizon+8],[w*(.15+i*.17)+shift,horizon+35]],'#e0c8a8',2);
    }
    if(!stageSubjects(ctx,w,h,subjects,action,style,ease,globalT)){
      note(ctx,clearWords(shot),w*.11,h*.25,w*.78,h*.27,'#fffdf7','#22272e',w*.062);
    }
    // Brief visual punctuation, without fabricated props or persistent UI chrome.
    if(['impact','reveal','question'].includes(action)){
      const symbol=action==='question'?'?':'!';
      ctx.save();ctx.translate(w*.81,h*.225);ctx.rotate(-.13);
      textFit(ctx,symbol,0,0,w*.14,w*.11,1,'#e34d48');ctx.restore();
    }
    return;
  }

  if(style==='deadpan'){
    ctx.fillStyle='#e7e6de';ctx.fillRect(0,0,w,h);
    round(ctx,w*.055,h*.145,w*.89,h*.485,8,'#30393e','#ae9f6e',w*.008);
    const xs=subjects.length>1?[.115,.525]:[.115];
    for(const x of xs)round(ctx,w*x,h*.196,w*(xs.length>1?.36:.77),h*.323,5,'#f5f1e5','#b59c55',2);
    if(!stageSubjects(ctx,w,h,subjects,action,style,ease,globalT))
      textFit(ctx,clearWords(shot),w*.5,h*.365,w*.65,w*.062,4,'#30393e');
    // Neutral presenter reacts below the material instead of inventing A/B comparisons.
    drawSubject(ctx,'person',w*.5,h*.575,w*.19,'#b59c55','#253035',globalT);
    return;
  }

  if(style==='puzzle'){
    ctx.fillStyle='#0e1d3d';ctx.fillRect(0,0,w,h);
    const step=w*.06;ctx.strokeStyle='rgba(130,195,255,0.15)';ctx.lineWidth=1.2;
    for(let x=0;x<w;x+=step){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h*.68);ctx.stroke();}
    for(let y=0;y<h*.68;y+=step){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();}
    textFit(ctx,action==='question'?'QUESTION':'GIVEN IN THE SCRIPT',w*.5,h*.145,w*.84,w*.039,1,'#b5d8fa');
    if(subjects.length>1){
      round(ctx,w*.08,h*.21,w*.41,h*.38,7,'#192d4b','#6ba8e5',3);
      round(ctx,w*.51,h*.21,w*.41,h*.38,7,'#192d4b','#ffc246',3);
    }else round(ctx,w*.08,h*.21,w*.84,h*.38,7,'#192d4b','#6ba8e5',3);
    if(!stageSubjects(ctx,w,h,subjects,action,style,ease,globalT))
      textFit(ctx,clearWords(shot),w*.5,h*.40,w*.70,w*.063,4,'#eaf5ff');
    textFit(ctx,'SCHEMATIC  /  NOT A PROOF',w*.5,h*.638,w*.85,w*.027,1,'#9bb6d5');
    return;
  }

  // Documentary collage. Absolute numbers are copied verbatim; no invented comparison bars.
  ctx.fillStyle='#eee7d7';ctx.fillRect(0,0,w,h);
  for(let i=0;i<7;i++)round(ctx,w*.06,h*(.17+i*.06),w*(.18+i%3*.11),h*.012,2,'#d9cfbe');
  ctx.save();ctx.translate(w*.5,h*.39);ctx.rotate(-.018);ctx.shadowColor='rgba(40,30,15,.15)';ctx.shadowBlur=18;ctx.shadowOffsetY=7;
  round(ctx,-w*.39,-h*.23,w*.78,h*.47,3,'#fffdf5');ctx.restore();
  ctx.fillStyle='#ecd241';ctx.fillRect(w*.14,h*.20,w*.72*Math.min(1,p*2),h*.026);
  const numbers=explicitNumbers(shot);
  if(numbers.length){
    textFit(ctx,numbers[0],w*.50,h*.34,w*.68,w*.15,1,'#27313a');
    textFit(ctx,clearWords(shot,11),w*.5,h*.48,w*.66,w*.051,3,'#27313a');
    textFit(ctx,'AS STATED IN SCRIPT',w*.5,h*.59,w*.72,w*.027,1,'#72664d');
  }else if(!stageSubjects(ctx,w,h,subjects,action,style,ease,globalT)){
    textFit(ctx,clearWords(shot),w*.5,h*.40,w*.68,w*.062,4,'#27313a');
  }
}
