/** Subject-driven geometry and original illustrated cutouts; not quantitative simulations or geographic data. */
import * as THREE from '../vendor/three.module.min.js';
import { createProp } from '../engine/props.js';
import { shotSubjects, shotAction, clearWords, textFit, drawSubject } from './subjects.js';

const MODEL_TYPES={gear:'gear_assembly',top:'spinning_top',magnet:'magnet',planet:'globe',robot:'robot',hat:'hat',money:'money_stack',computer:'gaming_pc',clock:'alarm_clock',book:'contract',door:'door',bed:'bed',car:'car',tree:'tree',phone:'phone',fish:'fish',chicken:'chicken',box:'pc_box',food:'food',battery:'battery'};
const SUPPORTED_MODEL_TYPES=new Set(Object.values(MODEL_TYPES));
const PALETTES={mechanical:['#3edec7','#12303a'],physics:['#8fd3bb','#172c3e'],map:['#f8b84d','#162f4d'],noir:['#d8ad74','#17222d'],hybrid:['#ffb45e','#234653'],parallax:['#cf945e','#4c352a']};
function mat(color,rough=.6,metal=.15){return new THREE.MeshStandardMaterial({color,roughness:rough,metalness:metal});}
function shape(geo,color){const m=new THREE.Mesh(geo,mat(color));m.castShadow=true;m.receiveShadow=true;return m;}
function mesh(geo,color,x=0,y=0,z=0){const m=shape(geo,color);m.position.set(x,y,z);return m;}
function iconSprite(key,accent){
  const c=document.createElement('canvas');c.width=384;c.height=384;const ctx=c.getContext('2d');
  ctx.lineJoin='round';drawSubject(ctx,key,192,192,300,accent,'#24313a',0,false);
  const map=new THREE.CanvasTexture(c);map.colorSpace=THREE.SRGBColorSpace;
  const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map,transparent:true,depthWrite:false}));
  sprite.scale.set(1,1,1);return sprite;
}
function textSprite(value,accent='#eac58a',secondary='ILLUSTRATION') {
  const c=document.createElement('canvas');c.width=768;c.height=352;const ctx=c.getContext('2d');
  ctx.fillStyle='#162c38';ctx.beginPath();ctx.roundRect(12,12,744,328,28);ctx.fill();
  ctx.fillStyle=accent;ctx.fillRect(40,40,688,10);textFit(ctx,value,384,176,650,57,3,'#fff4de');
  textFit(ctx,secondary,384,302,650,25,1,accent);
  const map=new THREE.CanvasTexture(c);map.colorSpace=THREE.SRGBColorSpace;
  const sp=new THREE.Sprite(new THREE.SpriteMaterial({map,transparent:true,depthWrite:false}));
  sp.scale.set(1.8,.825,1);return sp;
}
function labelSprite(value,accent) {
  const c=document.createElement('canvas');c.width=512;c.height=96;const ctx=c.getContext('2d');
  ctx.fillStyle='#122733';ctx.beginPath();ctx.roundRect(2,2,508,92,14);ctx.fill();
  textFit(ctx,value,256,48,470,46,1,accent);
  const map=new THREE.CanvasTexture(c);map.colorSpace=THREE.SRGBColorSpace;
  const sp=new THREE.Sprite(new THREE.SpriteMaterial({map,transparent:true,depthWrite:false}));
  sp.scale.set(1.15,.215,1);return sp;
}
function focusFrame(shot){
  const target=new THREE.Vector3(...(shot.camera_target||[0,1.25,-.4]));
  const pos=new THREE.Vector3(...(shot.camera_pos||[0,2.2,5.5]));
  const forward=new THREE.Vector3().subVectors(pos,target).normalize();
  const right=new THREE.Vector3().crossVectors(new THREE.Vector3(0,1,0),forward).normalize();
  const up=new THREE.Vector3().crossVectors(forward,right).normalize();
  const height=2*pos.distanceTo(target)*Math.tan((shot.fov||42)*Math.PI/360);
  // Portrait horizontal field is the binding limit. Keep enough margin for push-ins and captions.
  const fit=Math.max(.7,Math.min(1.65,height*.46));
  return {target,forward,right,up,fit};
}
function place(obj,frame,x=0,y=0,z=0) {obj.position.copy(frame.target).addScaledVector(frame.right,x*frame.fit).addScaledVector(frame.up,y*frame.fit).addScaledVector(frame.forward,z*frame.fit);}
function centerModel(model,size){
  const bbox=new THREE.Box3().setFromObject(model),center=bbox.getCenter(new THREE.Vector3()),dims=bbox.getSize(new THREE.Vector3());
  const sc=size/Math.max(.01,dims.x,dims.y,dims.z);model.scale.setScalar(sc);model.position.copy(center).multiplyScalar(-sc);
  const wrap=new THREE.Group();wrap.add(model);return wrap;
}
function pistonModel(){
  const grp=new THREE.Group(), housing=new THREE.Mesh(new THREE.CylinderGeometry(.37,.37,.88,32,1,true),new THREE.MeshStandardMaterial({color:'#73909a',transparent:true,opacity:.35,side:THREE.DoubleSide,depthWrite:false,metalness:.55,roughness:.4}));
  housing.position.y=.45;grp.add(housing);
  const head=mesh(new THREE.CylinderGeometry(.28,.28,.22,24),'#3edec7',0,.46,0),rod=mesh(new THREE.CylinderGeometry(.07,.07,.8,12),'#d7aa55',0,-.02,0);
  grp.add(head,rod,mesh(new THREE.CylinderGeometry(.4,.4,.09,24),'#587086',0,.02,0));
  grp.userData.animators=[t=>{const s=Math.sin(t*3)*.17;head.position.y=.46+s;rod.position.y=-.02+s;}];return grp;
}
function pendulumModel(){
  const grp=new THREE.Group(),pivot=new THREE.Group();grp.add(mesh(new THREE.BoxGeometry(.8,.08,.12),'#88b7bc',0,.6,0));pivot.position.y=.56;
  pivot.add(mesh(new THREE.CylinderGeometry(.018,.018,.8,8),'#d7e4e6',0,-.4,0),mesh(new THREE.SphereGeometry(.16,24,24),'#f4b952',0,-.8,0));grp.add(pivot);
  grp.userData.animators=[t=>{pivot.rotation.z=Math.sin(t*2.2)*.45;}];return grp;
}
function orbitModel(){
  const grp=new THREE.Group(),planet=createProp({type:'globe'});planet.scale.setScalar(.78);grp.add(planet);
  const ring=mesh(new THREE.TorusGeometry(.84,.025,10,48),'#e2ba57');ring.rotation.x=Math.PI/2.3;grp.add(ring);
  const sat=mesh(new THREE.SphereGeometry(.095,16,16),'#8ad5d1');grp.add(sat);
  grp.userData.animators=[t=>{const a=t*1.7;sat.position.set(.84*Math.cos(a),.84*Math.sin(a)*Math.cos(Math.PI/2.3),.84*Math.sin(a)*Math.sin(Math.PI/2.3));}];return grp;
}
function batteryModel(){
  const g=new THREE.Group();g.add(mesh(new THREE.CylinderGeometry(.26,.26,.68,24),'#7ebc92',0,.05,0),mesh(new THREE.CylinderGeometry(.13,.13,.08,20),'#d4c98f',0,.43,0),mesh(new THREE.CylinderGeometry(.27,.27,.09,24),'#293a44',0,-.32,0));return g;
}
function makeModel(key){
  if(key==='piston')return pistonModel();
  if(key==='pendulum')return pendulumModel();
  if(key==='orbit')return orbitModel();
  if(key==='ball')return mesh(new THREE.SphereGeometry(.42,32,24),'#abc4d7');
  if(key==='battery')return batteryModel();
  if(MODEL_TYPES[key])return createProp({type:MODEL_TYPES[key],state:key==='computer'?'on':'default'});
  return null;
}
function topicExhibit(style,scene,shot,subjects,frame,extras){
  const accent=PALETTES[style][0],items=subjects.filter(s=>s.key!=='map').slice(0,2);
  if(!items.length){const sp=textSprite(clearWords(shot),accent,'UNILLUSTRATED SCRIPT BEAT');place(sp,frame,0,.08);sp.scale.multiplyScalar(frame.fit*.68);scene.add(sp);return;}
  const n=items.length;
  for(let i=0;i<n;i++){
    const {key,label}=items[i],x=n===1?0:(i===0?-.31:.31),size=frame.fit*(n===1?.79:.51);
    const prop=makeModel(key);
    if(prop){
      const holder=centerModel(prop,size);
      // Stage facing the shot's camera. Type-specific deterministic motion is applied separately.
      holder.rotation.y=Math.atan2(frame.forward.x,frame.forward.z)*.65;
      place(holder,frame,x,.075);
      scene.add(holder);
      extras.items.push({kind:'model',model:prop,holder,base:holder.rotation.y,animate:true});
    }else{
      const sprite=iconSprite(key,accent);sprite.scale.multiplyScalar(size*1.2);place(sprite,frame,x,.075);scene.add(sprite);
      extras.items.push({kind:'sprite',sprite,base:sprite.position.clone()});
    }
    const labelMesh=labelSprite(label,accent);labelMesh.scale.multiplyScalar(frame.fit*(n===1?.75:.47));place(labelMesh,frame,x,-.42);scene.add(labelMesh);
  }
  const tag=labelSprite(style==='mechanical'?'ILLUSTRATIVE CUTAWAY':'SCHEMATIC  /  NOT TO SCALE',accent);
  tag.scale.multiplyScalar(frame.fit*.80);place(tag,frame,0,.49);scene.add(tag);
}
function mapRelief(scene,frame,subjects,shot,extras){
  const accent=PALETTES.map[0],terrain=new THREE.Group();
  const mountain=subjects.some(s=>s.key==='mountain'),water=subjects.some(s=>s.key==='water'),route=/\b(?:route|travel|journey|walk|road)\b/i.test(shot.narration||'');
  const g=new THREE.PlaneGeometry(1.75,1.25,36,28);const pos=g.attributes.position,colors=[];
  for(let i=0;i<pos.count;i++){
    const x=pos.getX(i),y=pos.getY(i);
    const h=.13*Math.sin(x*6)*Math.cos(y*5)+Math.exp(-(x*x+y*y)*3)*(mountain?.40:.14);
    pos.setZ(i,h);
    const c=new THREE.Color(h>.26?'#d6be91':h>.08?'#70a080':water?'#3a7dae':'#4f788b');colors.push(c.r,c.g,c.b);
  }
  g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));g.computeVertexNormals();
  const m=new THREE.Mesh(g,new THREE.MeshStandardMaterial({vertexColors:true,flatShading:true,roughness:.85,side:THREE.DoubleSide}));terrain.add(m);
  const frameBox=mesh(new THREE.BoxGeometry(1.82,1.32,.04),'#456378',0,0,-.03);terrain.add(frameBox);
  if(route){
    const pts=[[-.65,-.30,.14],[-.26,-.11,.27],[.10,.24,.36],[.62,.42,.15]].map(a=>new THREE.Vector3(...a));
    const spline=new THREE.CatmullRomCurve3(pts),tube=mesh(new THREE.TubeGeometry(spline,30,.012,8,false),accent);
    terrain.add(tube);const pin=mesh(new THREE.SphereGeometry(.065,16,12),'#ff6544');terrain.add(pin);extras.items.push({kind:'route',pin,spline});
  }
  terrain.scale.setScalar(frame.fit*.46);terrain.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),frame.forward);terrain.rotateX(-.19);
  place(terrain,frame,0,.08);scene.add(terrain);
  const label=labelSprite('SCHEMATIC TERRAIN  •  NOT GEO DATA',accent);label.scale.multiplyScalar(frame.fit*.83);place(label,frame,0,-.40);scene.add(label);
}
function sceneBackdrop(style,scene,shot,subjects,frame,extras){
  const accent=PALETTES[style][0],keys=subjects.map(s=>s.key);
  if(style==='noir'){
    // Evidence and paper motifs only when subject warrants them; rain only when explicit.
    const rain=/\b(?:rain|storm|downpour)\b/i.test(shot.narration||'');
    if(rain){
      const group=new THREE.Group(),geo=new THREE.BoxGeometry(.012,.36,.012),m=new THREE.MeshBasicMaterial({color:'#b6cee0',transparent:true,opacity:.35});
      for(let i=0;i<48;i++){const d=new THREE.Mesh(geo,m);d.position.set(((i*73)%100)/100*5-2.5,((i*29)%100)/100*4,((i*41)%100)/100*3-1.8);group.add(d);}
      scene.add(group);extras.items.push({kind:'rain',group});
    }
  }else if(style==='parallax'){
    // Layered cut-paper landscapes vary by recognized subject.
    const mountain=keys.includes('mountain'),forest=keys.includes('tree'),urban=keys.some(k=>['house','car','door','computer'].includes(k));
    const colors=['#73544b','#554144','#352a34'];
    for(let j=0;j<3;j++){
      const s=new THREE.Shape();s.moveTo(-7,0);s.lineTo(-7,1.0+j*.25);
      for(let i=0;i<=14;i++){
        const x=-7+i,alt=mountain?Math.abs(Math.sin(i*.9+j*.4))*1.4:urban?((i+j)%3)*.48:forest?Math.abs(Math.sin(i*2.4+j))*.75:Math.sin(i*.6+j)*.33;
        s.lineTo(x,1.3+j*.35+alt);
      }s.lineTo(7,0);s.closePath();
      const plane=new THREE.Mesh(new THREE.ShapeGeometry(s),new THREE.MeshBasicMaterial({color:colors[j],side:THREE.DoubleSide}));
      plane.position.set(0,.4,-4.5+j*.7);scene.add(plane);
    }
    if(keys.some(k=>['planet','orbit','mountain'].includes(k))){
      const sun=new THREE.Mesh(new THREE.CircleGeometry(.64,32),new THREE.MeshBasicMaterial({color:'#f0b87c'}));sun.position.set(1.5,3.5,-4.7);scene.add(sun);
    }
  }else if(style==='hybrid'){
    // Warm/cool hand-illustrated cutouts inhabit the existing environment; no unrelated arch.
    const pool=mesh(new THREE.CircleGeometry(.82,36),accent);pool.rotation.x=-Math.PI/2;pool.position.set(0,.015,-.35);pool.material.transparent=true;pool.material.opacity=.14;scene.add(pool);
  }
  // Existing director props and characters remain the primary narrative objects.
  // If no known explicit geometry exists, add a subject-matched cutout instead of another stock box.
  const existing=new Set((shot.props||[]).filter(p=>SUPPORTED_MODEL_TYPES.has(p.type)).map(p=>p.type));
  const actorCount=(shot.actors||[]).length;
  const absent=subjects.filter(s=>!existing.has(MODEL_TYPES[s.key]) && !(s.key==='person'&&actorCount)).slice(0,style==='parallax'?2:1);
  if(!absent.length && style==='parallax' && subjects.length){
    const s=subjects[0];absent.push(s);
  }
  if(!absent.length && style==='parallax' && !subjects.length){
    const sp=textSprite(clearWords(shot),accent,'SCRIPT BEAT');sp.scale.multiplyScalar(frame.fit*.58);place(sp,frame,0,.10);scene.add(sp);
  }
  for(let i=0;i<absent.length;i++){
    const sp=iconSprite(absent[i].key,accent),side=absent.length===2?(i===0?-.29:.29):(actorCount?.31:0);
    sp.scale.multiplyScalar(frame.fit*(actorCount?.45:absent.length===2?.60:.90));place(sp,frame,side,.13,actorCount?.10:0);scene.add(sp);
    extras.items.push({kind:'sprite',sprite:sp,base:sp.position.clone()});
  }
}
export function setup3DStyleExtras(style,scene,shot) {
  const extras={style,items:[]};if(style==='blocky')return extras;
  const subjects=shotSubjects(shot),frame=focusFrame(shot);
  if(style==='mechanical'||style==='physics')topicExhibit(style,scene,shot,subjects,frame,extras);
  else if(style==='map'){
    if(subjects.some(s=>['mountain','map','water'].includes(s.key)))mapRelief(scene,frame,subjects,shot,extras);
    else topicExhibit(style,scene,shot,subjects,frame,extras);
  }else sceneBackdrop(style,scene,shot,subjects,frame,extras);
  return extras;
}
export function update3DStyleExtras(style,extras,shot,globalT,localT,progress) {
  const action=shotAction(shot);
  for(const item of extras?.items||[]){
    if(item.kind==='model'){
      // Model poses depend only on time: repeated seeks give the same result.
      for(const fn of item.model.userData?.animators||[])fn(globalT,localT,progress);
      item.holder.rotation.y=item.base+Math.sin(localT*.9)*.19;
    }else if(item.kind==='sprite'){
      item.sprite.position.copy(item.base);item.sprite.position.y+=Math.sin(localT*3)*.025;
      if(action==='impact')item.sprite.position.y+=Math.sin(localT*15)*.026*Math.max(0,1-progress*2);
    }else if(item.kind==='rain'){
      item.group.children.forEach((d,i)=>{d.position.y=(((i*29)%100)/100*4-globalT*1.40)%4;if(d.position.y<0)d.position.y+=4;});
    }else if(item.kind==='route')item.pin.position.copy(item.spline.getPoint(Math.max(0,Math.min(1,progress))));
  }
}
