"""Validated structured shot schema for the 3D/2D studio renderer.

All fields coming from scripts, Telegram, or optional planners are treated as
untrusted data and strictly validated against allowlists and numeric bounds.
No executable code, URLs, or template strings are permitted.
"""
from __future__ import annotations

import math
import re

from studio.story_staging import SCENE_VARIANTS
from typing import Any

ALLOWED_STYLES = frozenset({
    "blocky", "mechanical", "physics", "noir", "hybrid", "map",
    "parallax", "whiteboard", "paint", "deadpan", "puzzle", "editorial",
    "stickman", "stickman-pop", "stickman-retro",
})

ALLOWED_LOCATIONS = frozenset({
    "bedroom", "dorm", "room", "street", "school", "shop",
    "town_plaza", "clinic", "studio", "blueprint_lab", "paper_stage",
    "classroom", "map_table", "noir_office",
})

ALLOWED_SHOT_TYPES = frozenset({
    "wide", "establishing", "medium", "two_shot", "over_shoulder",
    "closeup", "extreme_closeup", "macro", "low_angle", "high_angle",
    "follow", "pov", "cutaway", "overhead",
})

ALLOWED_CAMERA_MOVES = frozenset({
    "static", "hold", "dolly_in", "dolly_out", "pan_left", "pan_right",
    "tilt_up", "tilt_down", "track_left", "track_right", "follow",
    "orbit", "push_slow", "reveal_tilt", "handheld_subtle", "crane_down",
})

ALLOWED_TRANSITIONS = frozenset({
    "cut", "match_cut", "fade_in", "fade_out", "dip_black", "whip_pan", "dissolve",
})

ALLOWED_POSES = frozenset({
    "idle", "walk", "run", "sit", "sit_type", "sleep", "lie_awake",
    "stand_tired", "slump", "shock", "point", "wave", "hold_prop",
    "hand_over", "celebrate", "look_around", "knock", "open_door",
    "facepalm", "think", "shrug", "talk", "collapse_desk", "wake_startle",
})

ALLOWED_EXPRESSIONS = frozenset({
    "neutral", "happy", "excited", "smug", "determined", "curious",
    "skeptical", "tired", "exhausted", "glazed", "shocked", "horrified",
    "sad", "asleep", "snoring", "deadpan", "worried", "angry", "relieved",
})

ALLOWED_PROP_TYPES = frozenset({
    "gaming_pc", "monitor", "keyboard", "mouse", "desk", "chair",
    "bed", "bunk_bed", "door", "lamp", "alarm_clock", "sleep_vial",
    "contract", "money_stack", "coin", "cash_register", "shop_counter",
    "sign_board", "pc_box", "mug", "energy_can", "book", "phone",
    "backpack", "school_desk", "blackboard", "tree", "streetlamp",
    "car", "bench", "window", "poster", "gear_assembly", "piston",
    "spinning_top", "pendulum", "magnet", "planet", "globe", "hat",
    "robot", "chicken", "fish", "battery", "box", "food", "clock",
    "evidence_board", "magnifying_glass", "pillow", "blanket",
})

ALLOWED_SFX_CATEGORIES = frozenset({
    "footsteps", "doors", "objects", "cloth", "impacts",
    "ambience", "ui", "reveals", "comedy", "silence",
})

SAFE_ID_RE = re.compile(r"^[a-z0-9_]{1,40}$")
SAFE_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class SchemaError(ValueError):
    """Raised when a shot plan violates safety or structural bounds."""


def _clean_text(value: Any, max_len: int, field: str) -> str:
    if not isinstance(value, str):
        raise SchemaError(f"{field} must be a string")
    cleaned = CONTROL_CHARS_RE.sub("", value).strip()
    if len(cleaned) > max_len:
        raise SchemaError(f"{field} exceeds {max_len} chars")
    return cleaned


