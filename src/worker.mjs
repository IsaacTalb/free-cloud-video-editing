import styles from './styles.json' with { type: 'json' };
const json=(data,status=200)=>Response.json(data,{status});
const now=()=>Math.floor(Date.now()/1000);
const idPattern=/^[a-f0-9]{12}$/;
const safeEqual=(a,b)=>{
  if(typeof a!=='string'||typeof b!=='string'||!b||a.length!==b.length)return false;
  let n=0;for(let i=0;i<a.length;i++)n|=a.charCodeAt(i)^b.charCodeAt(i);return n===0;
};
const db=(env,sql,...args)=>env.DB.prepare(sql).bind(...args);
const configured=env=>['TELEGRAM_BOT_TOKEN','TELEGRAM_WEBHOOK_SECRET','TELEGRAM_OWNER_ID','RUNNER_SECRET','GITHUB_TOKEN'].every(k=>typeof env[k]==='string'&&env[k].length>0)&&/^\d+$/.test(env.TELEGRAM_OWNER_ID);
async function say(env,text){
  const res=await fetch('https://api.telegram.org/bot'+env.TELEGRAM_BOT_TOKEN+'/sendMessage',{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({chat_id:env.TELEGRAM_OWNER_ID,text})
  });
  if(!res.ok||!(await res.json()).ok)throw Error('telegram reply failed');
}
const styleList=()=>Object.entries(styles).map(([id,s])=>id+' — '+s.label).join('\n');
const help=()=>'Send a script directly (paint comedy), or choose a style:\n/new blocky script <your story>\n/new physics idea <topic>\n/new whiteboard scenes <one scene per line>\n/styles — all creative briefs\n/render <job id> — approve a render\n/status [job id]\n/cancel <job id>\nSupports 7 Three.js 3D styles and 5 procedural 2D styles. Drafts require explicit /render approval.';
async function dispatch(env){
  // A conditional D1 update is the dispatch throttle, including webhook redeliveries.
  const t=now();
  const row=await db(env,`UPDATE jobs SET dispatched_at=? WHERE id=(
    SELECT id FROM jobs WHERE state='queued' AND (dispatched_at IS NULL OR dispatched_at<?)
    AND NOT EXISTS(SELECT 1 FROM jobs WHERE state='running')
    ORDER BY created_at,id LIMIT 1) RETURNING id`,t,t-600).first();
  if(!row)return;
  const repo=env.GITHUB_REPOSITORY, wf=env.GITHUB_WORKFLOW, ref=env.GITHUB_REF;
  if(!/^[\w.-]+\/[\w.-]+$/.test(repo)||!/^[\w.-]+\.yml$/.test(wf)||!ref)throw Error('invalid GitHub config');
  const res=await fetch('https://api.github.com/repos/'+repo+'/actions/workflows/'+wf+'/dispatches',{
    method:'POST',headers:{Authorization:'Bearer '+env.GITHUB_TOKEN,'Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'cloud-video-studio'},
    body:JSON.stringify({ref,inputs:{job_id:row.id}})
  });
  if(!res.ok)throw Error('GitHub dispatch failed: '+res.status);
}
async function telegram(req,env,ctx){
  if(!safeEqual(req.headers.get('X-Telegram-Bot-Api-Secret-Token'),env.TELEGRAM_WEBHOOK_SECRET))return json({error:'unauthorized'},401);
  const update=await req.json(), m=update.message;
  if(!m||m.chat?.type!=='private'||String(m.chat.id)!==env.TELEGRAM_OWNER_ID||String(m.from?.id)!==env.TELEGRAM_OWNER_ID||typeof m.text!=='string'||!Number.isSafeInteger(update.update_id))return json({ok:true});
  const t=now();
  const seen=await db(env,'INSERT OR IGNORE INTO updates VALUES (?,?) RETURNING id',update.update_id,t).first();
  if(!seen)return json({ok:true});
  const input=m.text.trim();let reply=help(), enqueue=false;
  if(input==='/styles')reply=styleList()+'\n\n7 styles render in Three.js 3D WebGL; 5 render via distinct procedural 2D Canvas pipelines.';
  else if(input==='/start'||input==='/help')reply=help();
  else if(input==='/status'){
    const {results}=await db(env,'SELECT id,style,state,detail FROM jobs ORDER BY created_at DESC LIMIT 6').all();
    reply=results.map(j=>j.id+' • '+j.style+' • '+j.state+(j.detail?' • '+j.detail:'')).join('\n')||'No jobs yet.';
  }else if(input.startsWith('/status ')){
    const id=input.slice(8).trim();
    const j=idPattern.test(id)&&await db(env,'SELECT id,style,state,detail FROM jobs WHERE id=?',id).first();
    reply=j?j.id+' • '+j.style+' • '+j.state+(j.detail?' • '+j.detail:''):'Job not found.';
  }else if(input.startsWith('/render ')){
    const id=input.slice(8).trim();
    const changed=idPattern.test(id)&&await db(env,`UPDATE jobs SET state='queued',updated_at=? WHERE id=? AND state='draft'
      AND (SELECT count(*) FROM jobs WHERE state IN ('queued','running'))<3
      AND (SELECT count(*) FROM jobs WHERE state IN ('queued','running','delivered','failed','needs_review') AND updated_at>=?)<6 RETURNING id`,t,id,t-86400).first();
    if(changed){reply='Queued '+id+'. I will send a 9:16 preview after rendering. Use /status '+id;enqueue=true;}
    else reply='Not queued. Check the job ID/state and the 3-active / 6-per-day limits.';
  }else if(input.startsWith('/cancel ')){
    const id=input.slice(8).trim();
    const j=idPattern.test(id)&&await db(env,"UPDATE jobs SET state='cancelled',updated_at=? WHERE id=? AND state IN ('draft','queued') RETURNING id",t,id).first();
    reply=j?'Cancelled '+id:'Cannot cancel (not found or already running).';
  }else{
    const match=input.match(/^\/new\s+(\S+)\s+(script|idea|scenes)\s+([\s\S]+)$/)||(!input.startsWith('/')&&input?[input,'paint','script',input]:null);
    if(match&&Object.hasOwn(styles,match[1])&&match[3].length<=2800){
      const [,style,kind,prompt]=match,id=crypto.randomUUID().replaceAll('-','').slice(0,12);
      await db(env,"INSERT INTO jobs(id,chat_id,style,kind,prompt,state,created_at,updated_at) VALUES (?,?,?,?,?,'draft',?,?)",id,env.TELEGRAM_OWNER_ID,style,kind,prompt,t,t).run();
      reply='Draft '+id+'\n'+styles[style].label+' • vertical 9:16 • target '+styles[style].seconds+'s (actual narration may differ)\n'+styles[style].direction+'\n\n'+prompt.slice(0,450)+'\n\nApprove storyboard preview: /render '+id;
    }
  }
  if(enqueue)ctx.waitUntil(dispatch(env).catch(()=>{}));
  // The mutation is durable before replying. Do not retrigger work if Telegram retries.
  await say(env,reply);
  return json({ok:true});
}
async function runner(req,env,path){
  if(!safeEqual(req.headers.get('Authorization'),'Bearer '+env.RUNNER_SECRET))return json({error:'unauthorized'},401);
  const body=await req.json(),id=body.id,t=now();
  if(!idPattern.test(id)||!id)return json({error:'invalid id'},400);
  if(path==='/runner/claim'){
    const token=crypto.randomUUID();
    const j=await db(env,`UPDATE jobs SET state='running',updated_at=?,run_token=? WHERE id=? AND state='queued'
      AND NOT EXISTS(SELECT 1 FROM jobs WHERE state='running') RETURNING id,style,kind,prompt,run_token`,t,token,id).first();
    return json({job:j?{...j,profile:styles[j.style]}:null});
  }
  if(path==='/runner/finish'){
    if(!['delivered','failed','needs_review'].includes(body.state)||typeof body.token!=='string'||typeof body.detail!=='string'||body.detail.length>160)return json({error:'invalid state'},400);
    const j=await db(env,`UPDATE jobs SET state=?,detail=?,updated_at=?,run_token=NULL WHERE id=? AND state='running' AND run_token=? RETURNING id`,body.state,body.detail,t,id,body.token).first();
    return json({ok:!!j},j?200:409);
  }
  return json({error:'not found'},404);
}
export default {
  async fetch(req,env,ctx){
    const path=new URL(req.url).pathname;
    if(path==='/health'&&req.method==='GET')return json({service:'cloud-video-studio',configured:configured(env)});
    if(req.method!=='POST')return json({error:'not found'},404);
    if(!configured(env))return json({error:'not configured'},503);
    if(Number(req.headers.get('Content-Length')||0)>60000)return json({error:'too large'},413);
    try{
      if(path==='/telegram')return await telegram(req,env,ctx);
      if(path.startsWith('/runner/'))return await runner(req,env,path);
      return json({error:'not found'},404);
    }catch{return json({error:'request failed'},500);}
  },
  async scheduled(event,env,ctx){
    if(!configured(env))return;
    ctx.waitUntil((async()=>{
      const t=now();
      await db(env,"UPDATE jobs SET state='needs_review',detail='Runner expired; inspect Kaggle before retrying.',run_token=NULL,updated_at=? WHERE state='running' AND updated_at<?",t,t-7200).run();
      await db(env,"DELETE FROM jobs WHERE state NOT IN ('running','queued') AND updated_at<?",t-604800).run();
      await db(env,"DELETE FROM updates WHERE created_at<?",t-604800).run();
      await dispatch(env);
    })().catch(()=>{}));
  }
};
