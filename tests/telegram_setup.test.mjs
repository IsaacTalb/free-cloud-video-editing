import {test} from 'node:test';
import assert from 'node:assert/strict';
import {configureTelegram,commands} from '../runner/update_telegram.mjs';
const env={TELEGRAM_BOT_TOKEN:'fixture',TELEGRAM_WEBHOOK_SECRET:'hook',TELEGRAM_OWNER_ID:'123',WORKER_URL:'https://studio.example'};
function mock(info){
  const calls=[];let saved=[],current={...info};
  const fetcher=async(url,opts)=>{
    const method=url.split('/').at(-1),body=JSON.parse(opts.body);calls.push({method,body});
    if(method==='setWebhook')current={...current,url:body.url,allowed_updates:body.allowed_updates};
    if(method==='setMyCommands')saved=body.commands;
    return Response.json({ok:true,result:method==='getWebhookInfo'?current:method==='getMyCommands'?saved:true});
  };
  return {calls,fetcher};
}
test('existing webhook gains callback_query without dropping pending updates; owner menu verified',async()=>{
  const {calls,fetcher}=mock({url:'https://studio.example/telegram',allowed_updates:['message'],max_connections:40});
  assert.deepEqual(await configureTelegram(env,fetcher),{updated:true});
  const set=calls.find(c=>c.method==='setWebhook').body;
  assert.deepEqual(set.allowed_updates,['message','callback_query']);
  assert.equal(set.drop_pending_updates,false);
  assert.equal(set.url,'https://studio.example/telegram');
  assert.deepEqual(calls.find(c=>c.method==='setMyCommands').body,{scope:{type:'chat',chat_id:123},commands});
});
test('configuration refuses to replace a different webhook or register an unregistered bot',async()=>{
  for(const url of ['https://other.example/telegram','']){
    const {calls,fetcher}=mock({url});
    if(url)await assert.rejects(()=>configureTelegram(env,fetcher),/Existing webhook/);
    else assert.deepEqual(await configureTelegram(env,fetcher),{updated:false,reason:'unregistered'});
    assert.deepEqual(calls.map(c=>c.method),['getWebhookInfo']);
  }
});
