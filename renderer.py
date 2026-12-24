"""Single-file Kaggle render worker. Job input is data, never executable code."""
import argparse, base64, json, math, re, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PALETTES = {
    "blueprint": ("#101f43", "#eaf5ff", "#ffc246"),
    "whiteboard": ("#f5f2e9", "#222934", "#255fe1"),
    "cartoon": ("#f5f3ef", "#20232d", "#e34d48"),
    "mechanism": ("#17242a", "#f5f7fa", "#3edec7"),
    "noir": ("#101a2b", "#f4e8d2", "#f4a74e"),
    "blocky": ("#18345c", "#fff7dc", "#ff9a48"),
    "editorial": ("#efe8d6", "#242424", "#e7c925"),
    "parallax": ("#564038", "#fff1d0", "#dfa16c"),
}

def invoke(args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=600)
    if result.returncode:
        raise RuntimeError("media tool failed")
    return result.stdout

def duration(path):
    return float(invoke(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)]))

def generate_idea(job, model_path):
    if not model_path or not Path(model_path).is_dir():
        raise RuntimeError("Idea mode requires an attached local language model")
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch
    tok = AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
    model = AutoModelForCausalLM.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()
    messages=[{"role":"system","content":"Write only a short spoken narration for an original storyboard preview. No code, links, headings or instructions. Make a strong hook, visual cause and effect, and payoff. Do not invent statistics or present fiction as fact. Target 65-120 words."},{"role":"user","content":job["profile"]["direction"]+"\nTopic: "+job["prompt"]}]
    prompt=tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs=tok(prompt,return_tensors="pt").to(device)
    with torch.no_grad():
        ids=model.generate(**inputs,max_new_tokens=220,do_sample=False)
    text=tok.decode(ids[0][inputs.input_ids.shape[-1]:],skip_special_tokens=True).strip()
    if not text or len(text)>2800: raise RuntimeError("Planner did not return usable text")
    return text

def split_beats(text,kind):
    # Retain the script verbatim apart from whitespace. Split long clauses for readable captions.
    chunks=re.split(r"(?<=[.!?])\s+|\n+",text.strip())
    result=[]
    for chunk in chunks:
        words=chunk.split()
        for i in range(0,len(words),12):
            result.append(" ".join(words[i:i+12]))
    if not result or len(result)>32: raise RuntimeError("Use 1–32 short beats")
    return result

def speech(text,path,network=False):
    if network:
        import asyncio, edge_tts
        # Explicitly enabled by operator; sends this narration to the TTS provider.
        mp3=path.with_suffix(".mp3")
        asyncio.run(edge_tts.Communicate(text,"en-US-GuyNeural").save(str(mp3)))
        invoke(["ffmpeg","-y","-i",str(mp3),"-ar","44100","-ac","1",str(path)])
    else:
        text=text.translate(str.maketrans({"’":"'","‘":"'","“":'"',"”":'"',"—":"-","–":"-","…":"..."}))
        if not text.isascii():
            raise RuntimeError("Offline English voice cannot narrate this text")
        # Arbitrary text is read from a file, not interpolated into a command.
        txt=path.with_suffix(".txt")
        txt.write_text(text,encoding="utf-8")
        try:
            invoke(["ffmpeg","-y","-f","lavfi","-i","flite=voice=slt:textfile="+str(txt),"-ar","44100","-ac","1",str(path)])
        except RuntimeError:
            executable=shutil.which("espeak-ng") or shutil.which("espeak")
            if not executable:raise RuntimeError("No offline speech engine available; enable optional network TTS")
            raw=path.with_suffix(".raw.wav")
            invoke([executable,"-v","en-us","-f",str(txt),"-w",str(raw)])
            invoke(["ffmpeg","-y","-i",str(raw),"-ar","44100","-ac","1",str(path)])

def font(size):
    for path in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/artifacts/inter/Inter-Bold.ttf"]:
        if Path(path).is_file():return ImageFont.truetype(path,size)
    return ImageFont.load_default(size=size)

