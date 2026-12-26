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
async function telegramApi(env,method,data,{allowUnchanged=false}={}){
  const res=await fetch('https://api.telegram.org/bot'+env.TELEGRAM_BOT_TOKEN+'/'+method,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
  });
  const result=await res.json();
  if(res.ok&&result.ok)return;
  if(allowUnchanged&&res.status===400&&typeof result.description==='string'&&result.description.toLowerCase().includes('message is not modified'))return;
  throw Error('telegram reply failed');
}
const button=(text,callback_data)=>({text,callback_data});
const listButton=()=>button('📋 Render list','list:0');
const menu=()=>[[listButton(),button('📊 Status','recent')],[button('🎨 Styles','styles')]];
const view=(text,rows=menu(),notice='')=>({text,rows,notice});
const short=(text,max=48)=>{
  const chars=Array.from(String(text||'').replace(/^\[voice:[^\]]+\]\s*/i,'').replace(/\s+/g,' ').trim());
  return chars.slice(0,max).join('')+(chars.length>max?'…':'');
};
const privateChat=(chat,env)=>chat?.type==='private'&&String(chat.id)===env.TELEGRAM_OWNER_ID;
async function say(env,result,messageId=null){
  const body={chat_id:env.TELEGRAM_OWNER_ID,text:result.text,reply_markup:{inline_keyboard:result.rows}};
  if(messageId!==null){
    await telegramApi(env,'editMessageText',{...body,message_id:messageId},{allowUnchanged:true});
  }else await telegramApi(env,'sendMessage',body);
}
const BOT_VERSION='studio-menu-v7-queue12';
const ACTIVE_LIMIT=3, DAILY_LIMIT=12, DAY_SECONDS=86400;
const styleList=()=>{
  const group=prefix=>Object.entries(styles).filter(([,s])=>s.tier.startsWith(prefix)).map(([id,s])=>id+' — '+s.label).join('\n');
  return '🎬 VIDEO STYLES\n\n3D & 2.5D • Three.js\n'+group('3D')+
    '\n\n2D • Illustrated Canvas\n'+group('2D')+
    '\n\n/style <id> — details and example command\n/new <style> script <your narration>';
};
const help=()=>[
  '🎬 Cloud Video Studio',
  '15 styles • Vertical 9:16 Shorts / Reels / TikTok',
  '',
  '1. Choose your style: /styles',
  '2. Create a draft:',
  '/new blocky [voice:male] <your story>',
  '/new blocky script <your story> (also works)',
  '/new stickman [voice:male] <your story>',
  '/new stickman-pop <your story> (colorful)',
  '/new stickman-retro <your story> (dark retro)',
  '/new whiteboard scenes <one narrated scene per line>',
  '/new physics idea <topic>',
  'Or send narration directly (defaults to paint).',
  'Voice: [voice:male] or [voice:female]. Script mode is optional.',
  '3. Tap 🎬 Render on your draft, or open 📋 Render list.',
  'Queue limits: '+ACTIVE_LIMIT+' active jobs / '+DAILY_LIMIT+' attempts per rolling 24 hours. Failed render attempts count.',
  '',
  '/style <id> — style details',
  '/renders (or /render) — clickable draft and active render list',
  '/status [job id] — progress',
  '/render <job id> and /cancel <job id> still work manually.',
  '',
  'Studio engine: 7 Three.js 3D/2.5D and 8 animated 2D styles, captions, narration and planned contextual sound effects. Offline KittenTTS 2 Nano speech (English; male/female choices). Idea mode needs an attached local model. Results are procedural renders; review before publishing.',
].join('\n');
const describeStyle=id=>{
  if(!Object.hasOwn(styles,id))return 'Unknown style. Send /styles for available choices.';
  const s=styles[id];
  return '🎨 '+s.label+' ('+id+')\n'+s.tier+' • 9:16 • target '+s.seconds+'s\n'+s.direction+
    '\n\nTry: /new '+id+' [voice:male] <your narration>\nOr: /new '+id+' script <your narration>\nFor scene lists: /new '+id+' scenes <one narrated scene per line>';
};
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
const PAGE_SIZE=5;
const MAX_PAGE=999;
const statusLine=j=>j.id+' • '+j.style+' • '+j.state+(j.detail?' • '+j.detail:'');
const stateIcon=state=>({draft:'📝',queued:'⏳',running:'🎬',delivered:'✅',failed:'❌',needs_review:'⚠️',cancelled:'🚫'})[state]||'•';
const jobLabel=j=>(styles[j.style]?.label||j.style)+' — '+short(j.prompt,38);
function detailView(j,notice=''){
  if(!j)return view('Job not found or expired.',[[listButton()]],notice||'Job not found.');
  const rows=[];
  if(j.state==='draft')rows.push([button('🎬 Render','render:'+j.id),button('✖ Cancel','cancel:'+j.id)]);
  else if(j.state==='queued')rows.push([button('✖ Cancel queued job','cancel:'+j.id)]);
  rows.push([button('🔄 Refresh status','status:'+j.id),listButton()]);
  const text=stateIcon(j.state)+' '+statusLine(j)+'\n\n'+jobLabel(j);
  return view((notice?notice+'\n\n':'')+text,rows,notice);
}
async function jobById(env,id){
  return typeof id==='string'&&idPattern.test(id)?await db(env,'SELECT id,style,state,detail,prompt FROM jobs WHERE id=? AND chat_id=?',id,env.TELEGRAM_OWNER_ID).first():null;
}
async function renderList(env,requestedPage=0,notice=''){
  const owner=env.TELEGRAM_OWNER_ID;
  const where="chat_id=? AND state IN ('draft','queued','running')";
  const count=(await db(env,'SELECT count(*) n FROM jobs WHERE '+where,owner).first()).n;
  const pages=Math.max(1,Math.ceil(count/PAGE_SIZE)),page=Math.max(0,Math.min(requestedPage,pages-1,MAX_PAGE));
  const {results}=await db(env,'SELECT id,style,state,prompt FROM jobs WHERE '+where+" ORDER BY CASE state WHEN 'draft' THEN 0 WHEN 'running' THEN 1 ELSE 2 END, created_at DESC,id DESC LIMIT ? OFFSET ?",owner,PAGE_SIZE,page*PAGE_SIZE).all();
  const rows=results.map(j=>[j.state==='draft'?button('🎬 Render: '+jobLabel(j),'render:'+j.id+':'+page):button(stateIcon(j.state)+' '+jobLabel(j),'status:'+j.id)]);
  const nav=[];
  if(page>0)nav.push(button('‹ Previous','list:'+(page-1)));
  if(page+1<pages&&page<MAX_PAGE)nav.push(button('Next ›','list:'+(page+1)));
  if(nav.length)rows.push(nav);
  rows.push([button('🔄 Refresh list','list:'+page),button('📊 Recent jobs','recent')]);
  const detail=results.length?results.map(j=>stateIcon(j.state)+' '+j.state.toUpperCase()+' • '+jobLabel(j)).join('\n'):'No drafts or active renders yet. Create one with:\n/new blocky [voice:male] Your story here.\nThen tap Render this draft or return to this list.';
  return view((notice?notice+'\n\n':'')+'📋 Render list • '+count+' drafts/active jobs • page '+(page+1)+'/'+pages+'\n\n'+detail+'\n\nTap a draft to approve that exact render. Tap active jobs for status.',rows,notice);
}
async function recentJobs(env){
  const {results}=await db(env,'SELECT id,style,state,detail,prompt FROM jobs WHERE chat_id=? ORDER BY created_at DESC,id DESC LIMIT 6',env.TELEGRAM_OWNER_ID).all();
  return view(results.length?results.map(statusLine).join('\n'):'No jobs yet.',[...results.map(j=>[button(stateIcon(j.state)+' '+jobLabel(j),'status:'+j.id)]),[listButton()]]);
}
async function approve(env,id,t){
  if(typeof id!=='string'||!idPattern.test(id))return 'Job not found.';
  const changed=await db(env,`UPDATE jobs SET state='queued',updated_at=? WHERE id=? AND chat_id=? AND state='draft'
      AND (SELECT count(*) FROM jobs WHERE state IN ('queued','running'))<?
      AND (SELECT count(*) FROM jobs WHERE state IN ('queued','running','delivered','failed','needs_review') AND updated_at>=?)<? RETURNING id`,t,id,env.TELEGRAM_OWNER_ID,ACTIVE_LIMIT,t-DAY_SECONDS,DAILY_LIMIT).first();
  if(changed)return '';
  // The conditional UPDATE above remains the atomic gate; diagnostics are read-only.
  const job=await jobById(env,id);
  if(!job)return 'Job not found or expired.';
  if(job.state!=='draft')return 'Not queued: this job is already '+job.state+'.';
  const active=(await db(env,"SELECT count(*) n FROM jobs WHERE state IN ('queued','running')").first()).n;
  if(active>=ACTIVE_LIMIT)return 'Not queued: '+active+'/'+ACTIVE_LIMIT+' active jobs. Wait for a render to finish or cancel a queued job.';
  const daily=(await db(env,"SELECT count(*) n FROM jobs WHERE state IN ('queued','running','delivered','failed','needs_review') AND updated_at>=?",t-DAY_SECONDS).first()).n;
  if(daily>=DAILY_LIMIT){
    const slot=await db(env,"SELECT updated_at FROM jobs WHERE state IN ('queued','running','delivered','failed','needs_review') AND updated_at>=? ORDER BY updated_at,id LIMIT 1 OFFSET ?",t-DAY_SECONDS,daily-DAILY_LIMIT).first();
    if(slot){
      const minutes=Math.max(1,Math.ceil((slot.updated_at+DAY_SECONDS+1-t)/60));
      const wait=(minutes>=60?Math.floor(minutes/60)+'h ':'')+(minutes%60)+'m';
      return 'Not queued: '+daily+'/'+DAILY_LIMIT+' attempts used in the rolling 24 hours (failed attempts count). Next slot in about '+wait+'. Your draft is saved.';
    }
    return 'Not queued: daily attempt limit reached. Your draft is saved.';
  }
  return 'Not queued: the queue changed. Your draft is saved; tap Render again.';
}
async function cancelJob(env,id,t){
  const j=typeof id==='string'&&idPattern.test(id)&&await db(env,"UPDATE jobs SET state='cancelled',updated_at=? WHERE id=? AND chat_id=? AND state IN ('draft','queued') RETURNING id",t,id,env.TELEGRAM_OWNER_ID).first();
  return j?'Cancelled '+id+'.':'Cannot cancel (not found or already running).';
}
async function runAction(env,ctx,input,t){
  if(input.kind==='list')return renderList(env,input.page);
  if(input.kind==='recent')return recentJobs(env);
  if(input.kind==='styles')return view(styleList());
  if(input.kind==='status')return detailView(await jobById(env,input.id));
  if(input.kind==='render'){
    const error=await approve(env,input.id,t);
    if(!error)ctx.waitUntil(dispatch(env).catch(()=>{}));
    const notice=error||'Queued '+input.id+'. Your 9:16 studio render is waiting.';
    return input.page!==undefined?renderList(env,input.page,notice):detailView(await jobById(env,input.id),notice);
  }
  if(input.kind==='cancel'){const notice=await cancelJob(env,input.id,t);return detailView(await jobById(env,input.id),notice);}
  return view(help());
}
function callbackAction(data){
  if(data==='recent'||data==='styles')return {kind:data};
  const list=data.match(/^list:(0|[1-9]\d{0,2})$/);
  if(list)return {kind:'list',page:Number(list[1])};
  const action=data.match(/^(render|status|cancel):([a-f0-9]{12})(?::(0|[1-9]\d{0,2}))?$/);
  if(!action||action[3]!==undefined&&action[1]!=='render')return null;
  return {kind:action[1],id:action[2],...(action[3]!==undefined?{page:Number(action[3])}:{})};
}
const supportedVoices=new Set(['male','female','danny','max','otis','vincent','grace','eleanor','martha','serena','iris','edith']);
function parseDraft(input){
  let style='paint',kind='script',prompt=input;
  if(/^\/new(?:\s|$)/i.test(input)){
    const command=input.match(/^\/new\s+(\S+)(?:\s+([\s\S]*))?$/i);
    if(!command)return {error:'Choose a style and add your story. Example: /new blocky [voice:male] A robot finds a book.'};
    style=command[1].toLowerCase();
    if(!Object.hasOwn(styles,style))return {error:'Unknown style. Tap 🎨 Styles or send /styles to choose one.'};
    prompt=(command[2]||'').trim();
    const mode=prompt.match(/^(script|idea|scenes)(?:\s+([\s\S]*))?$/i);
    if(mode){kind=mode[1].toLowerCase();prompt=(mode[2]||'').trim();}
  }else if(!input||input.startsWith('/'))return null;
  if(!prompt)return {error:'Your draft is missing narration. Example: /new '+style+' [voice:male] A robot finds a book.'};
  if(/^\[voice:/i.test(prompt)){
    const voice=prompt.match(/^\[voice:([^\]]+)\]\s*/i);
    if(!voice||!supportedVoices.has(voice[1].trim().toLowerCase()))return {error:'Unsupported voice. Use [voice:male], [voice:female] or a named Kitten voice.'};
    if(!prompt.slice(voice[0].length).trim())return {error:'Add your story after the voice choice. No draft was created.'};
  }
  if(prompt.length>2800)return {error:'Your story is too long (maximum 2,800 characters). Shorten it and resend; no draft was created.'};
  return {style,kind,prompt};
}
async function telegram(req,env,ctx){
  if(!safeEqual(req.headers.get('X-Telegram-Bot-Api-Secret-Token'),env.TELEGRAM_WEBHOOK_SECRET))return json({error:'unauthorized'},401);
  const update=await req.json(),m=update.message,c=update.callback_query;
  if(!Number.isSafeInteger(update.update_id))return json({ok:true});
  const validMessage=m&&privateChat(m.chat,env)&&String(m.from?.id)===env.TELEGRAM_OWNER_ID&&typeof m.text==='string';
  const validCallback=c&&privateChat(c.message?.chat,env)&&String(c.from?.id)===env.TELEGRAM_OWNER_ID
    &&Number.isSafeInteger(c.message?.message_id)&&typeof c.id==='string'&&c.id.length<=128&&typeof c.data==='string'&&c.data.length<=64;
  if(!validMessage&&!validCallback)return json({ok:true});
  const t=now();
  const seen=await db(env,'INSERT OR IGNORE INTO updates VALUES (?,?) RETURNING id',update.update_id,t).first();
  if(!seen){
    if(validCallback)await telegramApi(env,'answerCallbackQuery',{callback_query_id:c.id}).catch(()=>{});
    return json({ok:true});
  }
  if(validCallback){
    const action=callbackAction(c.data);
    if(!action){
      await telegramApi(env,'answerCallbackQuery',{callback_query_id:c.id,text:'This button is no longer valid.'}).catch(()=>{});
      return json({ok:true});
    }
    let result;
    try{result=await runAction(env,ctx,action,t);}
    catch{
      await telegramApi(env,'answerCallbackQuery',{callback_query_id:c.id,text:'Could not update this job. Check its status.'}).catch(()=>{});
      return json({ok:true});
    }
    await telegramApi(env,'answerCallbackQuery',{callback_query_id:c.id,...(result.notice?{text:short(result.notice,180)}:{})}).catch(()=>{});
    // Edit the original bot message; a stale button cannot cause another render.
    await say(env,result,c.message.message_id);
    return json({ok:true});
  }
  const input=m.text.trim();let result=view(help());
  if(input==='/styles')result=await runAction(env,ctx,{kind:'styles'},t);
  else if(input.startsWith('/style '))result=view(describeStyle(input.slice(7).trim().toLowerCase()));
  else if(input==='/status')result=await runAction(env,ctx,{kind:'recent'},t);
  else if(['/renders','/render','/renderlist','/queue'].includes(input))result=await runAction(env,ctx,{kind:'list',page:0},t);
  else if(/^\/(status|render|cancel) /.test(input)){
    const [command,...tail]=input.split(' ');
    result=await runAction(env,ctx,{kind:command.slice(1),id:tail.join(' ').trim()},t);
  }else if(input!=='/start'&&input!=='/help'){
    const draft=parseDraft(input);
    if(draft?.error)result=view(draft.error);
    else if(draft){
      const {style,kind,prompt}=draft,id=crypto.randomUUID().replaceAll('-','').slice(0,12);
      await db(env,"INSERT INTO jobs(id,chat_id,style,kind,prompt,state,created_at,updated_at) VALUES (?,?,?,?,?,'draft',?,?)",id,env.TELEGRAM_OWNER_ID,style,kind,prompt,t,t).run();
      result=view('Draft '+id+'\n'+styles[style].label+' • '+styles[style].tier+' • 9:16 • target '+styles[style].seconds+'s (actual duration may differ)\n'+styles[style].direction+'\n\n'+prompt.slice(0,450)+'\n\nApprove studio render by tapping 🎬 Render below.',[[button('🎬 Render this draft','render:'+id),button('✖ Cancel','cancel:'+id)],[listButton()]]);
    }
  }
  // The mutation is durable before replying. Do not retrigger work if Telegram retries.
  await say(env,result);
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
    if(path==='/health'&&req.method==='GET')return json({service:'cloud-video-studio',configured:configured(env),bot_version:BOT_VERSION});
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
