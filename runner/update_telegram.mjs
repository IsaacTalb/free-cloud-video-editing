// Update only the existing video Worker's webhook, and add private command hints.
import {pathToFileURL} from 'node:url';
export const commands=[
  {command:'renders',description:'Open render list (tap a draft to render)'},
  {command:'status',description:'Recent jobs and progress'},
  {command:'styles',description:'Browse the 12 video styles'},
  {command:'start',description:'Open studio menu'},
  {command:'help',description:'Show studio instructions'},
];
export async function configureTelegram(env,fetcher=fetch){
  const token=env.TELEGRAM_BOT_TOKEN,secret=env.TELEGRAM_WEBHOOK_SECRET,owner=Number(env.TELEGRAM_OWNER_ID);
  if(!token||!secret||!Number.isSafeInteger(owner)||owner<=0||!env.WORKER_URL)throw Error('Missing or invalid Telegram deployment settings');
  const u=new URL(env.WORKER_URL);
  if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash||!['','/'].includes(u.pathname))throw Error('Invalid Worker origin');
  const endpoint=u.origin+'/telegram';
  const call=async(method,data={})=>{
    const res=await fetcher('https://api.telegram.org/bot'+token+'/'+method,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    const result=await res.json();
    if(!res.ok||!result.ok)throw Error('Telegram API setup request failed');
    return result.result;
  };
  const existing=await call('getWebhookInfo');
  if(!existing.url)return {updated:false,reason:'unregistered'};
  if(existing.url!==endpoint||existing.has_custom_certificate)throw Error('Existing webhook is not the expected Worker; left unchanged');
  const desired=['message','callback_query'];
  if(!Array.isArray(existing.allowed_updates)||desired.some(x=>!existing.allowed_updates.includes(x))){
    await call('setWebhook',{url:endpoint,secret_token:secret,allowed_updates:desired,drop_pending_updates:false,
      ...(Number.isInteger(existing.max_connections)?{max_connections:existing.max_connections}:{})});
  }
  const checked=await call('getWebhookInfo');
  if(checked.url!==endpoint||!Array.isArray(checked.allowed_updates)||desired.some(x=>!checked.allowed_updates.includes(x)))throw Error('Webhook update could not be verified');
  const scope={type:'chat',chat_id:owner};
  await call('setMyCommands',{scope,commands});
  const actual=await call('getMyCommands',{scope});
  if(!Array.isArray(actual)||commands.some(cmd=>!actual.some(g=>g.command===cmd.command&&g.description===cmd.description)))throw Error('Private commands could not be verified');
  return {updated:true};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  try{
    const result=await configureTelegram(process.env);
    console.log(result.updated?'Verified callback-enabled webhook and private Telegram command menu.':'No webhook registered yet; run the setup script first.');
  }catch{
    console.error('Telegram menu setup failed. Existing webhook was not intentionally replaced. Inspect deployment settings.');
    process.exitCode=1;
  }
}
