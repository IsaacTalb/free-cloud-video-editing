/**
 * Original, offline stick-figure staging for 9:16 voice-first stories.
 * Inspired by the MIT Stickman Video Director's line-art, colorful and CRT
 * code-engine direction; no upstream videos, samples or generation APIs.
 * Deterministic normalized coordinates, readable silhouette, action-led poses.
 */
import { shotSubjects, shotAction, drawSubject } from './subjects.js';

const THEMES={
  stickman:{bg:'#fdfcf9',floor:'#f0eee8',line:'#24292e',face:'#fffefa',accent:'#d7a834',secondary:'#62819c',soft:'#e8e5de',screen:false},
  'stickman-pop':{bg:'#f5ecdb',floor:'#dfc5a3',line:'#352c35',face:'#fff8e8',accent:'#d46067',secondary:'#659c94',soft:'#decbb9',screen:false},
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
  if(pose==='raise_hand'){const a=ease(p*3);return {legs:[-2,14],hands:[[-28,-89],[37+9*a,-87-98*a]],lean:.02,sit:true};}
  if(pose==='sit')return {legs:[-2,14],hands:[[-28,-89],[37,-87]],lean:.02,sit:true};
  if(pose==='facepalm')return {legs:[-6,6],hands:[[-8,-164],[24,-85]],lean:.08};
  if(pose==='celebrate')return {legs:[-14,14],hands:[[-44,-178],[44,-178]],lean:0};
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
  const angry=expression==='angry';
  const smile=['happy','excited','smug','relieved'].includes(expression);
  const sway=pose==='walk'||pose==='run'?Math.sin(t*8)*2:Math.sin(t*2)*.7;
  const identity=actor?.accent||(actor?.id==='roommate'||actor?.id==='clerk'?theme.secondary:theme.accent);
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
  if(angry){line(c,[[-16,-182],[-5,-176]],theme.line,2.6);line(c,[[6,-176],[17,-182]],theme.line,2.6);line(c,[[-5,-157],[6,-159]],theme.line,2.5);}
  else if(shocked){ellipse(c,2,-159,5,6,theme.line);line(c,[[-17,-182],[-8,-185]],theme.line,2);}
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

// Native-ratio story sets. Foreground acting, architecture, and inserts are
// independently drawn so a new shot changes meaning, not merely the caption.
function label(c,text,x,y,size,color,align='center'){
  c.font='bold '+size+'px Arial, sans-serif';c.fillStyle=color;c.textAlign=align;c.textBaseline='middle';c.fillText(text,x,y);
}
function gradient(c,top,bot){const g=c.createLinearGradient(0,0,0,640);g.addColorStop(0,top);g.addColorStop(1,bot);c.fillStyle=g;c.fillRect(0,0,360,640);}
function paper(c,th){
  // Deterministic ink/paper flecks. No raster asset or random flicker.
  c.save();c.globalAlpha=.09;c.fillStyle=th.line;
  for(let i=0;i<250;i++){const x=(i*73+17)%360,y=(i*127+11)%448;c.fillRect(x,y,1+(i%2),1);}
  c.restore();
}
function clock(c,th,x,y,r,t,fast=false){
  ellipse(c,x,y,r,r,th.face,th.line,3.2);
  for(let i=0;i<12;i++){const a=i*Math.PI/6;line(c,[[x+Math.sin(a)*r*.77,y-Math.cos(a)*r*.77],[x+Math.sin(a)*r*.90,y-Math.cos(a)*r*.90]],th.line,2);}
  const m=fast?t*2.5:t*.12;
  line(c,[[x,y],[x+Math.sin(m)*r*.68,y-Math.cos(m)*r*.68]],th.line,3);
  line(c,[[x,y],[x+r*.49,y+r*.12]],th.line,4);ellipse(c,x,y,3,3,th.accent);
}
function bedroom(c,th,shot,p,t,wake){
  const pop=th===THEMES['stickman-pop'];
  gradient(c,pop?'#46546d':th.soft,pop?'#b59e95':th.bg);
  const ink=pop?'#2f293c':th.line;
  const wall=pop?'#35425b':th.soft;
  box(c,230,70,100,127,wall,ink,7);
  const stars=[[249,98],[282,116],[310,89],[257,147],[304,161]];
  for(const [x,y] of stars)ellipse(c,x,y,1.7,1.7,th.face);
  ellipse(c,287,110,18,18,'#f7dba2');ellipse(c,294,105,17,17,wall);
  line(c,[[280,72],[280,195]],ink,2);line(c,[[231,135],[328,135]],ink,2);
  c.fillStyle=th.floor;c.fillRect(0,354,360,286);
  for(let k=0;k<7;k++)line(c,[[0,367+k*21],[360,367+k*21]],th.soft,1);
  ellipse(c,180,418,157,21,th.soft);
  box(c,26,212,33,171,th.secondary,ink,10);
  box(c,34,310,253,85,th.floor,ink,9);box(c,29,287,263,75,th.face,ink,9);
  box(c,48,277,74,45,th.soft,ink,12);
  box(c,288,277,54,71,th.secondary,ink,6);line(c,[[296,343],[296,371]],ink,3);line(c,[[334,343],[334,371]],ink,3);
  box(c,296,263,39,22,ink,null,4);
  label(c,/three in the morning|3\s*a\.?m\./i.test(shot.narration)?'3:00':'••:••',315,274,11,th.face);
  const start=clamp(p*2.8);const rise=wake?ease(start):0;
  const headX=91+rise*60,headY=282-rise*94+Math.sin(t*2)*1.4;
  if(wake){
    line(c,[[152,310],[headX,headY+22]],ink,6);
    line(c,[[headX,headY+45],[headX-33,headY+66],[headX-49,headY+40]],ink,4);
    line(c,[[headX,headY+45],[headX+39,headY+66],[headX+52,headY+35]],ink,4);
  }else line(c,[[headX+22,headY+9],[155,314],[225,327]],ink,5);
  box(c,111,305,169,53,th.secondary,ink,12);
  line(c,[[133,320],[163,324],[194,321],[249,325]],th.soft,2);
  ellipse(c,headX,headY,28,27,th.face,ink,3.5);
  for(const x of [headX-10,headX+10]){
    if(wake&&rise>.2)ellipse(c,x,headY-4,4,6,ink);
    else if(/closed|decided/i.test(shot.narration)&&p<.35)ellipse(c,x,headY-4,2.4,Math.max(1,3.4*(1-p/.35)),ink);
    else line(c,[[x-5,headY-4],[x+5,headY-4]],ink,2.7);
  }
  if(wake&&rise>.2)ellipse(c,headX+1,headY+11,7,8,ink);
  else line(c,[[headX-4,headY+10],[headX+5,headY+10]],ink,2);
  if(wake){
    c.save();c.globalAlpha=ease(p*5);for(const a of [-2.65,-2.05,-1.55,-1.05,-.45]){
      line(c,[[headX+Math.cos(a)*36,headY+Math.sin(a)*36],[headX+Math.cos(a)*53,headY+Math.sin(a)*53]],th.accent,3);
    }c.restore();
  }else if(p>.35){label(c,'z',headX-32,headY-35-Math.sin(t*2)*4,14,th.face);label(c,'z',headX-48,headY-54,19,th.face);}
}
function meeting(c,th,shot,p,t,question){
  gradient(c,th.bg,th.soft);paper(c,th);
  box(c,31,66,298,104,th.face,th.line,9);
  const mental=/brain|mind|cell|closed|sleep/i.test(shot.narration)||question;
  label(c,mental?'BRAIN MEETING':'MEETING',180,99,20,th.line);
  line(c,[[66,118],[294,118]],th.secondary,2);
  const agreed=/agreed|time to sleep|adjourn/i.test(shot.narration);
  label(c,agreed?'✓':question?'?':'!',180,143,24,agreed?th.secondary:th.accent);
  // All participants sit at the same table, differentiated by accent.
  const lead={id:'lead',pose:question?'raise_hand':'talk',expression:question?'curious':'determined',accent:th.accent};
  const members=[{id:'cell2',pose:'sit',expression:'curious',accent:th.secondary}, lead,{id:'cell3',pose:'sit',expression:agreed?'happy':'skeptical',accent:'#bd9861'}];
  for(let i=0;i<members.length;i++){
    const actor=members[i];
    const x=75+i*105;
    box(c,x-32,251,64,104,th.soft,th.line,12);
    figure(c,th,actor,x,352,.86,i===2?-1:1,p,t+i*.25,'hold',null);
  }
  ellipse(c,180,355,157,49,th.floor,th.line,3);
  box(c,34,351,292,41,th.floor,null,15);
  line(c,[[61,390],[61,422]],th.line,4);line(c,[[299,390],[299,422]],th.line,4);
  for(let i=0;i<3;i++){box(c,66+i*102,339,27,17,th.face,th.line,2);line(c,[[72+i*102,344],[87+i*102,344]],th.secondary,1.5);}
  const bellX=181,bellY=318;ellipse(c,bellX,bellY,13,9,th.accent,th.line,2);
  if(!question&&p<.3){const a=1-p/.3;c.save();c.globalAlpha=a;line(c,[[158,310],[145,303]],th.accent,3);line(c,[[204,310],[217,303]],th.accent,3);c.restore();}
  if(question){const a=ease((p-.12)*5);c.save();c.globalAlpha=a;label(c,'?',226,163,32,th.accent);c.restore();}
}
function examInsert(c,th,shot,p,t){
  gradient(c,th.soft,th.bg);paper(c,th);
  c.save();c.translate(180,250);c.rotate(-.055);box(c,-112,-106,224,210,th.face,th.line,12);
  label(c,'EXAM',0,-74,26,th.line);
  for(let i=0;i<4;i++){box(c,-76,-37+i*28,13,13,th.soft,th.line,2);line(c,[[-52,-30+i*28],[64,-30+i*28]],th.soft,3);}
  c.restore();
  clock(c,th,253,347,51,t,true);
  if(/five hours|5 hours/i.test(shot.narration))label(c,'5 HOURS',170,115,24,th.accent);
  else label(c,'TIME LEFT',170,115,20,th.accent);
  const pulse=1+Math.sin(t*6)*.07;c.save();c.translate(253,347);c.scale(pulse,pulse);c.strokeStyle=th.accent;c.lineWidth=3;c.beginPath();c.arc(0,0,58,0,Math.PI*.65);c.stroke();c.restore();
}
function memory(c,th,shot,p,t){
  gradient(c,th.soft,th.bg);paper(c,th);
  const a=ease(p*3);c.save();c.globalAlpha=a;
  box(c,24,89,312,288,th.face,th.secondary,16);
  // A memory is intentionally abstract: no invented specific embarrassing event.
  label(c,'FLASHBACK',180,118,19,th.secondary);
  c.fillStyle='rgba(156,121,80,.12)';c.beginPath();c.moveTo(180,139);c.lineTo(88,335);c.lineTo(268,335);c.closePath();c.fill();
  for(const x of [45,315]){ellipse(c,x,265,15,17,th.soft,th.line,2);line(c,[[x,282],[x,330]],th.line,3);}
  figure(c,th,{id:'lead',pose:'facepalm',expression:'worried'},180,338,1.05,1,p,t,'hold',null);
  line(c,[[110,220],[95,213]],th.accent,3);line(c,[[250,220],[265,213]],th.accent,3);
  c.restore();
}
function argument(c,th,shot,p,t,imagined){
  gradient(c,th.bg,th.soft);paper(c,th);
  if(imagined)label(c,'IMAGINED ARGUMENT',180,99,19,th.secondary);
  c.fillStyle=th.face;c.beginPath();c.moveTo(0,157);c.lineTo(360,142);c.lineTo(360,398);c.lineTo(0,414);c.closePath();c.fill();
  line(c,[[180,154],[166,413]],th.soft,3);
  figure(c,th,{id:'lead',pose:'point',expression:'angry'},93+Math.sin(t*3)*5,386,1.15,1,p,t,'hold',null);
  figure(c,th,{id:'roommate',pose:'shrug',expression:'angry'},270-Math.sin(t*3)*5,386,1.15,-1,p,t+.6,'hold',null);
  box(c,43,142,101,43,th.face,th.line,9);box(c,217,130,99,43,th.face,th.line,9);
  label(c,'?!',92,164,23,th.accent);label(c,'…!',266,150,23,th.secondary);
}
function wealth(c,th,shot,p,t){
  gradient(c,th.bg,th.soft);paper(c,th);
  label(c,'WHAT IF…',180,92,25,th.line);
  box(c,39,130,282,194,th.face,th.line,12);
  line(c,[[64,282],[64,157]],th.soft,2);line(c,[[64,282],[295,282]],th.soft,2);
  const pts=[[68,267],[110,251],[143,259],[176,221],[218,230],[249,189],[286,154]];
  const count=Math.max(2,Math.ceil(ease(p*2)*pts.length));
  line(c,pts.slice(0,count),th.secondary,5);
  for(let i=0;i<count;i++)ellipse(c,pts[i][0],pts[i][1],3.4,3.4,th.secondary);
  const coinX=260,coinY=339+Math.sin(t*2)*3;
  ellipse(c,coinX,coinY,31,31,'#e5b95f',th.line,3);
  label(c,/bitcoin|crypto/i.test(shot.narration)?'₿':'$',coinX,coinY,29,th.line);
  figure(c,th,{id:'lead',pose:'celebrate',expression:'happy'},99,426,.83,1,p,t,'hold',null);
  if(/calculat\w*|typ\w*|keyboard/i.test(shot.narration)){
    box(c,166,346,62,48,th.line,null,7);box(c,172,352,50,13,th.face,null,2);
    for(let k=0;k<6;k++){const x=172+(k%3)*17,y=370+Math.floor(k/3)*10;
      box(c,x,y,13,7,k===Math.floor(t*7)%6?th.accent:th.soft,null,2);}
  }
  if(/baby|infant/i.test(shot.narration)){box(c,170,402,76,30,th.face,th.line,8);ellipse(c,188,412,11,11,th.face,th.line,2);line(c,[[200,413],[233,419]],th.secondary,5);}
}
function assignment(c,th,shot,p,t){
  gradient(c,th.soft,th.bg);paper(c,th);
  box(c,28,133,304,218,th.line,null,12);box(c,41,146,278,188,th.face,null,7);
  box(c,41,146,278,27,th.secondary,null,6);label(c,'ASSIGNMENT',180,159,15,th.face);
  for(let i=0;i<3;i++){line(c,[[68,198+i*18],[277-i*25,198+i*18]],th.soft,3);}
  const late=/due yesterday|overdue|already due|missed the deadline/i.test(shot.narration);
  const text=late?'OVERDUE':'SUBMIT?';
  const a=ease((p-.12)*4);
  c.save();c.globalAlpha=a;box(c,77,262,206,46,late?th.accent:th.secondary,null,8);label(c,text,180,285,22,th.face);c.restore();
  box(c,16,352,328,17,th.floor,th.line,5);line(c,[[76,360],[284,360]],th.secondary,2);
  // Reaction inset stays within the foreground, above captions.
  ellipse(c,180,398,35,33,th.face,th.line,4);
  for(const x of [168,192])ellipse(c,x,391,4,6,th.line);
  ellipse(c,180,410,7,8,th.accent);
}
function stage(c,th,shot,p,t){
  switch(shot.scene_variant){
    case 'bedtime':bedroom(c,th,shot,p,t,false);return true;
    case 'wake_reaction':bedroom(c,th,shot,p,t,true);return true;
    case 'meeting':meeting(c,th,shot,p,t,false);return true;
    case 'meeting_question':meeting(c,th,shot,p,t,true);return true;
    case 'exam_clock':examInsert(c,th,shot,p,t);return true;
    case 'memory':memory(c,th,shot,p,t);return true;
    case 'imagined_argument':argument(c,th,shot,p,t,true);return true;
    case 'argument':argument(c,th,shot,p,t,false);return true;
    case 'wealth_fantasy':wealth(c,th,shot,p,t);return true;
    case 'assignment':assignment(c,th,shot,p,t);return true;
    case 'object_insert':{
      const subject=shotSubjects(shot).find(x=>x.key!=='person');
      if(!subject)return false;
      gradient(c,th.soft,th.bg);paper(c,th);
      box(c,31,112,298,284,th.face,th.line,18);
      const sz=172+ease(p)*14;
      drawSubject(c,subject.key,180,251,sz,th.accent,th.line,t,true);
      return true;
    }
    default:return false;
  }
}
function screenFinish(c,theme){
  if(theme.screen){c.fillStyle='rgba(0,0,0,.075)';for(let y=0;y<640;y+=4)c.fillRect(0,y,360,1);
    c.strokeStyle=theme.soft;c.lineWidth=4;c.strokeRect(8,12,344,616);}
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
  if(stage(c,theme,shot,p,localT)){screenFinish(c,theme);c.restore();return;}
  environment(c,theme,shot.location,shot);paper(c,theme);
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
  screenFinish(c,theme);
  c.restore();
}
