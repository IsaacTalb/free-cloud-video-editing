"""Bounded offline story staging and production-note parsing.

Narration stays separate from sound directions. The scene vocabulary is
reusable across scripts, not text-specific executable instructions.
"""
import re

SCENE_VARIANTS = frozenset({
    "auto", "bedtime", "exam_clock", "meeting", "memory", "imagined_argument",
    "wealth_fantasy", "meeting_question", "assignment", "wake_reaction",
    "desk_work", "object_insert", "argument", "reaction",
})

# Recognize production notes only on dedicated, unquoted lines. A sentence
# containing "SFX:" or quoted dialogue remains spoken.
SFX_NOTE = re.compile(r'^\s*(?:[-*]\s+)?(?:\[\s*)?(?:sfx|sound effects?|sound cues?)\s*:\s*(.*?)\s*\]?\s*$', re.I)

def separate_production_notes(prompt):
    narration, notes = [], []
    for line in prompt.splitlines():
        match = SFX_NOTE.match(line)
        if match:
            notes.extend(x.strip() for x in re.split(r'[,;]', match.group(1)) if x.strip())
        else:
            narration.append(line)
    return "\n".join(narration).strip(), notes

def scene_variant(beat, previous="auto", *, mental=False):
    t=beat.lower()
    if re.search(r'\b(sat up|bolted upright|sprang up|jumped out of bed|woke with a start)\b',t):
        return "wake_reaction"
    if re.search(r'\b(assignment|homework|deadline|overdue|due yesterday|submit(?:ted)?)\b',t):
        return "assignment"
    if re.search(r'\b(rais(?:ed|es) (?:its|his|her|a|their) hand|brain cell)\b',t):
        return "meeting_question"
    if re.search(r'\b(bitcoin|crypto(?:currency)?|invest(?:ed|ment)?|millionaire|lottery|rich)\b',t) and re.search(r'\b(imagin\w*|if|would|fantas\w*|calculat\w*|dream\w*)\b',t):
        return "wealth_fantasy"
    if re.search(r'\b(imagin\w*|rehears\w*|hypothetical)\b',t) and re.search(r'\b(argument|fight|debate|conversation)\b',t):
        return "imagined_argument"
    if re.search(r'\b(embarrass\w*|flashback|memor(?:y|ies)|remember\w*|years ago|regret\w*)\b',t):
        return "memory"
    if re.search(r'\b(meeting|committee|boardroom|conference|everyone agreed)\b',t):
        return "meeting"
    if re.search(r'\b(exam|test|quiz)\b',t) and re.search(r'\b(hour\w*|minute\w*|tomorrow|morning|important|soon|time)\b',t):
        return "exam_clock"
    if re.search(r'\b(sleep|sleeping|bedtime|closed (?:his|her|their) eyes|asleep|pillow|bed)\b',t):
        return "bedtime"
    if re.search(r'\b(argument|argued|arguing|debate|shouted at|yelled at)\b',t):
        return "argument"
    if re.search(r'\b(typ(?:e|ed|ing)|keyboard|laptop|computer|desk|stud(?:y|ied|ying))\b',t):
        return "desk_work"
    if re.search(r'\b(shock\w*|gasp\w*|panic\w*|surpris\w*|realiz\w*|scream\w*)\b',t):
        return "reaction"
    if re.search(r'\b(clock|alarm|phone|screen|receipt|letter|note|message)\b',t) and re.search(r'\b(check\w*|look\w*|read\w*|rang|ring\w*|show\w*)\b',t):
        return "object_insert"
    if mental and previous in {"meeting","meeting_question"} and re.search(r'\b(they|everyone|discuss\w*|agreed|decided)\b',t):
        return "meeting"
    return "auto"

# Existing and original non-musical effects. Notes can suggest a cue but
# only a compatible visible story action should trigger one.
CUE_SPECS = {
    "meeting_bell": ("ui", r"\b(bell|gavel|meeting|chime)\b", {"meeting","meeting_question"}),
    "keyboard_clicks": ("objects", r"\b(typ\w*|keyboard|click\w*|calculat\w*)\b", {"desk_work","wealth_fantasy","assignment"}),
    "flashback_whoosh": ("reveals", r"\b(whoosh|flashback|transition|swish)\b", {"memory","imagined_argument","wealth_fantasy"}),
    "alarm_clock": ("ui", r"\b(alarm|clock|timer)\b", {"exam_clock","wake_reaction"}),
    "dramatic_impact": ("impacts", r"\b(impact|dramatic|boom|thud)\b", {"wake_reaction","reaction","assignment"}),
}
def requested_cues(notes):
    text=" ".join(notes).lower()
    return {asset for asset,(_,pattern,_) in CUE_SPECS.items() if re.search(pattern,text)}

def stage_cues(shots, notes):
    requested = requested_cues(notes)
    used=set()
    late_reveal = any(s.get("scene_variant")=="assignment" and re.search(r"\b(overdue|due yesterday|already due|missed the deadline)\b", s["narration"].lower()) for s in shots[-3:])
    budget=6
    for i,shot in enumerate(shots):
        variant=shot.get("scene_variant","auto")
        # Prefer the requested matching cue; otherwise use context-aware accents
        # for clear scene changes. Save dramatic impact for an actual reveal.
        candidates=[]
        for asset,(category,_,variants) in CUE_SPECS.items():
            if asset in used or variant not in variants:
                continue
            if asset=="dramatic_impact" and late_reveal and i<len(shots)-1:
                continue
            if asset=="dramatic_impact" and variant=="assignment" and i<len(shots)-2:
                continue
            if asset=="keyboard_clicks" and variant in {"wealth_fantasy","assignment"} and not re.search(r"\b(typ\w*|keyboard|calculat\w*)\b", shot["narration"].lower()):
                continue
            if asset=="alarm_clock" and variant=="exam_clock" and "alarm_clock" not in requested:
                continue
            candidates.append((asset not in requested,asset,category))
        if candidates and budget and (not shot.get("sfx") or any(c.get("category")=="ambience" for c in shot["sfx"]) or requested):
            _,asset,category=sorted(candidates)[0]
            # One accent per beat; avoid another effect over the same action.
            shot["sfx"]=[{"asset":asset,"category":category,"at":round(shot["duration"]*(.20 if asset!="dramatic_impact" else .62),3),"gain_db":-16 if asset!="dramatic_impact" else -13,"reason":"Story-matched production cue","duck_under_speech":True}]
            used.add(asset); budget-=1
        elif shot.get("sfx"):
            if budget:
                shot["sfx"]=shot["sfx"][:1]; budget-=1
            else: shot["sfx"]=[]
