import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import worker from '../src/worker.mjs';
const owner='123456';
const db=new DatabaseSync(':memory:');
db.exec(readFileSync(new URL('../migrations/0001_jobs.sql',import.meta.url),'utf8'));
const env={DB:{prepare(sql){return {bind(...args){const p=db.prepare(sql);return {first:async()=>p.get(...args)??null,all:async()=>({results:p.all(...args)}),run:async()=>p.run(...args)};}};}},TELEGRAM_BOT_TOKEN:'test',TELEGRAM_WEBHOOK_SECRET:'hook',TELEGRAM_OWNER_ID:owner,RUNNER_SECRET:'runner',GITHUB_TOKEN:'gh',GITHUB_REPOSITORY:'owner/repo',GITHUB_WORKFLOW:'render.yml',GITHUB_REF:'main'};
let calls=[],pending=[];
globalThis.fetch=async(url,opts)=>{calls.push({url,body:JSON.parse(opts.body)});return Response.json({ok:true});};
const ctx={waitUntil(p){pending.push(p)}};
async function msg(id,text,secret='hook',sender=owner){
  const r=await worker.fetch(new Request('https://test/telegram',{method:'POST',headers:{'X-Telegram-Bot-Api-Secret-Token':secret},body:JSON.stringify({update_id:id,message:{chat:{id:Number(sender),type:'private'},from:{id:Number(sender)},text}})}),env,ctx);
  await Promise.all(pending.splice(0));return r;
}
async function runner(path,body,secret='runner'){
  return worker.fetch(new Request('https://test/runner/'+path,{method:'POST',headers:{Authorization:'Bearer '+secret},body:JSON.stringify(body)}),env,ctx);
}
test('authorization, draft approval, idempotency, private dispatch, claim and finish',async()=>{
  assert.equal((await msg(1,'/styles','no')).status,401);
  assert.equal((await msg(2,'/new paint script secret idea','hook','444')).status,200);
  assert.equal(calls.length,0);
  assert.equal((await msg(3,'/new paint script Secret narration.')).status,200);
  const id=db.prepare('SELECT id FROM jobs').get().id;
  assert.match(calls[0].body.text,/Approve studio render/);
  assert.equal((await msg(3,'/new paint script Secret narration.')).status,200);
  assert.equal(db.prepare('SELECT count(*) n FROM jobs').get().n,1);
  assert.equal(calls.length,1);
  assert.equal((await msg(4,'/render '+id)).status,200);
  const dispatched=calls.find(c=>c.url.includes('github.com'));
  assert.deepEqual(dispatched.body,{ref:'main',inputs:{job_id:id}});
  assert.equal((await runner('claim',{id},'bad')).status,401);
  const claim=await (await runner('claim',{id})).json();
  assert.equal(claim.job.prompt,'Secret narration.');
  assert.equal((await (await runner('claim',{id})).json()).job,null);
  assert.equal((await runner('finish',{id,state:'delivered',token:'wrong',detail:'sent'})).status,409);
  assert.equal((await runner('finish',{id,state:'delivered',token:claim.job.run_token,detail:'sent'})).status,200);
  await msg(5,'/status '+id);
  assert.match(calls.at(-1).body.text,/delivered/);
});
test('cancel and no unsolicited jobs',async()=>{
  await msg(6,'/new puzzle scenes First scene.\nSecond scene.');
  const id=db.prepare("SELECT id FROM jobs WHERE state='draft'").get().id;
  await msg(7,'/cancel '+id);
  await msg(8,'/render '+id);
  assert.equal(db.prepare('SELECT state FROM jobs WHERE id=?').get(id).state,'cancelled');
  assert.equal((await (await runner('claim',{id})).json()).job,null);
});

