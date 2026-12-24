/** Small allowlisted, original illustration vocabulary. Never infer data or real geography. */
const RULES = [
  ['top', /\b(?:spinning tops?|gyroscopes?)\b/gi],
  ['gear', /\b(?:gears?|cogwheels?|engines?|gearboxes?|mechanisms?)\b/gi],
  ['piston', /\b(?:pistons?|cylinders?)\b/gi],
  ['pendulum', /\bpendulums?\b/gi],
  ['magnet', /\bmagnets?\b/gi],
  ['planet', /\b(?:planets?|earth|moon|globes?|solar system)\b/gi],
  ['orbit', /\borbits?\b/gi],
  ['ball', /\b(?:balls?|spheres?)\b/gi],
  ['battery', /\b(?:batteries|battery)\b/gi],
  ['robot', /\b(?:robots?|androids?)\b/gi],
  ['hat', /\b(?:hats?|fedoras?|caps?)\b/gi],
  ['money', /\b(?:money|salaries|salary|cash|coins?|dollars?|price|raise)\b/gi],
  ['computer', /\b(?:gaming pc|computers?|laptops?|monitors?|pc)\b/gi],
  ['phone', /\b(?:smartphones?|phones?|mobile phone)\b/gi],
  ['clock', /\b(?:clocks?|watches|timers?)\b/gi],
  ['book', /\b(?:books?|contracts?|letters?|reports?|documents?|evidence)\b/gi],
  ['door', /\bdoors?\b/gi],
  ['bed', /\b(?:beds?|pillows?|bunk beds?)\b/gi],
  ['car', /\b(?:cars?|trucks?|vehicles?|lamborghinis?)\b/gi],
  ['house', /\b(?:houses?|homes?|buildings?|schools?|shops?)\b/gi],
  ['person', /\b(?:person|people|man|woman|boy|girl|mother|father|mum|mom|teacher|student|judge|detective|friend|roommate)\b/gi],
  ['tree', /\b(?:trees?|forests?|woods?|gardens?)\b/gi],
  ['mountain', /\b(?:mountains?|hills?|valleys?|volcanoes?|volcano|islands?)\b/gi],
  ['water', /\b(?:water|rivers?|oceans?|lakes?|seas?|rain)\b/gi],
  ['map', /\b(?:maps?|countries|country|continents?|regions?|districts?|routes?)\b/gi],
  ['chicken', /\b(?:chickens?|hens?|birds?)\b/gi],
  ['fish', /\b(?:fish|goldfish|fishes)\b/gi],
  ['box', /\b(?:boxes|box|packages?|parcels?)\b/gi],
  ['food', /\b(?:food|burgers?|sandwiches?|cake|pizza)\b/gi],
];
const PROP_KEYS = {
  gear_assembly:'gear', piston:'piston', spinning_top:'top', pendulum:'pendulum',
  globe:'planet', planet:'planet', magnet:'magnet', battery:'battery', robot:'robot',
  hat:'hat', money_stack:'money',coin:'money',cash_register:'money',gaming_pc:'computer',
  monitor:'computer',keyboard:'computer',mouse:'computer',phone:'phone',alarm_clock:'clock',
  clock:'clock', contract:'book',book:'book', evidence_board:'book',door:'door',bed:'bed',
  bunk_bed:'bed',pillow:'bed',blanket:'bed',car:'car',tree:'tree',chicken:'chicken',fish:'fish',
  pc_box:'box',box:'box',food:'food',
};
export function shotSubjects(shot) {
  const text = String(shot?.narration || shot?.caption || '').slice(0,600);
  const found = [];
  for (const [key,re] of RULES) {
    const m = [...text.matchAll(re)][0];
    if (m) found.push({key, label:m[0], index:m.index});
  }
  // Explicit validated props help when the narrated beat uses pronouns. Narration is primary.
  const result = found.sort((a,b)=>a.index-b.index);
  for(const prop of (shot?.props || [])){
    const key=PROP_KEYS[prop.type];
    if(key && !result.some(x=>x.key===key)) result.push({key,label:key,index:text.length});
  }
  return result.slice(0,3);
}
export function shotAction(shot) {
  const t=String(shot?.narration || '').toLowerCase();
  if(/\b(?:fell|crash(?:ed)?|drop(?:ped)?|break|broke|collaps(?:e|ed))\b/.test(t)) return 'impact';
  if(/\b(?:buy|bought|sell|sold|pay|paid|give|gave|hand|trade)\b/.test(t)) return 'exchange';
  if(/\b(?:found|discover(?:ed)?|reveal(?:ed)?|open(?:ed)?|appear(?:ed)?)\b/.test(t)) return 'reveal';
  if(/\b(?:run|ran|walk(?:ed)?|move(?:d)?|spin(?:s|ning)?|roll(?:s|ed)?|travel(?:ed)?)\b/.test(t)) return 'motion';
  if(/\?|\b(?:why|how|wonder|ask(?:ed)?)\b/.test(t)) return 'question';
  return 'hold';
}
export function clearWords(shot,max=12) {
  const t=String(shot?.narration || shot?.caption || '').trim().split(/\s+/).slice(0,max).join(' ');
  return t || 'Story beat';
}
export function explicitNumbers(shot) {
  // Expose exactly what the author said, without interpreting or fabricating a chart.
  const t=String(shot?.narration || shot?.caption || '').slice(0,600);
  return [...t.matchAll(/(?:[$€£]\s*)?\b\d[\d,]*(?:\.\d+)?(?:\s?(?:%|kg|km|mph|ms|seconds?|minutes?|hours?|days?|million|billion|dollars?))?/gi)].map(m=>m[0]).slice(0,3);
}
export function textFit(ctx, value, x, y, maxWidth, maxSize, maxLines=3, color='#233038') {
  let lines=[],size=maxSize;
  for(;size>=7;size-=1) {
    ctx.font='800 '+Math.round(size)+'px Arial, sans-serif';
    lines=[];let row='';
    for(const word of String(value).split(/\s+/)) {
      if(ctx.measureText(word).width>maxWidth) {row='';lines=[''];break;}
      if(row && ctx.measureText(row+' '+word).width>maxWidth){lines.push(row);row=word;}
      else row=row ? row+' '+word : word;
    }
    if(row)lines.push(row);
    if(lines.length && lines.length<=maxLines && lines[0])break;
  }
  if(!lines[0] || lines.length>maxLines){lines=[String(value).slice(0,22)+'…'];size=Math.max(7,Math.min(16,maxSize));ctx.font='800 '+Math.round(size)+'px Arial,sans-serif';}
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;
  lines.forEach((l,i)=>ctx.fillText(l,x,y+(i-(lines.length-1)/2)*size*1.12,maxWidth));
}

