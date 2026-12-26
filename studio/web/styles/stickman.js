/**
 * Original, offline stick-figure staging for 9:16 voice-first stories.
 * Inspired by the MIT Stickman Video Director's line-art, colorful and CRT
 * code-engine direction; no upstream videos, samples or generation APIs.
 * Deterministic normalized coordinates, readable silhouette, action-led poses.
 */
import { shotSubjects, shotAction, drawSubject } from './subjects.js';

const THEMES={
  stickman:{bg:'#fdfcf9',floor:'#f0eee8',line:'#24292e',face:'#fffefa',accent:'#d7a834',secondary:'#62819c',soft:'#e8e5de',screen:false},
  'stickman-pop':{bg:'#ffedf3',floor:'#f8d6bd',line:'#312745',face:'#fff8e8',accent:'#eb556c',secondary:'#46a8a5',soft:'#f6bfbc',screen:false},
  'stickman-retro':{bg:'#17252a',floor:'#26363a',line:'#ebefdb',face:'#234448',accent:'#f0b961',secondary:'#67c7b5',soft:'#344b4c',screen:true},
};
const clamp=x=>Math.max(0,Math.min(1,x));
const ease=x=>{x=clamp(x);return x*x*(3-2*x);};
function line(c,points,color,width=3){
  c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
  c.strokeStyle=color;c.lineWidth=width;c.lineJoin='round';c.lineCap='round';c.stroke();
}
function ellipse(c,x,y,rx,ry,fill,stroke=null,width=2){
  c.beginPath();c.ellipse(x,y,rx,ry,0,0,Math.PI*2);
  c.fillStyle=fill;c.fill();if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke();}
}
function box(c,x,y,w,h,fill,stroke=null,r=6){
  c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=fill;c.fill();
  if(stroke){c.strokeStyle=stroke;c.lineWidth=2.5;c.stroke();}
}
function environment(c,theme,location,shot){
  c.fillStyle=theme.bg;c.fillRect(0,0,360,640);
  // Sparse scene architecture is motivated by the shot location, never a generic flat presenter backdrop.
  c.fillStyle=theme.floor;c.fillRect(0,416,360,224);
  line(c,[[0,416],[360,416]],theme.soft,2);
  if(theme.screen){
    for(let y=0;y<408;y+=32)line(c,[[0,y],[360,y]],theme.soft,.5);
  }
  if(location==='street'||location==='town_plaza'){
    for(let i=0;i<5;i++){let x=8+i*73,h=70+((i*41)%80);box(c,x,408-h,59,h,theme.soft,null,1);
      for(let j=0;j<2;j++)box(c,x+9+j*21,420-h,11,15,theme.bg,null,1);}
    line(c,[[12,432],[71,432],[90,432]],theme.accent,3);
    line(c,[[242,432],[305,432],[324,432]],theme.accent,3);
  }else if(location==='school'||location==='classroom'){
    box(c,39,116,282,113,theme.floor,theme.soft,4);
    line(c,[[52,214],[309,214]],theme.secondary,2);
    box(c,66,230,230,7,theme.soft,null,2);
  }else if(location==='shop'){
    // A readable storefront is part of the set, rather than a shop icon hovering beside a person.
    box(c,182,154,151,262,theme.floor,theme.soft,5);
    box(c,175,145,165,38,theme.accent,null,5);
    for(let i=0;i<5;i++)box(c,180+i*32,179,30,22,i%2?theme.face:theme.accent,null,4);
    box(c,196,220,58,99,theme.bg,theme.secondary,4);
    line(c,[[225,221],[225,319]],theme.soft,2);line(c,[[197,269],[254,269]],theme.soft,2);
    box(c,267,234,51,182,theme.bg,theme.secondary,4);
    ellipse(c,307,329,3,3,theme.accent);
    line(c,[[182,416],[337,416]],theme.secondary,2);
  }else{
    box(c,238,116,83,91,theme.floor,theme.soft,5);
    line(c,[[279,116],[279,207]],theme.soft,2);line(c,[[238,161],[321,161]],theme.soft,2);
    if(location==='bedroom'||location==='dorm'){
      box(c,20,319,122,68,theme.soft,null,5);
      box(c,25,324,117,33,theme.floor,theme.soft,6);
    }
  }
}
function gesture(pose,action,p,t){
  const cycle=Math.sin(t*8),slow=Math.sin(t*3);
  if(['walk','run'].includes(pose))return {legs:[cycle*23,-cycle*23],hands:[[-22+cycle*12,-81],[22-cycle*12,-81]],lean:pose==='run'?.12:.045};
  if(pose==='shock'||action==='impact')return {legs:[-10,10],hands:[[-40,-143],[40,-143]],lean:-.08};
  if(pose==='hand_over'||pose==='hold_prop'||action==='exchange')return {legs:[-6,9],hands:[[-25,-85],[72,-117]],lean:.05};
  if(pose==='sit_type')return {legs:[-4,16],hands:[[43,-110+cycle*2],[58,-110-cycle*2]],lean:.08,sit:true};
  if(pose==='think'||action==='question')return {legs:[-5,6],hands:[[-16,-139],[25,-87]],lean:-.035};
  if(['point','wave','talk'].includes(pose))return {legs:[-7,7],hands:[[-30,-82],[45,-125+slow*5]],lean:0};
  if(pose==='shrug')return {legs:[-8,8],hands:[[-42,-111],[42,-111]],lean:0};
  if(pose==='slump'||pose==='stand_tired')return {legs:[-5,5],hands:[[-23,-68],[23,-68]],lean:.12,tired:true};
  return {legs:[-6,6],hands:[[-24,-85],[24,-85]],lean:0};
}
function figure(c,theme,actor,x,floor,scale,faceDir,p,t,action,prop){
  const pose=actor?.pose||'idle', expression=actor?.expression||'neutral';
  let g=gesture(pose,action,p,t);
  const isSleep=['sleep','lie_awake'].includes(pose);
  const sleepy=expression==='asleep'||expression==='tired'||expression==='exhausted';
  const shocked=['shocked','horrified'].includes(expression);
  const smile=['happy','excited','smug','relieved'].includes(expression);
  const sway=pose==='walk'||pose==='run'?Math.sin(t*8)*2:Math.sin(t*2)*.7;
  const identity=actor?.id==='roommate'||actor?.id==='clerk'?theme.secondary:theme.accent;
  ellipse(c,x,floor+4,30*scale,4*scale,theme.soft);
  c.save();c.translate(x,floor+sway);c.scale(scale*faceDir,scale);
  if(isSleep){c.translate(-74,-62);c.rotate(Math.PI*.5);g=gesture('idle','hold',p,t);}
  else if(g.sit){c.translate(0,12);}
  c.rotate(g.lean||0);
  // Hips, knees, shoes and two linked limbs; poses preserve the same proportions.
  const hip=[0,-75];
  const feet=[[-16+g.legs[0],0],[16+g.legs[1],0]];
  for(let i=0;i<2;i++){
    const fx=feet[i][0], knee=[g.sit?fx+26:fx*.5,-36];
    line(c,[hip,knee,feet[i],[fx+10,0]],theme.line,4.8);
  }
  line(c,[[0,-146],[0,-111],hip],theme.line,5);
  for(let i=0;i<2;i++){
    const hand=g.hands[i],sign=i?1:-1,elbow=[sign*20+hand[0]*.27,(hand[1]-127)/2+2];
    line(c,[[0,-125],elbow,hand],theme.line,4.4);
    ellipse(c,hand[0],hand[1],3.6,3.6,theme.face,theme.line,1.4);
  }
  // Repeatable identity accent; facial expression is drawn, not a floating emoji.
  line(c,[[-10,-139],[0,-133],[10,-139]],identity,6);
  ellipse(c,0,-168,25,27,theme.face,theme.line,4);
  const blink=Math.sin(t*.87+1.7)>.994;
  for(const ex of [-9,9]){
    if(blink||sleepy)line(c,[[ex-4,-171],[ex+4,-171]],theme.line,2.2);
    else ellipse(c,ex+2,-172,shocked?3.3:2.5,shocked?4.3:3,theme.line);
  }
  if(shocked){ellipse(c,2,-159,5,6,theme.line);line(c,[[-17,-182],[-8,-185]],theme.line,2);}
  else if(smile){c.beginPath();c.arc(2,-163,8,.1,Math.PI-.1);c.strokeStyle=theme.line;c.lineWidth=2.5;c.stroke();}
  else if(sleepy){line(c,[[-4,-158],[6,-158]],theme.line,2);}
  else line(c,[[-3,-160],[6,-159]],theme.line,2);
  if(prop&&!isSleep){
    // A held object follows the actual wrist. It doesn't float or pass through the body.
    const [hx,hy]=g.hands[1];
    c.save();c.translate(hx+7,hy-8);c.scale(faceDir,1);
    drawSubject(c,prop.key,0,0,32,identity,theme.line,t,true);c.restore();
  }
  c.restore();
}
function visibility(item,shot,globalT,p){
  const chunks=shot.caption_chunks||[], label=item.label.toLowerCase();
  const cue=chunks.find(x=>String(x.text).toLowerCase().includes(label));
  // Caption cues are phrase estimates, not word-level forced alignment.
  return cue?ease((globalT-cue.start+.12)/.20):ease(p*3+.25);
}