test('studio help and grouped style menu are accurate and do not create jobs',async()=>{
  const before=db.prepare('SELECT count(*) n FROM jobs').get().n;
  await msg(9,'/start');
  const help=calls.at(-1).body.text;
  assert.match(help,/Cloud Video Studio/);
  assert.match(help,/7 Three\.js 3D/);
  assert.match(help,/8 animated 2D/);
  assert.match(help,/KittenTTS 2 Nano/);
  assert.match(help,/voice:female/);
  assert.match(help,/Render list/);
  assert.equal(calls.at(-1).body.reply_markup.inline_keyboard[0][0].callback_data,'list:0');
  assert.doesNotMatch(help,/Gemini/);
  await msg(10,'/styles');
  const list=calls.at(-1).body.text;
  for(const style of ['blocky','map','mechanical','physics','noir','hybrid','parallax','paint','puzzle','whiteboard','deadpan','editorial','stickman','stickman-pop','stickman-retro'])assert.match(list,new RegExp(style+' —'));
  await msg(11,'/style blocky');
  assert.match(calls.at(-1).body.text,/Roblox-inspired/);
  assert.match(calls.at(-1).body.text,/new blocky script/);
  await msg(12,'/style missing');
  assert.match(calls.at(-1).body.text,/Unknown style/);
  assert.equal(db.prepare('SELECT count(*) n FROM jobs').get().n,before);
  const health=await (await worker.fetch(new Request('https://test/health'),env,ctx)).json();
  assert.equal(health.bot_version,'studio-menu-v7-queue12');
});

async function callback(id,data,{sender=owner,chat=owner,type='private',secret='hook',messageId=100}={}){
  const r=await worker.fetch(new Request('https://test/telegram',{method:'POST',
    headers:{'X-Telegram-Bot-Api-Secret-Token':secret},body:JSON.stringify({
    update_id:id,callback_query:{id:'cb'+id,from:{id:Number(sender)},message:{chat:{id:Number(chat),type},message_id:messageId},data}
  })}),env,ctx);
  await Promise.all(pending.splice(0));return r;
}
const latestDraft=()=>db.prepare("SELECT id,prompt FROM jobs WHERE state='draft' ORDER BY rowid DESC LIMIT 1").get();
const stateOf=id=>db.prepare('SELECT state FROM jobs WHERE id=?').get(id).state;
const dispatchCount=()=>calls.filter(c=>c.url.includes('github.com')).length;
test('draft buttons and list allow choosing the exact script without typing an ID',async()=>{
  const before=dispatchCount();
  await msg(100,'/new blocky script [voice:female] A red robot buys a hat.');
  const first=latestDraft().id;
  assert.equal(calls.at(-1).body.reply_markup.inline_keyboard[0][0].callback_data,'render:'+first);
  await msg(101,'/new paint script A blue fish drives to school.');
  const second=latestDraft().id;
  await msg(102,'/render');
  const list=calls.at(-1).body;
  assert.match(list.text,/Render list/);
  const choices=list.reply_markup.inline_keyboard.flat();
  const choice=choices.find(b=>b.callback_data==='render:'+second+':0');
  assert.ok(choice);
  assert.match(choice.text,/blue fish/);
  assert.ok(choices.some(b=>b.callback_data==='render:'+first+':0'));
  assert.equal(dispatchCount(),before);
  await callback(103,choice.callback_data);
  assert.equal(stateOf(second),'queued');
  assert.equal(stateOf(first),'draft');
  assert.equal(dispatchCount(),before+1);
  const ack=calls.find(c=>c.url.endsWith('/answerCallbackQuery')&&c.body.callback_query_id==='cb103');
  assert.match(ack.body.text,/Queued/);
  const edited=calls.at(-1);
  assert.ok(edited.url.endsWith('/editMessageText'));
  assert.match(edited.body.text,/Render list/);
  assert.ok(edited.body.reply_markup.inline_keyboard.flat().some(b=>b.callback_data==='render:'+first+':0'));
  await callback(103,choice.callback_data);
  await callback(104,choice.callback_data); // stale keyboard with a new Telegram update
  assert.equal(dispatchCount(),before+1);
  await callback(105,'cancel:'+second);
  assert.equal(stateOf(second),'cancelled');
  await callback(106,'cancel:'+first);
  assert.equal(stateOf(first),'cancelled');
});
test('reject forged, group and unauthorized callbacks; only valid owner buttons mutate',async()=>{
  await msg(110,'/new blocky script A character waves.');
  const id=latestDraft().id;
  const start=dispatchCount();
  const before=calls.length;
  await callback(111,'render:'+id,{sender:'444'});
  await callback(112,'render:'+id,{chat:'444'});
  await callback(113,'render:'+id,{type:'group'});
  assert.equal((await callback(114,'render:'+id,{secret:'wrong'})).status,401);
  assert.equal(calls.length,before);
  await callback(115,'render:'+id+':0:extra');
  assert.match(calls.at(-1).body.text,/no longer valid/);
  assert.equal(stateOf(id),'draft');
  assert.equal(dispatchCount(),start);
  await callback(116,'status:'+id);
  assert.match(calls.at(-1).body.text,/draft/);
  await callback(117,'cancel:'+id);
  assert.equal(stateOf(id),'cancelled');
});
test('pagination exposes drafts beyond first page; queued list does not bypass quotas',async()=>{
  const ids=[];
  for(let i=0;i<7;i++){await msg(120+i,'/new paint script Fixture draft '+i+'.');ids.push(latestDraft().id);}
  const before=dispatchCount();
  await msg(127,'/renders');
  const first=calls.at(-1).body;
  assert.match(first.text,/page 1\/2/);
  assert.ok(first.reply_markup.inline_keyboard.flat().some(b=>b.callback_data==='list:1'));
  await callback(128,'list:1');
  const second=calls.at(-1).body;
  assert.match(second.text,/page 2\/2/);
  const target=second.reply_markup.inline_keyboard.flat().find(b=>b.callback_data.startsWith('render:'));
  assert.ok(target);
  assert.equal(dispatchCount(),before);
  const targetId=target.callback_data.split(':')[1];
  await callback(129,target.callback_data);
  assert.equal(stateOf(targetId),'queued');
  for(const id of ids)if(id!==targetId)assert.equal(stateOf(id),'draft');
  await callback(130,'cancel:'+targetId);
  assert.equal(stateOf(targetId),'cancelled');
});

