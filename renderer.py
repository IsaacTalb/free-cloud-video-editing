"""Single-file Kaggle render worker. Job input is data, never executable code."""
import argparse, base64, json, math, re, shutil, subprocess, tempfile
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

PALETTES = {
    "stickman": ("#fdfcf9", "#24292e", "#d7a834"),
    "stickman-pop": ("#ffedf3", "#312745", "#eb556c"),
    "stickman-retro": ("#17252a", "#ebefdb", "#f0b961"),
    "blueprint": ("#101f43", "#eaf5ff", "#ffc246"),
    "map": ("#152f4f", "#eaf5ff", "#f8b84d"),
    "puzzle": ("#101f43", "#eaf5ff", "#ffc246"),
    "deadpan": ("#ecece4", "#2b3538", "#b59c55"),
    "hybrid": ("#183847", "#f4eee1", "#e7a15d"),
    "mechanical": ("#17242a", "#f5f7fa", "#3edec7"),
    "physics": ("#162d41", "#f3f7ee", "#8fd3bb"),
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

@lru_cache(maxsize=64)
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

# A deliberately small, original icon library. Recognition is conservative:
# unknown topics get an editorial text card, not unrelated stock imagery.
SUBJECTS = {
    "robot": r"robot|android|ai assistant",
    "hat": r"hat|cap|fedora",
    "money": r"money|raise|salary|pay|price|cash|coin|rich|cost",
    "phone": r"phone|smartphone|screen|mobile",
    "computer": r"computer|laptop|keyboard|software|internet",
    "planet": r"planet|earth|moon|orbit|gravity|space",
    "star": r"star|sun|light",
    "gear": r"gear|engine|machine|motor|mechanism|wheel",
    "magnet": r"magnet|magnetic|pole",
    "battery": r"battery|electric|charge|power",
    "water": r"water|ocean|sea|rain|wave|river|lake",
    "mountain": r"mountain|hill|volcano|land|island",
    "tree": r"tree|forest|wood|plant|garden",
    "house": r"house|home|building|room|office|bedroom",
    "door": r"door|knock|exit|entrance",
    "person": r"man|woman|boy|girl|mum|mom|father|mother|person|friend|worker",
    "chicken": r"chicken|bird|hen",
    "fish": r"fish|goldfish",
    "car": r"car|vehicle|truck|lamborghini|drive",
    "clock": r"clock|timer|watch",
    "book": r"book|paper|letter|document|contract|report|evidence",
    "box": r"box|package|delivery|parcel|gift",
    "food": r"food|burger|sandwich|meal|cake|pizza",
    "ball": r"ball|sphere",
    "top": r"spinning top|gyroscope",
}
VARIANT_NAMES = {
    "blueprint": "BLUEPRINT", "map":"MAP SCHEMATIC", "puzzle":"LOGIC LAB",
    "whiteboard":"INK NOTES", "cartoon":"PAINT COMEDY","deadpan":"CARTOON ESSAY",
    "hybrid":"CINEMATIC CUTOUT","mechanism":"MECHANICAL STUDY","mechanical":"MECHANICAL STUDY",
    "physics":"VISUAL PHYSICS","noir":"CASE STUDY","blocky":"BLOCKY STORY",
    "editorial":"EDITORIAL","parallax":"ILLUSTRATED STORY",
    "stickman":"STICKMAN LINE ART","stickman-pop":"STICKMAN COLOR POP","stickman-retro":"STICKMAN RETRO TV",
}

def subject_ids(beat):
    hits=[]
    for key,pattern in SUBJECTS.items():
        found=re.search(r"\b(?:"+pattern+r")(?:s|es)?\b",beat,re.I)
        if found:hits.append((found.start(),key))
    return [key for _,key in sorted(hits)][:3]

def beat_action(beat):
    for tag,pattern in (
        ("impact",r"\b(?:crash|fall|fell|hit|drop|smash|break|broke)"),
        ("motion",r"\b(?:run|ran|drive|fly|jump|move|spin|turn|roll|chase)"),
        ("reveal",r"\b(?:find|found|discover|open|reveal|show|pull|appear)"),
        ("question",r"\?|\b(?:why|how|what if|wonder|ask)"),
        ("exchange",r"\b(?:buy|bought|sell|sold|pay|give|gave|trade|receive)"),
    ):
        if re.search(pattern,beat,re.I): return tag
    return "hold"

def scene_subject(draw,key,cx,cy,s,ink,accent,paper,edge,kind,p):
    # Work in local unit coordinates; every icon is original vector geometry.
    bob=math.sin(p*math.tau)*s*.025
    def P(a,b):return (int(cx+a*s),int(cy+b*s+bob))
    def R(x,y,X,Y,fill,outline=ink,r=.09):
        draw.rounded_rectangle([P(x,y),P(X,Y)],radius=max(1,int(s*r)),fill=fill,outline=outline,width=max(1,int(s*.025)))
    def E(x,y,X,Y,fill,outline=ink):
        draw.ellipse([P(x,y),P(X,Y)],fill=fill,outline=outline,width=max(1,int(s*.025)))
    def L(points,fill=ink,width=.035):
        draw.line([P(*a) for a in points],fill=fill,width=max(1,int(s*width)),joint="curve")
    def G(points,fill,outline=ink):
        draw.polygon([P(*a) for a in points],fill=fill,outline=outline)
    if key in ("person","robot"):
        robot=key=="robot";square=kind=="blocky" or robot
        # Independent articulated limbs, foreground hands, and readable face.
        L([(-.17,.25),(-.24,.43),(-.29,.53)],ink,.075)
        L([(.17,.25),(.24,.43),(.29,.53)],ink,.075)
        L([(-.23,-.05),(-.39,.13),(-.49,.12+math.sin(p*math.pi)*.12)],ink,.08)
        L([(.23,-.05),(.39,.10),(.49,.06-math.sin(p*math.pi)*.14)],ink,.08)
        R(-.36,.49,-.15,.60,accent,r=.04);R(.15,.49,.36,.60,accent,r=.04)
        R(-.29,-.13,.29,.3,accent,r=.045 if square else .13)
        if robot:
            R(-.14,-.03,.14,.18,paper,r=.025);E(-.04,.01,.04,.09,edge)
            R(-.34,-.54,.34,-.11,paper,r=.05)
            L([(0,-.55),(0,-.67)],ink,.045);E(-.045,-.73,.045,-.64,accent)
            R(-.26,-.43,.26,-.24,edge,r=.035)
            for x in (-.14,.14):E(x-.04,-.38,x+.04,-.30,accent,accent)
        else:
            skin="#f3c6a0"
            if square:R(-.25,-.54,.25,-.12,skin,r=.04)
            else:E(-.27,-.55,.27,-.10,skin)
            G([(-.27,-.38),(-.26,-.56),(.17,-.60),(.27,-.46),(.17,-.42),(-.12,-.46)],ink)
            for x in (-.10,.10):E(x-.035,-.35,x+.035,-.28,ink,ink)
            L([(-.09,-.19),(.0,-.17-math.sin(p*math.pi)*.04),(.09,-.19)])
    elif key=="hat":
        E(-.65,.05,.65,.37,ink);R(-.37,-.46,.37,.23,accent,r=.12)
        R(-.37,.01,.37,.18,edge,r=.025);E(-.49,.14,.49,.28,accent)
        L([(-.28,-.34),(-.02,-.40),(.22,-.32)],paper,.02)
    elif key=="money":
        for i in range(3):
            offset=(i-1)*.11
            R(-.58+offset,-.28+offset,.43+offset,.25+offset,"#82c6a0",r=.045)
            R(-.49+offset,-.2+offset,.34+offset,.17+offset,"#d3eed4",r=.025)
        E(-.17,-.22,.18,.12,"#f0c84a");E(.14,.16,.49,.51,"#f0c84a")
        draw.text(P(0,-.05),"$",font=font(max(8,int(s*.23))),fill=ink,anchor="mm")
    elif key in ("phone","computer"):
        R(-.37,-.58,.37,.57,ink,r=.08);R(-.30,-.49,.30,.42,"#64b5dc",r=.03)
        G([(-.26,-.40),(.24,-.40),(-.05,.32),(-.26,.32)],"#9bdbec")
        E(-.055,.46,.055,.55,paper)
        if key=="computer":
            R(-.58,.38,.58,.56,accent,r=.04);L([(-.42,.46),(.42,.46)],ink,.018)
    elif key in ("planet","star","ball"):
        if key=="star":
            G([(math.cos(i*math.pi/5-math.pi/2)*(.54 if i%2==0 else .22),math.sin(i*math.pi/5-math.pi/2)*(.54 if i%2==0 else .22)) for i in range(10)],"#ffd36a")
        else:
            E(-.54,-.54,.54,.54,"#5b9acd" if key=="planet" else accent)
            if key=="planet":
                G([(-.38,-.22),(-.16,-.40),(.26,-.29),(.15,-.11),(.24,.05),(-.02,.28),(-.20,.12)],"#81b87e")
                G([(.28,.20),(.46,.13),(.35,.39),(.22,.27)],"#81b87e")
            E(-.33,-.40,-.08,-.15,"#d3ecf2",paper)
            if key=="planet":L([(-.65,.26),(-.82,.04),(-.61,-.13),(.62,-.20),(.82,-.04),(.64,.16)],accent,.045)
    elif key in ("gear","top"):
        if key=="gear":
            points=[]
            for i in range(48):
                a=i*math.tau/48+p*math.pi/2;r=.54 if i%4 in (0,1) else .43
                points.append((r*math.cos(a),r*math.sin(a)))
            G(points,accent);E(-.27,-.27,.27,.27,edge);E(-.13,-.13,.13,.13,paper)
            for i in range(4):
                a=i*math.pi/2+p*math.pi/2;x,y=.335*math.cos(a),.335*math.sin(a)
                E(x-.035,y-.035,x+.035,y+.035,paper)
        else:
            L([(0,-.57),(0,.65)],ink,.04);R(-.07,-.62,.07,-.29,accent)
            E(-.54,-.31,.54,.10,accent);G([(-.5,-.04),(.5,-.04),(0,.62)],edge)
            E(-.36,-.25,.36,-.03,paper)
            L([(-.68,.55),(.67,.55)],ink,.02)
    elif key=="magnet":
        L([(-.48,-.52),(-.48,.30),(-.25,.53),(.25,.53),(.48,.30),(.48,-.52)],ink,.22)
        L([(-.48,-.52),(-.48,.10)],"#db5754",.15);L([(.48,-.52),(.48,.10)],"#579bdc",.15)
        for k in range(3):L([(-.30,-.36-k*.13),(-.12,-.53-k*.13),(.12,-.53-k*.13),(.30,-.36-k*.13)],accent,.025)
    elif key=="battery":
        R(-.35,-.53,.35,.55,ink,r=.04);R(-.10,-.64,.10,-.53,ink,r=.025)
        R(-.26,-.38,.26,.44,"#7ebc92",r=.02)
        G([(-.07,-.29),(.17,-.29),(.02,-.02),(.19,-.02),(-.16,.38),(-.02,.08),(-.18,.08)],"#f4de7c")
    elif key=="water":
        G([(-.66,.18)]+[(i/15*1.32-.66,.02+math.sin(i*.7+p*math.tau)*.10) for i in range(16)]+[(.66,.50),(-.66,.50)],"#4696d0")
        for y in (.15,.35):L([(i/12*1.2-.6,y+.035*math.sin(i+p*math.tau)) for i in range(13)],"#a0d8ec",.03)
        G([(0,-.61),(-.20,-.26),(-.17,-.10),(0,-.03),(.17,-.10),(.20,-.26)],"#73c6e7")
    elif key=="mountain":
        G([(-.69,.43),(-.23,-.50),(.14,.43)],"#71897e");G([(-.10,.43),(.32,-.63),(.71,.43)],"#496f6c")
        G([(-.41,-.15),(-.23,-.50),(-.07,-.13),(-.22,-.23)],paper);G([(.13,-.28),(.32,-.63),(.47,-.22),(.29,-.31)],paper)
    elif key=="tree":
        R(-.095,-.02,.095,.60,"#8d644b",r=.02)
        for x,y in ((-.27,-.23),(.26,-.22),(0,-.40),(0,.03)):E(x-.28,y-.28,x+.28,y+.28,"#7da66d")
    elif key in ("house","door"):
        R(-.49,-.17,.49,.54,"#e6c4a2",r=.025)
        G([(-.6,-.17),(0,-.61),(.6,-.17)],accent)
        R(-.15,.06,.15,.54,edge,r=.01);E(.06,.28,.10,.32,accent)
        if key=="house":
            R(-.39,-.05,-.21,.18,"#7eb8d3",r=.01);R(.21,-.05,.39,.18,"#7eb8d3",r=.01)
        else:
            R(-.44,-.58,.44,.54,edge,r=.02);R(-.38,-.52,.38,.48,accent,r=.025)
            E(.24,.02,.30,.08,ink)
    elif key in ("chicken","fish"):
        if key=="chicken":
            E(-.45,-.16,.48,.41,"#f5e8c8");E(.04,-.48,.48,-.06,"#f5e8c8")
            E(.12,-.56,.25,-.40,"#e25748");G([(.46,-.31),(.65,-.22),(.46,-.13)],"#e6a64a")
            E(.30,-.32,.36,-.26,ink);E(-.27,-.02,.04,.27,"#ddb68a")
            for x in (-.2,.1):L([(x,.36),(x,.57),(x+.13,.57)],"#bd7d45",.04)
        else:
            G([(-.35,-.09),(-.65,-.39),(-.65,.39),(-.35,.09)],accent)
            E(-.48,-.34,.54,.34,"#efad62");G([(-.04,-.27),(.06,-.49),(.26,-.24)],accent)
            E(.21,-.16,.39,.02,paper);E(.29,-.10,.36,-.03,ink)
            L([(-.18,-.16),(-.11,0),(-.18,.16)],edge,.02)
    elif key=="car":
        R(-.66,-.1,.66,.30,accent,r=.13);G([(-.39,-.10),(-.21,-.40),(.25,-.40),(.49,-.10)],accent)
        G([(-.31,-.12),(-.17,-.33),(.03,-.33),(.03,-.12)],"#9ccee0");G([(.10,-.33),(.22,-.33),(.39,-.12),(.10,-.12)],"#9ccee0")
        for x in (-.43,.43):E(x-.16,.13,x+.16,.45,ink);E(x-.07,.22,x+.07,.36,paper)
    elif key=="clock":
        E(-.54,-.54,.54,.54,paper);E(-.46,-.46,.46,.46,edge)
        for i in range(12):
            a=i*math.tau/12;L([(.34*math.sin(a),-.34*math.cos(a)),(.41*math.sin(a),-.41*math.cos(a))],paper,.02)
        L([(0,0),(.19,-.15)],paper,.06);a=p*math.tau;L([(0,0),(.37*math.sin(a),-.37*math.cos(a))],accent,.035);E(-.04,-.04,.04,.04,accent)
    elif key=="book":
        G([(-.55,-.35),(0,-.45),(.55,-.35),(.55,.43),(0,.32),(-.55,.43)],accent)
        G([(-.48,-.27),(0,-.36),(0,.26),(-.48,.36)],paper);G([(0,-.36),(.48,-.27),(.48,.36),(0,.26)],"#eee4ce")
        for k in range(4):
            L([(-.40,-.14+k*.12),(-.09,-.19+k*.12)],edge,.02);L([(.09,-.19+k*.12),(.40,-.14+k*.12)],edge,.02)
    elif key=="box":
        G([(-.55,-.19),(0,-.48),(.55,-.19),(0,.11)],"#dbb17e")
        G([(-.55,-.19),(0,.11),(0,.58),(-.55,.29)],"#b9905f")
        G([(0,.11),(.55,-.19),(.55,.29),(0,.58)],"#f0c895")
        L([(-.25,-.34),(.27,-.06),(.27,.38)],paper,.065)
    elif key=="food":
        E(-.55,-.35,.55,.21,"#e7a24b");R(-.55,-.05,.55,.14,"#6b4b3b")
        G([(-.52,.00),(-.15,.15),(.28,.01),(.52,.14)],"#f1cb51")
        E(-.55,.14,.55,.45,"#e7a24b");L([(-.45,.16),(.45,.16)],"#83ab64",.05)
    else:
        R(-.46,-.35,.46,.37,paper);L([(-.29,-.1),(.29,-.1)],accent,.075)

def frame(beat,index,total,progress,w,h,variant):
    bg,fg,accent=PALETTES[variant]
    # Keep caption bandwidth independent of scene motion, within portrait safe zones.
    im=Image.new("RGB",(w,h),bg);d=ImageDraw.Draw(im)
    def px(x,y):return (int(x*w),int(y*h))
    def box(x,y,X,Y,fill,outline=None,r=.02):
        d.rounded_rectangle([px(x,y),px(X,Y)],radius=max(1,int(w*r)),fill=fill,outline=outline,width=max(1,int(w*.0035)))
    def line(points,color,size=.003):
        d.line([px(*point) for point in points],fill=color,width=max(1,int(w*size)),joint="curve")
    def ellipse(x,y,X,Y,fill,outline=None):
        d.ellipse([px(x,y),px(X,Y)],fill=fill,outline=outline,width=max(1,int(w*.003)))
    def text(x,y,content,sz,color=fg,anchor="lt"):
        d.text(px(x,y),content,font=font(max(8,int(w*sz))),fill=color,anchor=anchor)
    cinematic=variant in ("noir","hybrid","parallax","blocky")
    dark=variant in ("map","blueprint","puzzle","mechanism","mechanical","physics","noir","blocky","hybrid","parallax")
    paper="#f7f0de";ink="#273137";edge="#4b6672"
    p=max(0,min(1,progress));ease=p*p*(3-2*p)
    action=beat_action(beat);ids=subject_ids(beat)
    # Each style uses its own set architecture, not a palette-only switch.
    if variant in ("map","blueprint","puzzle"):
        for x in range(0,w,max(1,int(w*.067))):
            d.line((x,0,x,int(h*.67)),fill="#26385c",width=1)
        for y in range(0,int(h*.67),max(1,int(w*.067))):
            d.line((0,y,w,y),fill="#26385c",width=1)
        if variant=="map":
            # Abstract relief / cartographic schematic; never a real location map.
            for j in range(6):
                phase=ease*.025+j*.3
                pts=[(.5+(.40-j*.053)*math.cos(k*math.tau/40+phase)*(.92+.05*math.sin(k)),.35+(.24-j*.03)*math.sin(k*math.tau/40+phase)) for k in range(41)]
                line(pts,"#3c6288",.003)
            for k,(x,y) in enumerate(((.13,.25),(.80,.21),(.71,.58))):
                ellipse(x-.017,y-.010,x+.017,y+.010,accent)
            text(.07,.62,"SCHEMATIC • NOT A GEO MAP",.021,"#c4ddf4")
        else:
            box(.09,.20,.91,.59,"#172e50","#547495");line([(.50,.20),(.50,.59)],"#47668a")
            text(.13,.22,"A",.03,accent);text(.84,.22,"B",.03,accent)
    elif variant in ("mechanism","mechanical","physics"):
        for j in range(8):
            y=.64-j*.025
            line([(.06,y),(.94,y)],"#35515a",.002)
        d.polygon([px(.08,.52),px(.44,.39),px(.91,.49),px(.54,.65)],fill="#233f47",outline="#547882")
        box(.08,.19,.92,.59,None,"#4d7078")
        for i in range(6):
            x=.09+i*.16;line([(x,.18),(x,.20)],accent,.004)
        text(.10,.61,"SCHEMATIC ILLUSTRATION",.021,"#9cc5c8")
    elif variant=="whiteboard":
        for k in range(13):
            x=.09+(k%3)*.012;y=.16+k*.035
            line([(x,y),(.94,y)],"#e8e3d9",.002)
        line([(.07,.17),(.07,.64)],"#dd9d8d")
        box(.11,.19,.91,.61,"#fdfcf6","#dedbd1")
        for x,y in ((.14,.22),(.88,.22),(.14,.58),(.88,.58)):ellipse(x-.008,y-.004,x+.008,y+.004,"#b8b6aa")
    elif variant=="cartoon":
        box(.05,.17,.95,.64,"#fffaf1","#ddcbb5",r=.04)
        for j in range(7):
            line([(.06,.20+j*.057),(.07,.21+j*.057)],"#e2d6c7")
        line([(.09,.56),(.91,.56)],"#dfc7b2",.006)
        d.polygon([px(.07,.57),px(.93,.57),px(.88,.64),px(.12,.64)],fill="#f1deca")
    elif variant=="deadpan":
        box(.05,.17,.95,.64,"#d8d8d3","#9b9e9d",r=.008)
        box(.11,.21,.89,.46,"#f1f0e8","#777e80",r=.008)
        line([(.11,.46),(.89,.46)],"#373e41",.007)
        line([(.09,.58),(.91,.58)],"#7f8283",.004)
    elif variant=="editorial":
        for j in range(7):
            y=.21+j*.038
            box(.08,y,.30+(j%3)*.12,y+.009,"#cfc4ae",r=.004)
        box(.15,.20,.85,.58,"#f8f5ea","#b3a188",r=.005)
        box(.18,.22,.82,.25,accent,r=.001)
        for x in (.24,.47,.70):line([(x,.56),(x,.58)],"#cbbca1")
    else:
        colors={
            "noir":("#384752","#23313e","#101925"),
            "hybrid":("#3c7080","#2b475b","#152f40"),
            "blocky":("#7e969d","#4b667c","#273d53"),
            "parallax":("#a57d62","#78594c","#4d3c3a"),
        }.get(variant,("#455c67","#293e49","#1d2d33"))
        # 3 independent layers, moving at different speeds: 2D parallax.
        ellipse(.72,.16,.89,.255,"#e9ba6d")
        for j,color in enumerate(colors):
            phase=ease*(j+1)*.021
            pts=[px(-.10,.66)]
            for k in range(9):pts.append(px(k*.16-phase-.10,.27+j*.105+(.038 if k%3==1 else -.018)))
            pts.append(px(1.12,.66));d.polygon(pts,fill=color)
        for j in range(6):
            x=j*.20-ease*.03
            box(x,.48,x+.09,.62,colors[-1],r=.008)
            if variant=="noir":
                for y in (.50,.54,.58):box(x+.02,y,x+.04,y+.008,"#9f8052",r=.001)
        if variant=="blocky":
            for x in (.08,.27,.68,.86):box(x,.17,x+.06,.24,accent,r=.002)
        if variant=="parallax":
            for x in (-.02,.91):box(x,.29,x+.11,.65,"#49372e",r=.008)
    # Progressive entrance for the same deterministic symbols and a readable shot.
    if variant.startswith("stickman"):
        # Dependency-light legacy fixture only; live renders use the richer Canvas rig.
        dark=variant=="stickman-retro"
        ink=fg
        floor="#344b4c" if dark else "#f0e7dd" if variant=="stickman-pop" else "#eeece5"
        box(0,.15,1,.65,bg,r=.002)
        box(0,.61,1,.66,floor,r=.002)
        x=.32 if ids else .5
        swing=.04*math.sin(p*math.tau)
        if action=="motion":x+=.09*ease
        ellipse(x-.065,.275,x+.065,.349,paper if not dark else "#234448",fg)
        ellipse(x-.026,.298,x-.015,.309,fg)
        ellipse(x+.015,.298,x+.026,.309,fg)
        line([(x-.016,.328),(x+.016,.328)],fg,.006)
        line([(x,.35),(x,.46)],fg,.013)
        line([(x,.38),(x-.07,.42),(x-.10,.40+swing)],fg,.011)
        line([(x,.38),(x+.08,.40),(x+.13,.37-swing)],fg,.011)
        line([(x,.46),(x-.055,.53),(x-.075+swing,.61)],fg,.011)
        line([(x,.46),(x+.055,.53),(x+.075-swing,.61)],fg,.011)
        line([(x-.035,.359),(x+.035,.359)],accent,.015)
        item=next((k for k in ids if k!="person"),None)
        if item:
            scene_subject(d,item,w*.72,h*.43,w*.29,fg,accent,paper,edge,variant,p)
    elif not ids:
        # Unknown subject: honest typography card, no invented visual facts.
        box(.11,.26,.89,.56,paper,"#8b867a")
        words=beat.split()[:8]
        headline=" ".join(words)
        for size in (.06,.052,.045,.038):
            try:lines=wrap(d,headline,font(max(8,int(w*size))),w*.68)
            except RuntimeError:continue
            if len(lines)<=4:break
        else:lines=["SCRIPT BEAT"]
        for j,l in enumerate(lines[:4]):text(.50,.37-(len(lines)-1)*.019+j*.044,l,size,ink,"mm")
        box(.17,.51,.17+.66*ease,.525,accent,r=.004)
    else:
        n=min(2,len(ids));hero=n==1
        # Alternate close and wide framing, independent of narration timing.
        scale=(.42+.035*ease) if hero else (.30+.012*ease)
        if cinematic:scale*=1.10
        if variant in ("whiteboard","editorial","puzzle"):scale*=.9
        xs=[.5] if hero else [.29,.71]
        offsets=[0] if hero else [-1,1]
        for k,(x,side) in enumerate(zip(xs,offsets)):
            y=.405
            if action=="impact":y+=.018*math.sin(p*math.pi)*math.sin(p*math.pi*4)
            if action=="motion":x+=side*.035*math.sin(p*math.pi)
            if action=="reveal":scale_here=scale*(.85+.15*min(1,p*4))
            else:scale_here=scale
            key=ids[k]
            baseline=y+.58*scale_here*w/h
            if key not in ("planet","star","fish"):
                ellipse(x-.45*scale_here,baseline-.002,x+.45*scale_here,baseline+.018,"#b6a69a" if not dark else "#182f39")
            scene_subject(d,key,x*w,y*h,w*scale_here,ink,accent,paper,edge,variant,p)
            tag=key.upper()
            if variant not in ("cartoon","hybrid","blocky","parallax","noir"):
                box(x-.14,.577,x+.14,.605,accent if dark else "#efe0c7",r=.008)
                text(x,.591,tag,.024,ink,"mm")
        if n>1 and variant not in ("cartoon","blocky","parallax"):
            if action in ("exchange","motion","reveal"):
                x=.44+.10*ease;line([(x-.045,.42),(x+.045,.42)],accent,.009)
                d.polygon([px(x+.055,.42),px(x+.022,.408),px(x+.022,.432)],fill=accent)
            elif action=="question":text(.50,.41,"?",.10,accent,"mm")
        if len(ids)>2:
            # Small foreground cut-in for a third recognized object.
            scene_subject(d,ids[2],w*.82,h*.245,w*.11,ink,accent,paper,edge,variant,p)
    # Consistent editor marks, safe captions and current beat indicator.
    if not cinematic:
        text(.075,.085,VARIANT_NAMES.get(variant,"ILLUSTRATED PREVIEW"),.032,fg)
        text(.925,.085,f"{index+1:02d}/{total:02d}",.03,fg,"rt")
        line([(.075,.127),(.925,.127)],accent,.005)
    box(.065,.675,.935,.855,"#101820" if cinematic else ("#111d26" if dark else "#fffdf6"),None,r=.025)
    f=None;lines=None
    for fraction in (.055,.050,.045,.040,.035,.030):
        f=font(max(8,int(w*fraction)))
        try:candidate=wrap(d,beat,f,w*.79)
        except RuntimeError:continue
        span=len(candidate)*w*fraction*1.25
        if len(candidate)<=5 and span<=h*.151:lines=candidate;break
    if lines is None:raise RuntimeError("Caption cannot fit in safe zone")
    spacing=w*fraction*1.26
    cap_y=.765*h-(len(lines)*spacing)/2
    for i,l in enumerate(lines):
        d.text((w*.5,cap_y+i*spacing),l,font=f,fill="#fff6e4" if dark else ink,anchor="mt")
    if not cinematic:
        box(.075,.880,.925,.891,"#52626a" if dark else "#d7c9b5",r=.004)
        if index+ease>0:box(.075,.880,.075+.85*(index+ease)/total,.891,accent,r=.004)
    text(.075,.912,"ILLUSTRATED PREVIEW",.021,fg)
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