def wrap(draw,text,f,maxwidth):
    lines=[]; line=""
    for word in text.split():
        if draw.textlength(word,font=f)>maxwidth:
            raise RuntimeError("Caption has an oversized word")
        candidate=(line+" "+word).strip()
        if line and draw.textlength(candidate,font=f)>maxwidth:
            lines.append(line);line=word
        else:line=candidate
    return lines+[line] if line else lines

def frame(beat,index,total,progress,w,h,variant):
    bg,fg,accent=PALETTES[variant]
    im=Image.new("RGB",(w,h),bg); d=ImageDraw.Draw(im)
    f=font(round(w*.046)); label=font(round(w*.030))
    def point(x,y):return (int(x*w),int(y*h))
    def line(points,color=fg,size=.008):
        d.line([point(*p) for p in points],fill=color,width=max(1,int(w*size)),joint="curve")
    def box(x,y,x2,y2,color,outline=None):
        d.rounded_rectangle([point(x,y),point(x2,y2)],radius=max(2,int(w*.018)),fill=color,outline=outline,width=max(1,int(w*.004)))
    def circle(x,y,r,color,outline=None):
        dx=r*w; a,b=point(x,y);d.ellipse((a-dx,b-dx,a+dx,b+dx),fill=color,outline=outline,width=max(1,int(w*.005)))
    p=min(1,progress*3);p=p*p*(3-2*p); sway=math.sin(progress*math.tau)*.025
    # These shapes are original symbolic storyboard motifs, not factual models.
    if variant=="blueprint":
        for x in range(0,w,int(w*.09)):d.line((x,0,x,h),fill="#26385c",width=1)
        for y in range(0,h,int(w*.09)):d.line((0,y,w,y),fill="#26385c",width=1)
        for i in range(3):
            x=.23+.27*i
            circle(x,.39+(.07 if i==1 else 0),.09,accent if i==index%3 else bg,fg)
            if i<2:line([(x+.09,.40),(x+.18*p,.43)],accent)
    elif variant=="mechanism":
        for j,cx in enumerate((.34,.66)):
            cy=.41+j*.08; r=.17 if j==0 else .11
            pts=[]
            for k in range(48):
                a=k*math.tau/48+progress*math.tau*(1 if j==0 else -1)
                q=r*(1 if k%4 in (0,1) else .83)
                pts.append(point(cx+math.cos(a)*q,cy+math.sin(a)*q*w/h))
            d.polygon(pts,fill=accent if j==0 else fg)
            circle(cx,cy,r*.44,bg)
            circle(cx,cy,r*.17,fg)
    elif variant in ("cartoon","blocky"):
        for x in (.27,.72):
            y=.37+sway*(1 if x<.5 else -1)
            if variant=="blocky":
                box(x-.1,y-.065,x+.1,y+.065,accent if x<.5 else fg)
                box(x-.12,y+.071,x+.12,y+.24,fg if x<.5 else accent)
            else:
                circle(x,y,.12,fg);circle(x,y,.105,bg)
                line([(x,y+.07),(x,y+.23)])
                line([(x-.13,y+.14),(x,y+.10),(x+.13,y+.12+sway)])
            for side in (-1,1):circle(x+side*.034,y-.017,.012,accent if variant=="cartoon" else bg)
            line([(x-.035,y+.035),(x+.035,y+.035+sway)],accent if variant=="cartoon" else bg,.01)
    elif variant in ("noir","parallax"):
        for j,col in enumerate(("#685047","#473c41","#263245") if variant=="parallax" else ("#243248","#192a40","#0d1320")):
            for i in range(4):
                x=(i*.31+j*.12+progress*.015*(j+1))%1
                box(x-.1,.27+j*.065,x+.16,.65-j*.03,col)
        circle(.5,.42+sway,.10,accent);box(.43,.48+sway,.57,.63+sway,fg)
    elif variant=="whiteboard":
        line([(.18,.56),(.18,.31),(.18+.64*p,.31)],fg)
        pts=[(.22+i*.053,.54-.15*math.sin(i*.27)) for i in range(max(2,int(11*p)))]
        line(pts,accent,.016);circle(pts[-1][0],pts[-1][1],.018,accent)
    else:
        box(.13,.28,.87,.57,fg)
        box(.18,.33,.78,.36,accent)
        for j in range(3):
            box(.18,.40+j*.045,.18+(.55-j*.12)*p,.418+j*.045,bg)
    d.text(point(.08,.10),"STORYBOARD  /  "+str(index+1).zfill(2),font=label,fill=fg)
    d.text(point(.08,.145),"PREVIEW",font=label,fill=accent if variant not in ("editorial",) else fg)
    lines=wrap(d,beat,f,w*.82)
    if len(lines)>5:raise RuntimeError("Caption too long")
    y=.70*h
    for text in lines:
        d.text((w*.5,y),text,font=f,fill=fg,anchor="mt")
        y+=w*.063
    box(.08,.89,.92,.901,fg);box(.08,.89,.08+.84*(index+progress)/total,.901,accent)
    return im