test('fourth active job and thirteenth rolling-day attempt are rejected precisely',async()=>{
  db.exec('DELETE FROM jobs');
  const ids=[];
  for(let i=0;i<4;i++){
    await msg(140+i,'/new blocky script Limit test '+i);
    ids.push(latestDraft().id);
  }
  for(let i=0;i<4;i++)await callback(150+i,'render:'+ids[i]);
  assert.deepEqual(ids.map(stateOf),['queued','queued','queued','draft']);
  assert.match(calls.at(-1).body.text,/3\/3 active jobs/);
  for(let i=0;i<3;i++)await callback(160+i,'cancel:'+ids[i]);
  // Six attempts no longer block approval; failed attempts still count.
  const now=Math.floor(Date.now()/1000);
  for(let i=0;i<6;i++){
    const id=(i+1).toString(16).padStart(12,'0');
    db.prepare("INSERT INTO jobs(id,chat_id,style,kind,prompt,state,created_at,updated_at) VALUES (?,?,?,?,?,'failed',?,?)")
      .run(id,owner,'paint','script','Fixture only',now,now);
  }
  await callback(164,'render:'+ids[3]);
  assert.equal(stateOf(ids[3]),'queued');
  db.prepare("UPDATE jobs SET state='delivered' WHERE id=?").run(ids[3]);
  // Five more completed attempts reach exactly twelve.
  for(let i=6;i<11;i++){
    const id=(i+1).toString(16).padStart(12,'0');
    db.prepare("INSERT INTO jobs(id,chat_id,style,kind,prompt,state,created_at,updated_at) VALUES (?,?,?,?,?,'delivered',?,?)")
      .run(id,owner,'paint','script','Fixture only',now,now);
  }
  await msg(165,'/new stickman-pop Another fixture.');
  const draft=latestDraft().id,before=dispatchCount();
  await callback(166,'render:'+draft);
  assert.equal(stateOf(draft),'draft');
  assert.match(calls.at(-1).body.text,/12\/12 attempts used/);
  assert.match(calls.at(-1).body.text,/Next slot in about/);
  assert.equal(dispatchCount(),before);
  // One old attempt expires; approval works without recreating the draft.
  db.prepare("UPDATE jobs SET updated_at=? WHERE id=?").run(now-86402,'000000000001');
  await callback(167,'render:'+draft);
  assert.equal(stateOf(draft),'queued');
  await callback(168,'render:'+draft);
  assert.match(calls.at(-1).body.text,/already queued/);
  db.exec('DELETE FROM jobs');
});