export function renderStickmanFrame(c,width,height,style,shot,idx,total,localT,globalT,p){
  const theme=THEMES[style],action=shotAction(shot),actors=shot.actors||[];
  const subjects=shotSubjects(shot).filter(x=>x.key!=='person');
  const primary=actors[0]||{id:'lead',pose:'idle',expression:'neutral'};
  const two=actors.length>1;
  const held=subjects.find(x=>['phone','book','money','hat','box','food'].includes(x.key));
  const useHeld=held&&(['hand_over','hold_prop','think','point','talk','sit_type'].includes(primary.pose)||action==='exchange')&&!two;
  const object=subjects.find(x=>(!useHeld||x.key!==held.key)&&!(shot.location==='shop'&&x.key==='house'));
  c.save();c.scale(width/360,height/640);
  environment(c,theme,shot.location,shot);
  // Each shot composes either a readable two-character action, or a hero + relevant object.
  const walk=['walk','run'].includes(primary.pose);
  let x=two?91:primary.pose==='sit_type'?130:primary.pose==='sleep'?115:shot.location==='shop'?95:object?94:180;
  if(walk)x+=shot.location==='shop'?ease(p)*62:object?ease(p)*16:(ease(p)-.5)*95;
  const close=shot.shot_type==='closeup'&&!two&&!object&&!useHeld;
  const scale=two?.98:primary.pose==='sleep'?.88:primary.pose==='sit_type'?.94:close?1.45:object?1.05:1.28;
  const floor=close?434:408;
  if(primary.pose==='sleep'){
    const bx=two?20:Math.max(12,x-100);
    box(c,bx,326,192,70,theme.floor,theme.line,8);
    box(c,bx+6,319,58,26,theme.face,theme.secondary,8);
    line(c,[[bx+9,388],[bx+9,407]],theme.line,3);
    line(c,[[bx+177,396],[bx+177,415]],theme.line,3);
  }
  if(primary.pose==='sit_type'&&object?.key==='computer'){
    box(c,104,367,56,10,theme.secondary,theme.line,4);
    line(c,[[114,377],[114,416]],theme.line,3);
    box(c,164,316,165,11,theme.soft,theme.line,4);
    line(c,[[175,327],[175,416]],theme.line,3);line(c,[[317,327],[317,416]],theme.line,3);
    box(c,170,308,51,9,theme.face,theme.line,2);
    for(let k=0;k<5;k++)line(c,[[176+k*8,310],[176+k*8,315]],theme.secondary,1);
  }
  if(object&&!(object.key==='bed'&&primary.pose==='sleep')){
    // Show the named object when its phrase arrives, then keep it stable.
    const alpha=visibility(object,shot,globalT,p);
    c.save();c.globalAlpha=alpha;
    const size=two?64:object.key==='computer'?105:118;
    const ox=two?180:260, oy=two?295:primary.pose==='sit_type'&&object.key==='computer'?275:319;
    drawSubject(c,object.key,ox,oy,size,theme.accent,theme.line,localT,true);
    c.restore();
  }
  figure(c,theme,primary,x,floor,scale,1,p,localT,action,useHeld?held:null);
  if(two)figure(c,theme,actors[1],270,408,.98,-1,p,localT+.3,action,null);
  // A short reaction mark supports the acted expression, never substitutes for it.
  if((action==='question'||primary.expression==='shocked')&&p>.18){
    const a=ease((p-.18)*4);c.globalAlpha=a;
    c.font='bold 29px Arial';c.fillStyle=theme.accent;c.textAlign='center';
    c.fillText(action==='question'?'?':'!',Math.min(320,x+40),205);
    c.globalAlpha=1;
  }
  if(theme.screen){
    // CRT finish is deliberately inexpensive: one static optical treatment, no full-frame blur.
    c.fillStyle='rgba(0,0,0,.075)';for(let y=0;y<640;y+=4)c.fillRect(0,y,360,1);
    c.strokeStyle=theme.soft;c.lineWidth=4;c.strokeRect(8,12,344,616);
  }
  c.restore();
}