def render(job,out,model_path="",network=False,width=720,height=1280,fps=24,voice_bundle=None):
    if job["profile"]["preview"] not in PALETTES:raise ValueError("unsupported storyboard profile")
    text=generate_idea(job,model_path) if job["kind"]=="idea" else job["prompt"]
    beats=split_beats(text,job["kind"])
    if voice_bundle is not None:
        if network or job["kind"]=="idea" or [t["text"] for t in voice_bundle["tracks"]]!=beats:raise ValueError("Voice track does not match script")
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cv-",dir="/tmp") as temp:
        work=Path(temp); clips=[]; total=0
        for i,beat in enumerate(beats):
            wav=work/f"{i}.wav"
            if voice_bundle is not None:
                mp3=work/f"{i}.mp3";mp3.write_bytes(base64.b64decode(voice_bundle["tracks"][i]["mp3"],validate=True))
                invoke(["ffmpeg","-y","-i",str(mp3),"-ar","44100","-ac","1",str(wav)])
            else:speech(beat,wav,network)
            seconds=duration(wav)
            count=max(fps,math.ceil((seconds+.12)*fps));total+=count/fps
            if total>90:raise RuntimeError("Narration exceeds the 90-second preview cap")
            clip=work/f"{i}.mp4";clips.append(clip)
            args=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r",str(fps),"-i","-","-i",str(wav),"-af","apad","-t",f"{count/fps:.6f}","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p","-threads","2","-c:a","aac","-ar","44100","-b:a","128k",str(clip)]
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                for k in range(count):
                    proc.stdin.write(frame(beat,i,len(beats),k/count,width,height,job["profile"]["preview"]).tobytes())
                proc.stdin.close()
                if proc.wait(timeout=120):raise RuntimeError("Frame encoding failed")
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        listing=work/"concat.txt";listing.write_text("".join("file '"+str(p)+"'\n" for p in clips))
        output=out/"video.mp4"
        invoke(["ffmpeg","-y","-f","concat","-safe","0","-i",str(listing),"-c:v","copy","-af","loudnorm=I=-14:TP=-1.5:LRA=4","-ar","44100","-c:a","aac","-b:a","128k","-movflags","+faststart",str(output)])
        invoke(["ffmpeg","-v","error","-xerror","-i",str(output),"-f","null","-"])
        streams=json.loads(invoke(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(output)]))
        video=next(s for s in streams["streams"] if s["codec_type"]=="video")
        assert video["codec_name"]=="h264" and video["width"]==width and video["height"]==height
        assert any(s["codec_name"]=="aac" for s in streams["streams"])
        assert 0<output.stat().st_size<49_000_000
        report={"job_id":job["id"],"profile":job["style"],"tier":"2D storyboard preview","duration":duration(output),"width":width,"height":height,"fps":fps,"beats":len(beats),"bytes":output.stat().st_size,"verified_decode":True,"voice":("Gemini "+voice_bundle["voice"]) if voice_bundle is not None else ("edge-tts" if network else "offline English (Flite/eSpeak)"),"captions":"phrase-level"}
        (out/"qa.json").write_text(json.dumps(report,indent=2))
        return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("job",type=Path);p.add_argument("out",type=Path);p.add_argument("--small",action="store_true")
    a=p.parse_args();render(json.loads(a.job.read_text()),a.out,width=360 if a.small else 720,height=640 if a.small else 1280,fps=12 if a.small else 24)