test('short multiline voice command creates a real draft and can be rendered from the list',async()=>{
  // Isolated fixture rows, no external render or provider calls.
  db.exec('DELETE FROM jobs');
  const story='[voice:male] In this village, hats could talk.\n\nA student bought a red hat.\n\nIt wouldn’t stop singing.';
  const before=dispatchCount();
  await msg(200,'/new blocky '+story);
  const draft=latestDraft();
  assert.equal(draft.prompt,story);
  const row=db.prepare('SELECT style,kind,state FROM jobs WHERE id=?').get(draft.id);
  assert.equal(row.style,'blocky');assert.equal(row.kind,'script');assert.equal(row.state,'draft');
  assert.ok(calls.at(-1).body.reply_markup.inline_keyboard.flat().some(b=>b.callback_data==='render:'+draft.id));
  await callback(201,'list:0');
  assert.match(calls.at(-1).body.text,/1 drafts\/active jobs/);
  const chosen=calls.at(-1).body.reply_markup.inline_keyboard.flat().find(b=>b.callback_data==='render:'+draft.id+':0');
  assert.ok(chosen);assert.match(chosen.text,/In this village/);
  assert.equal(dispatchCount(),before);
  await callback(202,chosen.callback_data);
  assert.equal(stateOf(draft.id),'queued');assert.equal(dispatchCount(),before+1);
  await callback(203,chosen.callback_data);
  assert.equal(dispatchCount(),before+1);
  const claim=await (await runner('claim',{id:draft.id})).json();
  assert.equal(claim.job.prompt,story);
  assert.equal(claim.job.kind,'script');
});
test('short commands preserve script defaults and explicit modes; invalid drafts explain the issue',async()=>{
  db.exec('DELETE FROM jobs');
  for(const [i,text,style,kind,prompt] of [
    [210,'/new BLOCKY [voice:Grace] A fish yawns.','blocky','script','[voice:Grace] A fish yawns.'],
    [211,'/new paint A blue hat.','paint','script','A blue hat.'],
    [212,'/new noir idea A lost key','noir','idea','A lost key'],
    [213,'/new whiteboard scenes One.\nTwo.','whiteboard','scenes','One.\nTwo.'],
    [214,'/new blocky script [voice:female] The end.','blocky','script','[voice:female] The end.'],
    [215,'[voice:Max] A plain story.','paint','script','[voice:Max] A plain story.'],
  ]){
    await msg(i,text);const row=db.prepare('SELECT style,kind,prompt FROM jobs ORDER BY rowid DESC LIMIT 1').get();
    assert.deepEqual({...row},{style,kind,prompt});
  }
  const count=db.prepare('SELECT count(*) n FROM jobs').get().n;
  for(const [i,text,error] of [[216,'/new blocky script',/missing narration/],[217,'/new missing A story.',/Unknown style/],[218,'/new blocky [voice:male]',/Add your story/],[219,'/new blocky [voice:invalid] A story.',/Unsupported voice/],[220,'/new blocky '+'x'.repeat(2801),/too long/],[221,'/new',/Choose a style/]]){
    await msg(i,text);assert.match(calls.at(-1).body.text,error);assert.equal(db.prepare('SELECT count(*) n FROM jobs').get().n,count);
  }
  await msg(222,'/renders');assert.match(calls.at(-1).body.text,/6 drafts\/active jobs/);
  db.exec('DELETE FROM jobs');await callback(223,'list:0');assert.match(calls.at(-1).body.text,/new blocky \[voice:male\]/);
});

test('new stickman variants create owner-approved drafts without extra providers',async()=>{
  db.exec('DELETE FROM jobs');
  for(const [i,style] of [[301,'stickman'],[302,'stickman-pop'],[303,'stickman-retro']]){
    await msg(i,'/new '+style+' [voice:female] A boy walks into a shop.');
    const row=db.prepare('SELECT id,style,kind,prompt,state FROM jobs ORDER BY rowid DESC LIMIT 1').get();
    assert.equal(row.style,style); assert.equal(row.state,'draft');assert.equal(row.kind,'script');assert.match(row.prompt,/voice:female/);
    assert.equal(calls.at(-1).body.reply_markup.inline_keyboard[0][0].callback_data,'render:'+row.id);
  }
  db.exec('DELETE FROM jobs');
});
