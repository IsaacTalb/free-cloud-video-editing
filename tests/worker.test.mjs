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
  assert.match(calls[0].body.text,/Approve storyboard/);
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