def _num(value: Any, lo: float, hi: float, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SchemaError(f"{field} must be a number")
    f = float(value)
    if not math.isfinite(f) or f < lo or f > hi:
        raise SchemaError(f"{field} must be between {lo} and {hi}")
    return f


def _vec3(value: Any, field: str, lo: float = -50.0, hi: float = 50.0) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise SchemaError(f"{field} must be a 3-element list")
    return [_num(v, lo, hi, f"{field}[{i}]") for i, v in enumerate(value)]


def _color(value: Any, field: str, default: str) -> str:
    if value is None:
        return default
    if not isinstance(value, str) or not SAFE_HEX_RE.fullmatch(value):
        raise SchemaError(f"{field} must be a #RRGGBB hex color")
    return value.lower()


def _safe_id(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SAFE_ID_RE.fullmatch(value):
        raise SchemaError(f"{field} must match {SAFE_ID_RE.pattern}")
    return value


def validate_character_def(char_id: str, data: dict[str, Any]) -> dict[str, Any]:
    _safe_id(char_id, "character.id")
    if not isinstance(data, dict):
        raise SchemaError(f"character {char_id} must be an object")
    role = _clean_text(data.get("role", "lead"), 40, f"character.{char_id}.role")
    voice = _clean_text(data.get("voice", "Charon"), 32, f"character.{char_id}.voice")
    name = _clean_text(data.get("name", char_id.title()), 40, f"character.{char_id}.name")
    hair_style = data.get("hair_style", "short")
    if hair_style not in {"short", "messy", "spiky", "bob", "cap", "beanie", "hood", "bald", "side_part"}:
        raise SchemaError(f"invalid hair_style for {char_id}")
    outfit = data.get("outfit", "hoodie")
    if outfit not in {"hoodie", "tee", "suit", "labcoat", "apron", "pajamas", "uniform", "jacket"}:
        raise SchemaError(f"invalid outfit for {char_id}")
    build = data.get("build", "blocky")
    if build not in {"blocky", "slim", "tall", "stocky", "robot", "cutout", "cartoon"}:
        raise SchemaError(f"invalid build for {char_id}")
    return {
        "id": char_id,
        "name": name,
        "role": role,
        "voice": voice,
        "build": build,
        "outfit": outfit,
        "hair_style": hair_style,
        "skin": _color(data.get("skin"), f"character.{char_id}.skin", "#f0c29e"),
        "hair": _color(data.get("hair"), f"character.{char_id}.hair", "#2b211a"),
        "shirt": _color(data.get("shirt"), f"character.{char_id}.shirt", "#3a78c9"),
        "pants": _color(data.get("pants"), f"character.{char_id}.pants", "#2c3442"),
        "shoes": _color(data.get("shoes"), f"character.{char_id}.shoes", "#1e2229"),
        "accent": _color(data.get("accent"), f"character.{char_id}.accent", "#ff9a48"),
    }


def validate_actor(actor: dict[str, Any], known_chars: set[str], idx: int) -> dict[str, Any]:
    if not isinstance(actor, dict):
        raise SchemaError(f"actor[{idx}] must be an object")
    cid = _safe_id(actor.get("id", ""), f"actor[{idx}].id")
    if cid not in known_chars:
        raise SchemaError(f"unknown character id '{cid}' in actor[{idx}]")
    pose = actor.get("pose", "idle")
    if pose not in ALLOWED_POSES:
        raise SchemaError(f"invalid pose '{pose}'")
    end_pose = actor.get("end_pose", pose)
    if end_pose not in ALLOWED_POSES:
        raise SchemaError(f"invalid end_pose '{end_pose}'")
    expression = actor.get("expression", "neutral")
    if expression not in ALLOWED_EXPRESSIONS:
        raise SchemaError(f"invalid expression '{expression}'")
    end_expression = actor.get("end_expression", expression)
    if end_expression not in ALLOWED_EXPRESSIONS:
        raise SchemaError(f"invalid end_expression '{end_expression}'")
    position = _vec3(actor.get("position", [0, 0, 0]), f"actor[{idx}].position")
    end_position = _vec3(actor.get("end_position", position), f"actor[{idx}].end_position")
    rotation_y = _num(actor.get("rotation_y", 0.0), -6.3, 6.3, f"actor[{idx}].rotation_y")
    end_rotation_y = _num(actor.get("end_rotation_y", rotation_y), -6.3, 6.3, f"actor[{idx}].end_rotation_y")
    fatigue = _num(actor.get("fatigue", 0.0), 0.0, 1.0, f"actor[{idx}].fatigue")
    held_prop = actor.get("holding")
    if held_prop is not None and held_prop not in ALLOWED_PROP_TYPES:
        raise SchemaError(f"invalid holding prop '{held_prop}'")
    speaking = bool(actor.get("speaking", False))
    look_at = actor.get("look_at")
    if look_at is not None:
        look_at = _vec3(look_at, f"actor[{idx}].look_at")
    return {
        "id": cid,
        "pose": pose,
        "end_pose": end_pose,
        "expression": expression,
        "end_expression": end_expression,
        "position": position,
        "end_position": end_position,
        "rotation_y": rotation_y,
        "end_rotation_y": end_rotation_y,
        "fatigue": fatigue,
        "holding": held_prop,
        "speaking": speaking,
        "look_at": look_at,
    }


def validate_prop(prop: dict[str, Any], idx: int) -> dict[str, Any]:
    if not isinstance(prop, dict):
        raise SchemaError(f"prop[{idx}] must be an object")
    ptype = prop.get("type", "")
    if ptype not in ALLOWED_PROP_TYPES:
        raise SchemaError(f"invalid prop type '{ptype}'")
    position = _vec3(prop.get("position", [0, 0, 0]), f"prop[{idx}].position")
    end_position = _vec3(prop.get("end_position", position), f"prop[{idx}].end_position")
    rotation_y = _num(prop.get("rotation_y", 0.0), -6.3, 6.3, f"prop[{idx}].rotation_y")
    scale = _num(prop.get("scale", 1.0), 0.1, 8.0, f"prop[{idx}].scale")
    state = _clean_text(prop.get("state", "default"), 32, f"prop[{idx}].state")
    label = _clean_text(prop.get("label", ""), 48, f"prop[{idx}].label")
    color = _color(prop.get("color"), f"prop[{idx}].color", "#8a99ad")
    return {
        "id": _safe_id(prop.get("id", f"{ptype}_{idx}"), f"prop[{idx}].id"),
        "type": ptype,
        "position": position,
        "end_position": end_position,
        "rotation_y": rotation_y,
        "scale": scale,
        "state": state,
        "label": label,
        "color": color,
    }


def validate_sfx_cue(cue: dict[str, Any], idx: int) -> dict[str, Any]:
    if not isinstance(cue, dict):
        raise SchemaError(f"sfx[{idx}] must be an object")
    cat = cue.get("category", "")
    if cat not in ALLOWED_SFX_CATEGORIES:
        raise SchemaError(f"invalid sfx category '{cat}'")
    asset = _safe_id(cue.get("asset", ""), f"sfx[{idx}].asset")
    at = _num(cue.get("at", 0.0), 0.0, 90.0, f"sfx[{idx}].at")
    gain_db = _num(cue.get("gain_db", -12.0), -96.0, 0.0, f"sfx[{idx}].gain_db")
    dur = _num(cue.get("duration", 0.0), 0.0, 90.0, f"sfx[{idx}].duration")
    reason = _clean_text(cue.get("reason", ""), 120, f"sfx[{idx}].reason")
    return {
        "category": cat,
        "asset": asset,
        "at": round(at, 3),
        "gain_db": round(gain_db, 2),
        "duration": round(dur, 3),
        "loop": bool(cue.get("loop", False)),
        "duck_under_speech": bool(cue.get("duck_under_speech", True)),
        "reason": reason,
    }


def validate_shot(shot: dict[str, Any], known_chars: set[str], idx: int) -> dict[str, Any]:
    if not isinstance(shot, dict):
        raise SchemaError(f"shot[{idx}] must be an object")
    location = shot.get("location", "room")
    if location not in ALLOWED_LOCATIONS:
        raise SchemaError(f"invalid location '{location}'")
    shot_type = shot.get("shot_type", "medium")
    if shot_type not in ALLOWED_SHOT_TYPES:
        raise SchemaError(f"invalid shot_type '{shot_type}'")
    cam_move = shot.get("camera_move", "hold")
    if cam_move not in ALLOWED_CAMERA_MOVES:
        raise SchemaError(f"invalid camera_move '{cam_move}'")
    transition = shot.get("transition", "cut")
    if transition not in ALLOWED_TRANSITIONS:
        raise SchemaError(f"invalid transition '{transition}'")
    lighting = shot.get("lighting", "day")
    if lighting not in {"day", "golden", "dusk", "night", "neon_pc", "clinic", "noir", "studio", "dawn"}:
        raise SchemaError(f"invalid lighting '{lighting}'")

    scene_variant = shot.get("scene_variant", "auto")
    if scene_variant not in SCENE_VARIANTS:
        raise SchemaError("unsupported scene variant")
    duration_s = _num(shot.get("duration", 3.0), 0.4, 25.0, f"shot[{idx}].duration")
    cam_pos = _vec3(shot.get("camera_pos", [0.0, 2.2, 5.5]), f"shot[{idx}].camera_pos")
    cam_target = _vec3(shot.get("camera_target", [0.0, 1.3, 0.0]), f"shot[{idx}].camera_target")
    cam_end_pos = _vec3(shot.get("camera_end_pos", cam_pos), f"shot[{idx}].camera_end_pos")
    cam_end_target = _vec3(shot.get("camera_end_target", cam_target), f"shot[{idx}].camera_end_target")
    fov = _num(shot.get("fov", 42.0), 18.0, 75.0, f"shot[{idx}].fov")
    hold_tail = _num(shot.get("hold_tail", 0.0), 0.0, 4.0, f"shot[{idx}].hold_tail")
    lead_pause = _num(shot.get("lead_pause", 0.0), 0.0, 3.0, f"shot[{idx}].lead_pause")

    narration = _clean_text(shot.get("narration", ""), 600, f"shot[{idx}].narration")
    caption = _clean_text(shot.get("caption", narration), 320, f"shot[{idx}].caption")
    voice_direction = _clean_text(shot.get("voice_direction", ""), 200, f"shot[{idx}].voice_direction")
    speaker = shot.get("speaker", "narrator")
    if speaker != "narrator" and speaker not in known_chars:
        raise SchemaError(f"unknown speaker '{speaker}' in shot[{idx}]")
    beat_label = _clean_text(shot.get("beat", "story"), 40, f"shot[{idx}].beat")

    actors_raw = shot.get("actors", [])
    if not isinstance(actors_raw, list) or len(actors_raw) > 8:
        raise SchemaError(f"shot[{idx}].actors must be a list of <= 8 actors")
    actors = [validate_actor(a, known_chars, i) for i, a in enumerate(actors_raw)]

    props_raw = shot.get("props", [])
    if not isinstance(props_raw, list) or len(props_raw) > 24:
        raise SchemaError(f"shot[{idx}].props must be a list of <= 24 props")
    props = [validate_prop(p, i) for i, p in enumerate(props_raw)]

    sfx_raw = shot.get("sfx", [])
    if not isinstance(sfx_raw, list) or len(sfx_raw) > 8:
        raise SchemaError(f"shot[{idx}].sfx must be a list of <= 8 cues")
    sfx = [validate_sfx_cue(s, i) for i, s in enumerate(sfx_raw)]

    captions_raw = shot.get("caption_chunks", [])
    caption_chunks = []
    if isinstance(captions_raw, list):
        for c in captions_raw[:24]:
            if isinstance(c, dict):
                caption_chunks.append({
                    "text": _clean_text(c.get("text", ""), 80, "caption_chunk.text"),
                    "start": round(_num(c.get("start", 0.0), 0.0, 90.0, "caption_chunk.start"), 3),
                    "end": round(_num(c.get("end", duration_s), 0.0, 90.0, "caption_chunk.end"), 3),
                })

    return {
        "index": idx,
        "scene_variant": scene_variant,
        "id": _safe_id(shot.get("id", f"shot_{idx:02d}"), f"shot[{idx}].id"),
        "beat": beat_label,
        "location": location,
        "lighting": lighting,
        "shot_type": shot_type,
        "camera_move": cam_move,
        "camera_pos": cam_pos,
        "camera_end_pos": cam_end_pos,
        "camera_target": cam_target,
        "camera_end_target": cam_end_target,
        "fov": fov,
        "transition": transition,
        "duration": round(duration_s, 3),
        "lead_pause": round(lead_pause, 3),
        "hold_tail": round(hold_tail, 3),
        "narration": narration,
        "caption": caption,
        "caption_chunks": caption_chunks,
        "speaker": speaker,
        "voice_direction": voice_direction,
        "is_silent_beat": bool(shot.get("is_silent_beat", False)),
        "actors": actors,
        "props": props,
        "sfx": sfx,
        "topic_tags": [
            _safe_id(t, "topic_tag")
            for t in shot.get("topic_tags", [])[:8]
            if isinstance(t, str) and SAFE_ID_RE.fullmatch(t)
        ],
        "door_open": _num(shot.get("door_open", 0.0), 0.0, 1.0, f"shot[{idx}].door_open"),
        "door_end_open": _num(shot.get("door_end_open", shot.get("door_open", 0.0)), 0.0, 1.0, f"shot[{idx}].door_end_open"),
        "pc_power": bool(shot.get("pc_power", False)),
        "screen_mode": _clean_text(shot.get("screen_mode", "game"), 24, f"shot[{idx}].screen_mode"),
        "visual_note": _clean_text(shot.get("visual_note", ""), 160, f"shot[{idx}].visual_note"),
    }


def validate_plan(plan: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(plan, dict):
        raise SchemaError("shot plan must be an object")
    style = plan.get("style", "blocky")
    if style not in ALLOWED_STYLES:
        raise SchemaError(f"unsupported style '{style}'")
    title = _clean_text(plan.get("title", "Untitled Short"), 100, "plan.title")
    chars_raw = plan.get("characters", {})
    if not isinstance(chars_raw, dict) or len(chars_raw) > 12:
        raise SchemaError("plan.characters must be an object with <= 12 characters")
    characters = {cid: validate_character_def(cid, cdata) for cid, cdata in chars_raw.items()}
    known = set(characters.keys())
    shots_raw = plan.get("shots", [])
    if not isinstance(shots_raw, list) or not (1 <= len(shots_raw) <= 36):
        raise SchemaError("plan.shots must contain 1 to 36 shots")
    shots = [validate_shot(s, known, i) for i, s in enumerate(shots_raw)]

    if len({s["id"] for s in shots}) != len(shots):
        raise SchemaError("Shot IDs must be unique")
    total_duration = round(sum(s["duration"] for s in shots), 3)
    if total_duration > 90.0:
        raise SchemaError(f"total duration {total_duration}s exceeds 90s cap")

    aspect = plan.get("aspect", "9:16")
    if aspect != "9:16":
        raise SchemaError("only 9:16 vertical aspect ratio is supported")

    return {
        "schema_version": 2,
        "title": title,
        "style": style,
        "aspect": aspect,
        "narrator_voice": _clean_text(plan.get("narrator_voice", "Charon"), 32, "plan.narrator_voice"),
        "target_fps": int(_num(plan.get("target_fps", 30), 12, 60, "plan.target_fps")),
        "caption_style": _clean_text(plan.get("caption_style", "storytime"), 24, "plan.caption_style"),
        "characters": characters,
        "shots": shots,
        "total_duration": total_duration,
    }