// Original vector illustrations; positions are normalized in a 100x100 local region.
export function drawSubject(ctx,key,x,y,size,accent='#e6aa57',ink='#28323a',time=0,outline=false) {
  ctx.save();ctx.translate(x,y);ctx.scale(size/100,size/100);ctx.lineCap='round';ctx.lineJoin='round';
  const paper=outline?'#fffbec':'#f9efd9',blue='#78b4d9',green='#7fb483',yellow='#f1c762';
  const S=(fill)=>outline && fill!==ink ? paper : fill;
  function rr(a,b,c,d,r,fill,stroke=ink){ctx.beginPath();ctx.roundRect(a,b,c,d,r);ctx.fillStyle=S(fill);ctx.fill();ctx.lineWidth=3;ctx.strokeStyle=stroke;ctx.stroke();}
  function el(a,b,c,d,fill,stroke=ink){ctx.beginPath();ctx.ellipse(a,b,c,d,0,0,Math.PI*2);ctx.fillStyle=S(fill);ctx.fill();ctx.lineWidth=2.8;ctx.strokeStyle=stroke;ctx.stroke();}
  function poly(points,fill,stroke=ink){ctx.beginPath();points.forEach(([a,b],i)=>i?ctx.lineTo(a,b):ctx.moveTo(a,b));ctx.closePath();ctx.fillStyle=S(fill);ctx.fill();ctx.lineWidth=3;ctx.strokeStyle=stroke;ctx.stroke();}
  function line(points,color=ink,width=3){ctx.beginPath();points.forEach(([a,b],i)=>i?ctx.lineTo(a,b):ctx.moveTo(a,b));ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
  switch(key){
    case 'robot':
      rr(-26,-36,52,32,7,paper);rr(-19,-30,38,18,4,ink);
      el(-10,-21,3,3,accent,accent);el(10,-21,3,3,accent,accent);line([[0,-36],[0,-47]],ink,3);el(0,-49,4,4,accent);
      rr(-22,0,44,30,6,accent);rr(-9,7,18,13,3,paper);
      line([[-22,7],[-35,12],[-40,-3+8*Math.sin(time*4)]],ink,7);line([[22,7],[35,12],[40,1-8*Math.sin(time*4)]],ink,7);
      line([[-11,30],[-16,44]],ink,7);line([[11,30],[16,44]],ink,7);break;
    case 'person':
      rr(-18,2,36,35,10,accent);el(0,-20,22,25,'#eec7a2');poly([[-20,-25],[-16,-42],[10,-44],[22,-34],[18,-26]],ink);
      el(-8,-20,2.5,3,ink);el(8,-20,2.5,3,ink);line([[-7,-6],[0,-4],[7,-6]]);
      line([[-18,9],[-30,23],[-38,11+9*Math.sin(time*4)]],ink,6);line([[18,9],[30,23],[38,11]],ink,6);
      line([[-8,36],[-12,47]],ink,7);line([[8,36],[12,47]],ink,7);break;
    case 'hat':
      el(0,20,42,10,ink);rr(-24,-31,48,47,12,accent);rr(-25,2,50,11,3,ink);el(0,15,35,6,accent);break;
    case 'gear':
      for(const [gx,gy,r,rot] of [[-17,-4,27,time*1.4],[23,19,17,-time*2.22]]){
        ctx.save();ctx.translate(gx,gy);ctx.rotate(rot);poly(Array.from({length:40},(_,i)=>{const a=i*Math.PI/20,rr=i%4<2?r:r*.8;return [Math.cos(a)*rr,Math.sin(a)*rr];}),accent);el(0,0,r*.43,r*.43,paper);el(0,0,r*.18,r*.18,ink);ctx.restore();
      }break;
    case 'piston':
      rr(-26,-32,52,46,6,blue);line([[0,15],[0,39+Math.sin(time*5)*8]],ink,12);rr(-33,-38,66,13,3,accent);break;
    case 'top':
      el(0,-10,35,13,accent);poly([[-34,-10],[34,-10],[0,39]],blue);el(0,-15,27,10,paper);line([[0,-13],[0,-39]],ink,7);
      ctx.strokeStyle=accent;ctx.lineWidth=2;ctx.beginPath();ctx.ellipse(0,25,45,11,0,0,Math.PI*1.55);ctx.stroke();break;
    case 'pendulum':
      line([[-36,-40],[36,-40]],ink,4);{const ang=Math.sin(time*2.3)*.4;line([[0,-40],[58*Math.sin(ang),-40+58*Math.cos(ang)]],ink,3);el(58*Math.sin(ang),-40+58*Math.cos(ang),12,12,accent);}break;
    case 'magnet':
      ctx.beginPath();ctx.moveTo(-32,-31);ctx.lineTo(-32,10);ctx.bezierCurveTo(-32,47,32,47,32,10);ctx.lineTo(32,-31);ctx.strokeStyle=ink;ctx.lineWidth=14;ctx.stroke();
      line([[-32,-31],[-32,2]],'#d66156',10);line([[32,-31],[32,2]],blue,10);
      ctx.setLineDash([5,4]);for(let k=0;k<2;k++){ctx.beginPath();ctx.moveTo(-30,-32);ctx.quadraticCurveTo(0,-60-k*8,30,-32);ctx.strokeStyle=accent;ctx.lineWidth=2;ctx.stroke();}ctx.setLineDash([]);break;
    case 'planet': case 'orbit':
      el(0,0,32,32,blue);poly([[-28,-10],[-15,-24],[6,-18],[14,-4],[-3,8],[-10,26],[-25,13]],green);
      if(key==='orbit'){ctx.beginPath();ctx.ellipse(0,0,45,15,-.4,0,Math.PI*2);ctx.strokeStyle=accent;ctx.lineWidth=2;ctx.stroke();el(Math.cos(time)*42,Math.sin(time)*12,5,5,yellow);}
      break;
    case 'ball':el(0,0,35,35,accent);el(-11,-14,8,8,paper,paper);break;
    case 'battery':
      rr(-26,-40,52,80,5,ink);rr(-10,-47,20,8,3,ink);rr(-19,-28,38,58,3,green);poly([[-2,-21],[15,-21],[3,-3],[17,-3],[-14,27],[-3,7],[-15,7]],yellow);break;
    case 'money':
      for(let i=2;i>=0;i--){rr(-35+i*5,-20+i*7,70,38,4,green);el(i*5,i*7-1,12,12,yellow);}
      el(29,28,15,15,yellow);break;
    case 'computer': case 'phone':
      if(key==='phone'){rr(-22,-43,44,86,6,ink);rr(-17,-34,34,64,3,blue);el(0,35,3,3,paper);}
      else{rr(-38,-33,76,52,5,ink);rr(-32,-27,64,38,3,blue);line([[0,20],[0,35]],ink,6);rr(-28,32,56,8,3,accent);}
      break;
    case 'clock':
      el(0,0,38,38,paper);for(let i=0;i<12;i++){const a=i*Math.PI/6;line([[Math.sin(a)*28,-Math.cos(a)*28],[Math.sin(a)*33,-Math.cos(a)*33]],ink,2);}
      line([[0,0],[12,-13]],ink,4);line([[0,0],[Math.sin(time*2)*29,-Math.cos(time*2)*29]],accent,3);break;
    case 'book':
      poly([[-42,-27],[0,-35],[42,-27],[42,32],[0,23],[-42,32]],accent);poly([[-36,-22],[0,-29],[0,18],[-36,24]],paper);poly([[0,-29],[36,-22],[36,24],[0,18]],paper);
      for(let i=0;i<4;i++){line([[-29,-13+i*10],[-7,-18+i*10]],ink,1.5);line([[7,-18+i*10],[29,-13+i*10]],ink,1.5);}break;
    case 'door':
      rr(-28,-42,56,84,2,ink);rr(-23,-36,46,73,2,accent);el(13,2,3,3,yellow);break;
    case 'bed':
      rr(-42,-28,9,65,2,ink);rr(-35,1,75,33,5,accent);rr(-35,-8,27,15,6,paper);line([[-34,34],[-34,44]],ink,4);line([[39,32],[39,44]],ink,4);break;
    case 'car':
      rr(-43,-8,86,30,8,accent);poly([[-30,-8],[-17,-30],[15,-30],[31,-8]],accent);poly([[-20,-12],[-13,-25],[0,-25],[0,-12]],blue);poly([[5,-12],[5,-25],[13,-25],[23,-12]],blue);el(-27,22,10,10,ink);el(27,22,10,10,ink);break;
    case 'house':
      rr(-34,-14,68,48,2,paper);poly([[-42,-14],[0,-43],[42,-14]],accent);rr(-9,5,18,29,2,ink);rr(-27,-5,14,14,2,blue);rr(13,-5,14,14,2,blue);break;
    case 'tree':
      rr(-6,7,12,38,2,'#8e6046');for(const [a,b,r] of [[-18,-10,20],[19,-10,20],[0,-29,22],[0,5,19]])el(a,b,r,r,green);break;
    case 'mountain':
      poly([[-43,34],[-15,-33],[11,34]],'#77897d');poly([[-5,34],[22,-44],[44,34]],'#56776c');poly([[-26,-7],[-15,-33],[-5,-6],[-15,-12]],paper);poly([[11,-13],[22,-44],[32,-11],[22,-18]],paper);break;
    case 'water':
      poly([[-43,10],[-28,-5],[-10,7],[9,-8],[25,0],[43,-8],[43,35],[-43,35]],blue);line([[-37,20],[-8,20],[11,15],[36,17]],paper,4);poly([[0,-42],[-12,-20],[-10,-11],[0,-6],[10,-11],[12,-20]],blue);break;
    case 'map':
      poly([[-41,-34],[-15,-42],[16,-33],[42,-42],[42,34],[16,42],[-15,34],[-41,42]],paper);line([[-15,-42],[-15,34],[16,42],[16,-33]],ink,2);line([[-31,10],[-18,-13],[9,-7],[29,21]],accent,4);el(29,21,5,5,accent);break;
    case 'fish':
      poly([[-27,-8],[-43,-25],[-43,25],[-27,8]],accent);el(0,0,32,20,yellow);poly([[-8,-18],[3,-31],[16,-18]],accent);el(18,-4,7,7,paper);el(20,-4,3,3,ink);break;
    case 'chicken':
      el(-5,4,30,23,paper);el(20,-23,16,17,paper);el(18,-40,6,7,'#d26051');poly([[33,-25],[45,-18],[33,-12]],yellow);el(24,-25,3,3,ink);el(-9,5,14,12,accent);line([[-12,24],[-12,38],[-4,38]],ink,3);line([[9,24],[9,38],[17,38]],ink,3);break;
    case 'box':
      poly([[-34,-15],[0,-36],[34,-15],[0,5]],'#d7ad74');poly([[-34,-15],[0,5],[0,40],[-34,20]],'#bd9669');poly([[0,5],[34,-15],[34,20],[0,40]],'#edc48d');line([[-17,-25],[18,-5],[18,29]],paper,5);break;
    case 'food':
      el(0,-8,35,24,yellow);rr(-35,-2,70,15,5,'#6b4b3a');line([[-32,10],[0,14],[32,10]],green,7);el(0,21,35,13,yellow);break;
    default:rr(-30,-30,60,60,6,paper);line([[-15,0],[15,0]],accent,7);
  }
  ctx.restore();
}
