"""Deterministic scene director: narration/scenes -> validated structured shot plan.

No LLM or untrusted code execution is required. The director maps story beats
into motivated camera shots, articulated character poses, facial expressions,
environments, props, transitions, and restrained purposeful SFX cues.
"""
from __future__ import annotations

import re
from typing import Any

from studio.schema import validate_plan
from studio.story_staging import separate_production_notes, scene_variant, stage_cues

# Consistent default character cast so characters look identical across shots
DEFAULT_CAST: dict[str, dict[str, Any]] = {
    "daniel": {
        "name": "Daniel",
        "role": "protagonist",
        "voice": "Charon",
        "build": "blocky",
        "outfit": "hoodie",
        "hair_style": "messy",
        "skin": "#f0c29e",
        "hair": "#2a201b",
        "shirt": "#3568b8",
        "pants": "#2b323f",
        "shoes": "#1b2028",
        "accent": "#ff9a48",
    },
    "roommate": {
        "name": "Leo",
        "role": "roommate",
        "voice": "Puck",
        "build": "blocky",
        "outfit": "pajamas",
        "hair_style": "short",
        "skin": "#eac09a",
        "hair": "#4a3222",
        "shirt": "#4f8f77",
        "pants": "#3c685a",
        "shoes": "#2c2e33",
        "accent": "#ffd479",
    },
    "clerk": {
        "name": "Broker",
        "role": "merchant",
        "voice": "Orus",
        "build": "blocky",
        "outfit": "suit",
        "hair_style": "side_part",
        "skin": "#d9a986",
        "hair": "#1f1d22",
        "shirt": "#6c3648",
        "pants": "#212026",
        "shoes": "#18171c",
        "accent": "#f4c84a",
    },
    "host": {
        "name": "Narrator",
        "role": "host",
        "voice": "Charon",
        "build": "blocky",
        "outfit": "jacket",
        "hair_style": "short",
        "skin": "#ecc09d",
        "hair": "#2c2420",
        "shirt": "#3f6a82",
        "pants": "#28303b",
        "shoes": "#1a1e24",
        "accent": "#ff9a48",
    },
}


def build_daniel_sleep_pc_plan(style: str = "blocky", fps: int = 30) -> dict[str, Any]:
    """Flagship 38-second blocky 3D storytime pilot for Daniel selling his sleep.

    Story arc:
    1. Hook (0–2.4s): Immediate visual intrigue in the town sleep-exchange plaza.
    2. Town rule: People can sell hours of sleep for instant cash.
    3. Deal: Daniel signs away every hour at the sleep exchange counter.
    4. Purchase: Daniel brings home & powers up his dream RGB gaming PC.
    5. Escalating exhaustion: Day 2 -> Day 5, dark eye bags, slumping at the glowing desk.
    6. Build-up: Daniel hears breathing behind the dorm door; camera follows him.
    7. Door click + Twist Reveal: His roommate is peacefully fast asleep.
    8. Deadpan Punchline + reaction hold with intentional silence.
    """
    characters = {
        "daniel": DEFAULT_CAST["daniel"],
        "clerk": DEFAULT_CAST["clerk"],
        "roommate": DEFAULT_CAST["roommate"],
    }
    shots = [
        {
            "id": "shot_01_hook",
            "beat": "hook",
            "location": "town_plaza",
            "lighting": "golden",
            "shot_type": "establishing",
            "camera_move": "dolly_in",
            "camera_pos": [1.35, 2.25, 8.2],
            "camera_end_pos": [0.75, 2.05, 6.4],
            "camera_target": [-0.05, 1.5, -1.2],
            "camera_end_target": [-0.1, 1.48, -0.8],
            "fov": 44,
            "transition": "cut",
            "duration": 3.4,
            "lead_pause": 0.08,
            "hold_tail": 0.2,
            "narration": "In Daniel's town, you can sell your sleep for cash.",
            "speaker": "narrator",
            "voice_direction": "Brisk, intrigued storytime hook, clean punch on 'sell your sleep'.",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "look_around",
                    "end_pose": "point",
                    "expression": "curious",
                    "end_expression": "excited",
                    "position": [-0.75, 0.0, 1.2],
                    "end_position": [-0.35, 0.0, 0.8],
                    "rotation_y": 0.35,
                    "end_rotation_y": 0.18,
                    "fatigue": 0.0,
                    "speaking": False,
                },
            ],
            "props": [
                {"id": "town_sign", "type": "sign_board", "position": [0.35, 0.0, -1.8], "label": "SLEEP EXCHANGE", "color": "#f4b942"},
                {"id": "lamp_l", "type": "streetlamp", "position": [-2.6, 0.0, -1.0]},
                {"id": "lamp_r", "type": "streetlamp", "position": [2.9, 0.0, -1.0]},
            ],
            "sfx": [
                {"category": "reveals", "asset": "ui_tick", "at": 0.15, "gain_db": -16, "reason": "Subtle opening cue on the exchange sign"},
            ],
            "visual_note": "Immediate compelling first 1-2s: warm golden town plaza, grounded streetlamps, Daniel walking toward SLEEP EXCHANGE sign.",
        },
        {
            "id": "shot_02_rule",
            "beat": "rule",
            "location": "shop",
            "lighting": "day",
            "shot_type": "two_shot",
            "camera_move": "pan_right",
            "camera_pos": [-0.45, 2.0, 6.2],
            "camera_end_pos": [-0.15, 1.92, 6.0],
            "camera_target": [-0.18, 1.32, -0.55],
            "camera_end_target": [-0.18, 1.32, -0.55],
            "fov": 48,
            "transition": "cut",
            "duration": 3.8,
            "lead_pause": 0.05,
            "hold_tail": 0.2,
            "narration": "Every hour of sleep could be sold for cash.",
            "speaker": "narrator",
            "voice_direction": "Matter-of-fact, brisk story setup.",
            "actors": [
                {
                    "id": "clerk",
                    "pose": "hold_prop",
                    "end_pose": "hand_over",
                    "expression": "smug",
                    "end_expression": "smug",
                    "position": [0.75, 0.0, -1.15],
                    "rotation_y": -0.35,
                    "fatigue": 0.0,
                    "holding": "sleep_vial",
                },
                {
                    "id": "daniel",
                    "pose": "think",
                    "end_pose": "look_around",
                    "expression": "curious",
                    "end_expression": "excited",
                    "position": [-0.82, 0.0, 0.35],
                    "rotation_y": 0.65,
                    "fatigue": 0.0,
                },
            ],
            "props": [
                {"id": "counter", "type": "shop_counter", "position": [0.0, 0.0, -0.4]},
                {"id": "cash", "type": "money_stack", "position": [-0.35, 1.0, -0.35]},
                {"id": "reg", "type": "cash_register", "position": [1.05, 1.0, -0.4]},
                {"id": "vial_counter", "type": "sleep_vial", "position": [0.22, 1.0, -0.35], "state": "glow"},
            ],
            "sfx": [
                {"category": "objects", "asset": "coin_exchange", "at": 1.45, "gain_db": -14, "reason": "Cash slides over the counter"},
            ],
        },
        {
            "id": "shot_03_deal",
            "beat": "deal",
            "location": "shop",
            "lighting": "day",
            "shot_type": "closeup",
            "camera_move": "hold",
            "camera_pos": [-1.25, 1.92, 2.75],
            "camera_end_pos": [-1.1, 1.9, 2.55],
            "camera_target": [-0.72, 1.42, -0.05],
            "camera_end_target": [-0.72, 1.42, -0.05],
            "fov": 38,
            "transition": "cut",
            "duration": 3.5,
            "lead_pause": 0.05,
            "hold_tail": 0.35,
            "narration": "So Daniel sold a whole month of nights. Right on the spot.",
            "speaker": "narrator",
            "voice_direction": "Amused disbelief, crisp pause before 'Right on the spot.'",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "hand_over",
                    "end_pose": "celebrate",
                    "expression": "determined",
                    "end_expression": "excited",
                    "position": [-0.82, 0.0, 0.3],
                    "rotation_y": 0.3,
                    "fatigue": 0.1,
                },
                {
                    "id": "clerk",
                    "pose": "point",
                    "end_pose": "idle",
                    "expression": "smug",
                    "end_expression": "happy",
                    "position": [0.9, 0.0, -1.2],
                    "rotation_y": -0.5,
                    "fatigue": 0.0,
                },
            ],
            "props": [
                {"id": "counter", "type": "shop_counter", "position": [0.0, 0.0, -0.4]},
                {"id": "contract_p", "type": "contract", "position": [-0.25, 1.01, -0.32]},
                {"id": "cash_big", "type": "money_stack", "position": [-0.72, 1.01, -0.18], "scale": 1.3},
            ],
            "sfx": [
                {"category": "objects", "asset": "paper_sign", "at": 0.9, "gain_db": -12, "reason": "Signing away a month of sleep"},
            ],
        },
        {
            "id": "shot_04_buy_pc",
            "beat": "buy_pc",
            "location": "bedroom",
            "lighting": "neon_pc",
            "shot_type": "medium",
            "camera_move": "follow",
            "camera_pos": [2.45, 2.15, 4.15],
            "camera_end_pos": [1.75, 1.88, 3.05],
            "camera_target": [0.05, 1.15, -1.25],
            "camera_end_target": [0.05, 1.15, -1.35],
            "fov": 43,
            "transition": "match_cut",
            "duration": 4.2,
            "lead_pause": 0.05,
            "hold_tail": 0.25,
            "narration": "He walked straight home, unboxed a monster gaming PC, and booted it up.",
            "speaker": "narrator",
            "voice_direction": "Upbeat momentum, satisfying lift on 'booted it up.'",
            "pc_power": True,
            "screen_mode": "game",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "sit_type",
                    "end_pose": "sit_type",
                    "expression": "excited",
                    "end_expression": "happy",
                    "position": [0.0, 0.0, -0.6],
                    "rotation_y": 3.14,
                    "fatigue": 0.15,
                },
            ],
            "props": [
                {"id": "desk", "type": "desk", "position": [0.0, 0.0, -1.55]},
                {"id": "chair", "type": "chair", "position": [0.0, 0.0, -0.6], "rotation_y": 3.14},
                {"id": "pc", "type": "gaming_pc", "position": [0.78, 0.82, -1.55], "state": "on"},
                {"id": "mon", "type": "monitor", "position": [-0.08, 0.82, -1.72], "state": "game"},
                {"id": "kb", "type": "keyboard", "position": [-0.08, 0.82, -1.28]},
                {"id": "mouse", "type": "mouse", "position": [0.36, 0.82, -1.28]},
                {"id": "box", "type": "pc_box", "position": [-1.35, 0.0, -0.95], "rotation_y": 0.45},
            ],
            "sfx": [
                {"category": "ui", "asset": "pc_power_on", "at": 0.85, "gain_db": -12, "reason": "Gaming PC powers on"},
                {"category": "objects", "asset": "keyboard_clicks", "at": 2.15, "gain_db": -13, "reason": "First crisp mechanical key clicks"},
            ],
        },
        {
            "id": "shot_05_day_three",
            "beat": "exhaustion_setup",
            "location": "bedroom",
            "lighting": "night",
            "shot_type": "medium",
            "camera_move": "push_slow",
            "camera_pos": [-2.35, 1.88, 2.75],
            "camera_end_pos": [-1.75, 1.72, 2.15],
            "camera_target": [0.0, 1.25, -1.25],
            "camera_end_target": [0.0, 1.25, -1.2],
            "fov": 41,
            "transition": "cut",
            "duration": 4.2,
            "lead_pause": 0.08,
            "hold_tail": 0.25,
            "narration": "By day three, the screen glowed brighter, and Daniel looked like a ghost.",
            "speaker": "narrator",
            "voice_direction": "Energy drops slightly, quieter dry tone on 'looked like a ghost.'",
            "pc_power": True,
            "screen_mode": "game",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "sit_type",
                    "end_pose": "slump",
                    "expression": "tired",
                    "end_expression": "exhausted",
                    "position": [0.0, 0.0, -0.6],
                    "rotation_y": 3.14,
                    "fatigue": 0.65,
                },
            ],
            "props": [
                {"id": "desk", "type": "desk", "position": [0.0, 0.0, -1.55]},
                {"id": "chair", "type": "chair", "position": [0.0, 0.0, -0.6], "rotation_y": 3.14},
                {"id": "pc", "type": "gaming_pc", "position": [0.78, 0.82, -1.55], "state": "on"},
                {"id": "mon", "type": "monitor", "position": [-0.08, 0.82, -1.72], "state": "game"},
                {"id": "kb", "type": "keyboard", "position": [-0.08, 0.82, -1.28]},
                {"id": "can1", "type": "energy_can", "position": [-0.62, 0.82, -1.35]},
                {"id": "can2", "type": "energy_can", "position": [-0.74, 0.82, -1.52]},
                {"id": "mug", "type": "mug", "position": [0.46, 0.82, -1.48]},
                {"id": "clock", "type": "alarm_clock", "position": [-0.68, 0.82, -1.78], "label": "04:17"},
            ],
            "sfx": [
                {"category": "ambience", "asset": "room_tone_quiet", "at": 0.0, "duration": 4.2, "loop": True, "gain_db": -22, "reason": "Quiet lonely night room tone during exhaustion"},
            ],
        },
        {
            "id": "shot_06_closeup_tired",
            "beat": "exhaustion_hold",
            "location": "bedroom",
            "lighting": "night",
            "shot_type": "closeup",
            "camera_move": "hold",
            "camera_pos": [-0.04, 1.34, -1.66],
            "camera_end_pos": [-0.02, 1.33, -1.58],
            "camera_target": [0.0, 1.30, -0.65],
            "camera_end_target": [0.0, 1.30, -0.65],
            "fov": 56,
            "transition": "cut",
            "duration": 4.0,
            "lead_pause": 0.1,
            "hold_tail": 0.65,
            "narration": "His eyes burned. His hands shook. His brain quietly forgot what a bed was.",
            "speaker": "narrator",
            "voice_direction": "Measured, weary cadence with real space between phrases.",
            "pc_power": True,
            "screen_mode": "game",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "slump",
                    "end_pose": "slump",
                    "expression": "exhausted",
                    "end_expression": "glazed",
                    "position": [0.0, 0.0, -0.6],
                    "rotation_y": 3.14,
                    "fatigue": 1.0,
                },
            ],
            "props": [
                {"id": "desk", "type": "desk", "position": [0.0, 0.0, -1.55]},
                {"id": "chair", "type": "chair", "position": [0.0, 0.0, -0.6], "rotation_y": 3.14},
                {"id": "pc", "type": "gaming_pc", "position": [0.78, 0.82, -1.55], "state": "on"},
                {"id": "mon", "type": "monitor", "position": [-0.08, 0.82, -1.72], "state": "game"},
                {"id": "kb", "type": "keyboard", "position": [-0.08, 0.82, -1.28]},
                {"id": "clock", "type": "alarm_clock", "position": [-0.68, 0.82, -1.78], "label": "04:17"},
            ],
            "sfx": [
                {"category": "ambience", "asset": "room_tone_quiet", "at": 0.0, "duration": 4.0, "loop": True, "gain_db": -20, "reason": "Sustained quiet room hum under tired close-up"},
                {"category": "impacts", "asset": "desk_thud", "at": 3.15, "gain_db": -16, "reason": "Soft slump onto desk edge"},
            ],
        },
        {
            "id": "shot_07_door_approach",
            "beat": "setup_twist",
            "location": "dorm",
            "lighting": "dusk",
            "shot_type": "follow",
            "camera_move": "follow",
            "camera_pos": [-1.75, 2.05, 3.6],
            "camera_end_pos": [-1.15, 1.92, 2.25],
            "camera_target": [0.0, 1.25, -1.6],
            "camera_end_target": [0.15, 1.25, -1.8],
            "fov": 44,
            "transition": "cut",
            "duration": 3.9,
            "lead_pause": 0.06,
            "hold_tail": 0.4,
            "door_open": 0.0,
            "door_end_open": 0.72,
            "narration": "Then Daniel dragged himself across the dorm and opened the door.",
            "speaker": "narrator",
            "voice_direction": "Hushed suspenseful build, slow down right before 'opened the door.'",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "stand_tired",
                    "end_pose": "open_door",
                    "expression": "exhausted",
                    "end_expression": "curious",
                    "position": [-0.95, 0.0, 1.2],
                    "end_position": [-0.15, 0.0, -0.75],
                    "rotation_y": 2.75,
                    "end_rotation_y": 2.95,
                    "fatigue": 0.95,
                },
            ],
            "props": [
                {"id": "door_p", "type": "door", "position": [0.0, 0.0, -2.15]},
            ],
            "sfx": [
                {"category": "footsteps", "asset": "footsteps_wood", "at": 0.35, "gain_db": -16, "reason": "Slow tired steps toward the door"},
                {"category": "doors", "asset": "door_click", "at": 2.65, "gain_db": -10, "reason": "Door click right before the roommate reveal"},
            ],
        },
        {
            "id": "shot_08_twist_reveal",
            "beat": "twist",
            "location": "dorm",
            "lighting": "dawn",
            "shot_type": "two_shot",
            "camera_move": "pan_right",
            "camera_pos": [-0.25, 2.38, 6.8],
            "camera_end_pos": [0.05, 2.22, 6.6],
            "camera_target": [0.10, 1.05, -0.85],
            "camera_end_target": [0.10, 1.02, -0.85],
            "fov": 52,
            "transition": "cut",
            "duration": 4.2,
            "lead_pause": 0.1,
            "hold_tail": 0.45,
            "door_open": 0.9,
            "door_end_open": 0.9,
            "narration": "His roommate was fast asleep. He had bought all of Daniel’s sleep.",
            "speaker": "narrator",
            "voice_direction": "Surprise realization turning puzzled and funny.",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "shock",
                    "end_pose": "point",
                    "expression": "shocked",
                    "end_expression": "horrified",
                    "position": [-1.15, 0.0, -0.15],
                    "rotation_y": 1.15,
                    "fatigue": 1.0,
                },
                {
                    "id": "roommate",
                    "pose": "sleep",
                    "end_pose": "sleep",
                    "expression": "asleep",
                    "end_expression": "snoring",
                    "position": [1.35, 0.0, -0.78],
                    "rotation_y": 0.0,
                    "fatigue": 0.0,
                },
            ],
            "props": [
                {"id": "rm_bed", "type": "bed", "position": [1.35, 0.0, -1.0]},
                {"id": "rm_lamp", "type": "lamp", "position": [2.25, 0.0, -1.6]},
                {"id": "door_open", "type": "door", "position": [-1.75, 0.0, -2.15]},
            ],
            "sfx": [
                {"category": "cloth", "asset": "cloth_rustle", "at": 0.8, "gain_db": -18, "reason": "Gentle blanket shift as roommate sleeps"},
            ],
        },
        {
            "id": "shot_09_punchline_hold",
            "beat": "punchline",
            "location": "dorm",
            "lighting": "dawn",
            "shot_type": "closeup",
            "camera_move": "hold",
            "camera_pos": [0.45, 1.72, 0.45],
            "camera_end_pos": [0.45, 1.72, 0.45],
            "camera_target": [-1.15, 1.54, -0.15],
            "camera_end_target": [-1.15, 1.54, -0.15],
            "fov": 42,
            "transition": "cut",
            "duration": 2.9,
            "lead_pause": 0.0,
            "hold_tail": 0.8,
            "is_silent_beat": True,
            "narration": "",
            "caption": "...",
            "speaker": "narrator",
            "voice_direction": "Silent reaction hold — let the joke land.",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "slump",
                    "end_pose": "facepalm",
                    "expression": "deadpan",
                    "end_expression": "exhausted",
                    "position": [-1.15, 0.0, -0.15],
                    "rotation_y": 1.15,
                    "fatigue": 1.0,
                },
                {
                    "id": "roommate",
                    "pose": "sleep",
                    "end_pose": "sleep",
                    "expression": "snoring",
                    "end_expression": "snoring",
                    "position": [1.35, 0.0, -0.78],
                    "rotation_y": 0.0,
                    "fatigue": 0.0,
                },
            ],
            "props": [
                {"id": "rm_bed", "type": "bed", "position": [1.35, 0.0, -1.0]},
            ],
            "sfx": [
                {"category": "silence", "asset": "silence", "at": 0.0, "duration": 2.9, "gain_db": -96, "reason": "Intentional silence hold for the punchline reaction"},
            ],
        },
        {
            "id": "shot_10_button",
            "beat": "button",
            "location": "dorm",
            "lighting": "dawn",
            "shot_type": "medium",
            "camera_move": "dolly_out",
            "camera_pos": [0.05, 2.15, 6.5],
            "camera_end_pos": [0.1, 2.35, 6.8],
            "camera_target": [0.05, 1.05, -0.85],
            "camera_end_target": [0.05, 1.08, -0.85],
            "fov": 46,
            "transition": "cut",
            "duration": 3.5,
            "lead_pause": 0.08,
            "hold_tail": 0.5,
            "narration": "And his roommate wouldn’t wake up to give it back.",
            "speaker": "narrator",
            "voice_direction": "Dry comedic closer, soft smile in the voice.",
            "actors": [
                {
                    "id": "daniel",
                    "pose": "facepalm",
                    "end_pose": "shrug",
                    "expression": "deadpan",
                    "end_expression": "exhausted",
                    "position": [-1.15, 0.0, -0.15],
                    "rotation_y": 1.15,
                    "fatigue": 1.0,
                },
                {
                    "id": "roommate",
                    "pose": "sleep",
                    "end_pose": "sleep",
                    "expression": "happy",
                    "end_expression": "asleep",
                    "position": [1.35, 0.0, -0.78],
                    "rotation_y": 0.0,
                    "fatigue": 0.0,
                },
            ],
            "props": [
                {"id": "rm_bed", "type": "bed", "position": [1.35, 0.0, -1.0]},

            ],
            "sfx": [
                {"category": "comedy", "asset": "deadpan_tap", "at": 2.9, "gain_db": -15, "reason": "Restrained dry closing beat"},
            ],
        },
    ]

    preferred = {"coin_exchange", "keyboard_clicks", "room_tone_quiet", "desk_thud", "door_click", "silence"}
    for i, shot in enumerate(shots):
        shot["sfx"] = [c for c in shot["sfx"] if c["asset"] in preferred and not (i == 5 and c["asset"] == "room_tone_quiet")]
    return validate_plan({
        "title": "Daniel Sold His Sleep for a Gaming PC",
        "style": style,
        "aspect": "9:16",
        "narrator_voice": "Charon",
        "target_fps": fps,
        "caption_style": "storytime",
        "characters": characters,
        "shots": shots,
    })


def _infer_location(text: str, style: str) -> str:
    # Signature stage styles always use their dedicated 3D set architecture
    if style == "map":
        return "map_table"
    if style in {"mechanical", "physics"}:
        return "studio"
    if style == "noir":
        return "noir_office"
    if style == "puzzle":
        return "blueprint_lab"
    if style == "deadpan":
        return "classroom"
    if style in {"whiteboard", "paint", "editorial"}:
        return "paper_stage"
    if style == "parallax":
        return "studio"
    low = text.lower()
    if re.search(r"\b(dorm|roommate|bunk)\b", low):
        return "dorm"
    if re.search(r"\b(bed|bedroom|sleep|wake|pillow|night)\b", low):
        return "bedroom"
    if re.search(r"\b(school|class|teacher|student|exam|desk|homework)\b", low):
        return "school"
    if re.search(r"\b(shop|store|buy|bought|sell|sold|counter|cash|pay|clerk|price)\b", low):
        return "shop"
    if re.search(r"\b(street|road|car|city|walk|outside|corner|alley|plaza|town)\b", low):
        return "street"
    return "room"


def _infer_props(text: str) -> list[dict[str, Any]]:
    low = text.lower()
    mapping = [
        (r"\b(gaming pc|computer|pc|laptop|monitor|keyboard)\b", "gaming_pc", [0.8, 0.82, -1.5], "on"),
        (r"\b(computer|pc|monitor|screen|keyboard)\b", "monitor", [-0.1, 0.82, -1.7], "game"),
        (r"\b(keyboard|type|typing)\b", "keyboard", [-0.1, 0.82, -1.25], "default"),
        (r"\b(desk|table)\b", "desk", [0.0, 0.0, -1.5], "default"),
        (r"\b(bed|sleep|asleep|nap)\b", "bed", [1.3, 0.0, -1.0], "default"),
        (r"\b(door|knock|enter)\b", "door", [0.0, 0.0, -2.15], "default"),
        (r"\b(money|cash|dollar|pay|price|raise|coin)\b", "money_stack", [-0.35, 1.0, -0.35], "default"),
        (r"\b(clock|hour|time|minute|night|morning)\b", "alarm_clock", [-0.7, 0.82, -1.6], "03:00"),
        (r"\b(gear|engine|machine|motor|wheel|mechanism)\b", "gear_assembly", [0.0, 1.2, -0.4], "spin"),
        (r"\b(top|gyro|spin|physics|orbit)\b", "spinning_top", [0.0, 0.85, -0.2], "spin"),
        (r"\b(magnet|pole|field)\b", "magnet", [0.0, 1.15, -0.2], "default"),
        (r"\b(planet|earth|moon|globe|map|world)\b", "globe", [0.0, 1.2, -0.3], "spin"),
        (r"\b(robot|android)\b", "robot", [0.35, 0.0, -0.2], "default"),
        (r"\b(hat|cap|fedora)\b", "hat", [-0.25, 1.2, 0.0], "default"),
        (r"\b(book|paper|letter|contract|evidence|report)\b", "contract", [0.0, 1.0, -0.3], "default"),
        (r"\b(car|drive|truck)\b", "car", [0.4, 0.0, -1.2], "default"),
        (r"\b(tree|forest|park)\b", "tree", [-1.9, 0.0, -1.5], "default"),
        (r"\b(phone|smartphone)\b", "phone", [0.25, 1.0, -0.2], "default"),
        (r"\b(box|package|parcel)\b", "pc_box", [-1.3, 0.0, -0.9], "default"),
        (r"\b(battery|power|charge|electric)\b", "battery", [0.0, 1.1, -0.3], "default"),
        (r"\b(chicken|bird|hen)\b", "chicken", [0.2, 0.0, -0.2], "default"),
        (r"\b(fish|goldfish)\b", "fish", [0.2, 1.1, -0.2], "default"),
    ]
    props = []
    seen = set()
    for pat, ptype, pos, state in mapping:
        if re.search(pat, low) and ptype not in seen:
            seen.add(ptype)
            props.append({"id": f"{ptype}_{len(props)}", "type": ptype, "position": pos, "state": state})
            if len(props) >= 6:
                break
    return props


def _infer_pose_expr(text: str, beat_idx: int, total: int) -> tuple[str, str, str]:
    low = text.lower()
    if re.search(r"\b(asleep|nap|napping|snore|snoring|fell asleep|went to sleep|sleeping)\b", low):
        return "sleep", "asleep", "Quiet peaceful beat"
    if re.search(r"\b(exhausted|tired|burn|drag|slump|ghost)\b", low):
        return "slump", "exhausted", "Weary exhausted delivery"
    if re.search(r"\b(shock|surprise|wait|discover|twist|secret|reveal|scream)\b", low):
        return "shock", "shocked", "Sharp surprised beat"
    if re.search(r"\b(type|typed|typing|keyboard|gaming|playing)\b", low):
        return "sit_type", "excited", "Energetic upbeat beat"
    if re.search(r"\b(walk|ran|run|chase|move|street|drag)\b", low):
        return "walk", "determined", "Active storytelling pace"
    if re.search(r"\b(ask|why|how|wonder|question)\b|\?", low):
        return "think", "curious", "Inquisitive pause at the end"
    if re.search(r"\b(sell|sold|pay|give|gave|trade|hand|deal)\b", low):
        return "hand_over", "determined", "Matter-of-fact story beat"
    if beat_idx == 0:
        return "point", "curious", "Compelling opening hook"
    if beat_idx == total - 1:
        return "shrug", "deadpan", "Dry closing payoff"
    return "talk", "neutral", "Natural conversational narration"


def _infer_sfx(text: str, shot_dur: float) -> list[dict[str, Any]]:
    low = text.lower()
    cues = []
    if re.search(r"\b(keyboard|type|typing|typed)\b", low):
        cues.append({"category": "objects", "asset": "keyboard_clicks", "at": 0.4, "gain_db": -14, "reason": "Action-matched typing clicks"})
    elif re.search(r"\b(door|knock|knocked)\b", low):
        cues.append({"category": "doors", "asset": "door_click", "at": max(0.2, shot_dur * 0.45), "gain_db": -12, "reason": "Door action cue"})
    elif re.search(r"\b(money|cash|buy|bought|sell|sold|pay|coin)\b", low):
        cues.append({"category": "objects", "asset": "coin_exchange", "at": 0.5, "gain_db": -15, "reason": "Transaction sound cue"})
    elif re.search(r"\b(exhausted|tired|night|ghost|burned)\b", low):
        cues.append({"category": "ambience", "asset": "room_tone_quiet", "at": 0.0, "duration": shot_dur, "loop": True, "gain_db": -22, "reason": "Subtle quiet room tone"})
    elif re.search(r"\b(walk|walks|walked|walking|step|steps|dragged|run|runs|ran)\b", low):
        cues.append({"category": "footsteps", "asset": "footsteps_wood", "at": 0.25, "gain_db": -16, "reason": "Footstep action cue"})
    return cues[:2]


def _split_script_beats(text: str, kind: str = "script") -> list[str]:
    if kind == "scenes":
        raw = [line.strip() for line in text.splitlines() if line.strip()]
    else:
        raw = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
    beats: list[str] = []
    for chunk in raw:
        words = chunk.split()
        if len(words) <= 18:
            beats.append(" ".join(words))
        else:
            for i in range(0, len(words), 14):
                beats.append(" ".join(words[i:i + 14]))
    if not beats:
        raise ValueError("An empty script cannot be rendered.")
    if len(beats) > 28:
        raise ValueError("Use at most 28 short narration beats; the script will not be truncated.")
    return beats


def _is_daniel_sleep_story(text: str) -> bool:
    low = text.lower()
    return "daniel" in low and "sleep" in low and ("computer" in low or "pc" in low or "gaming" in low)


def direct_job(job: dict[str, Any], target_fps: int = 30) -> dict[str, Any]:
    """Translate a job dictionary into a validated structured shot plan."""
    style = job.get("style", "blocky")
    prompt = str(job.get("prompt", "")).strip()
    kind = job.get("kind", "script")

    prompt, production_notes = separate_production_notes(prompt)
    beats = _split_script_beats(prompt, kind)
    if _is_daniel_sleep_story(prompt) and style == "blocky" and len(beats) >= 5:
        # Reuse the pilot's visual choreography, never its dialogue or ending.
        # Preserve every submitted word. Story-specific staging advances monotonically.
        from copy import deepcopy
        template = build_daniel_sleep_pc_plan(style=style, fps=target_fps)
        stages = template["shots"]
        directed = []
        stage = 0
        used = set()
        for i, beat in enumerate(beats):
            low = beat.lower()
            if re.search(r"roommate|wake up to give|wouldn.t wake", low):
                target = 7 if stage < 7 else 9
            elif re.search(r"buy.*sleep back|purchased all|already bought|door|desperat", low):
                target = 6
            elif re.search(r"exhaust|tired|days|eyes burned|hands shook", low):
                target = 4 if stage < 4 else 5
            elif re.search(r"bought.*computer|unbox|boot|expensive computer", low):
                target = 3
            elif re.search(r"sold.*(hours?|sleep|nights)|thirty days|month of", low):
                target = 2
            elif i == 0:
                target = 0
            elif re.search(r"poor|rich|hours?|wanted|student", low):
                target = 1 if stage <= 1 else stage
            else:
                target = stage
            stage = max(stage, target)
            shot = deepcopy(stages[stage])
            shot.update(id=f"shot_{i:02d}", narration=beat, caption=beat,
                        duration=round(max(1.5, min(9.0, len(beat.split()) / 2.6 + 0.45)), 3),
                        caption_chunks=[], is_silent_beat=False)
            if stage in used:
                shot["sfx"] = []
            used.add(stage)
            directed.append(shot)
        # A brief intentional reaction after the actual final line, only for the roommate reveal.
        if stage >= 7:
            hold = deepcopy(stages[8])
            hold.update(id="reaction_hold", duration=1.3, narration="", caption="", caption_chunks=[])
            hold["sfx"][0]["duration"] = 1.3
            directed.append(hold)
        template["shots"] = directed
        return validate_plan(template)

    characters = {
        "lead": {**DEFAULT_CAST["daniel"], "name": "Lead"},
        "roommate": {**DEFAULT_CAST["roommate"], "name": "Companion"},
        "clerk": DEFAULT_CAST["clerk"],
    }
    named = re.search(r"\b(?:named|called) ([A-Z][a-z]{1,25})\b", prompt)
    if named:
        characters["lead"]["name"] = named.group(1)
    if re.search(r"\b(robot|android)\b", prompt.lower()):
        characters["lead"].update(build="robot", skin="#aeb9c8", hair_style="bald", outfit="jacket")
    if style in {"deadpan", "whiteboard", "editorial", "puzzle", "map"}:
        characters["host"] = DEFAULT_CAST["host"]

    shot_cycle = [
        ("establishing", "dolly_in", [3.2, 2.9, 7.2], [1.6, 2.2, 5.2], 44),
        ("medium", "pan_right", [-1.8, 1.9, 4.4], [-0.4, 1.85, 4.1], 42),
        ("closeup", "hold", [0.4, 1.72, 2.25], [0.28, 1.7, 2.08], 35),
        ("two_shot", "push_slow", [-1.6, 1.95, 4.8], [-0.9, 1.9, 4.2], 42),
        ("follow", "follow", [2.4, 2.1, 4.2], [1.1, 1.85, 3.0], 42),
    ]

    shots = []
    # Enforce restraint on SFX: aim for a handful of purposeful cues across a 30-45s Short
    sfx_budget = max(2, min(6, len(beats) // 2 + 1))
    sfx_used = 0

    previous_variant = "auto"
    mental = bool(re.search(r"\b(brain|mind|brain cell)\b", prompt.lower()))
    for i, beat in enumerate(beats):
        variant = scene_variant(beat, previous_variant, mental=mental) if style.startswith("stickman") else "auto"
        previous_variant = variant
        location = _infer_location(beat, style)
        props = _infer_props(beat)
        pose, expr, vdir = _infer_pose_expr(beat, i, len(beats))
        if style.startswith("stickman"):
            low = beat.lower()
            # Native stickman gestures use explicit actions rather than default arm waving.
            if re.search(r"\b(runs?|ran|running|chases?|chased)\b", low):
                pose, expr, vdir = "run", "determined", "Active chase beat"
            elif re.search(r"\b(walks?|walked|walking|steps?)\b", low):
                pose, expr, vdir = "walk", "neutral", "Purposeful movement"
            elif re.search(r"\b(shocked|surprised|gasps?|screams?|screamed|panics?)\b", low):
                pose, expr, vdir = "shock", "shocked", "Surprised reaction"
            elif re.search(r"\b(smiles?|laughs?|laughed|celebrates?|cheers?)\b", low):
                pose, expr, vdir = "talk", "happy", "Bright reaction"
            elif re.search(r"\b(holds?|held|opens?|opened|carries|carried|reads?|read|shows?|showed)\b", low):
                pose, expr, vdir = "hold_prop", "curious", "Object-led beat"
            elif re.search(r"\b(types?|typed|typing|keyboard)\b", low):
                pose, expr, vdir = "sit_type", "excited", "Typing action"
            elif re.search(r"\b(sleeps|sleeping|asleep|snoring)\b", low):
                pose, expr, vdir = "sleep", "asleep", "Quiet beat"
            elif re.search(r"\b(buys?|bought|sells?|sold|pays?|paid|gives?|gave|trades?)\b", low):
                pose, expr, vdir = "hand_over", "determined", "Transaction beat"

        stype, cmove, cpos, cend, fov = shot_cycle[i % len(shot_cycle)]
        if style.startswith("stickman"):
            if variant == "bedtime":
                location, pose, expr, stype = "bedroom", "lie_awake", "tired", "medium"
            elif variant == "wake_reaction":
                location, pose, expr, stype = "bedroom", "wake_startle", "horrified", "closeup"
            elif variant in {"meeting","meeting_question"}:
                location, pose, expr, stype = "room", "sit", "curious", "wide"
            elif variant in {"memory","imagined_argument","wealth_fantasy"}:
                location, stype = "room", "cutaway"
            elif variant in {"exam_clock","assignment","object_insert"}:
                stype = "macro"
            elif variant == "desk_work":
                pose, expr = "sit_type", "determined"

        # Estimate speech-friendly natural duration (words / ~2.7 wps + hold)
        words = len(beat.split())
        est_dur = max(2.2, min(7.5, words / 2.6 + 0.85))
        if style == "noir":
            lighting = "noir"
        elif style in {"mechanical", "physics", "map"}:
            lighting = "studio"
        elif style == "parallax":
            lighting = "dusk"
        elif style == "hybrid":
            lighting = "golden"
        else:
            lighting = "night" if "night" in beat.lower() else ("neon_pc" if "gaming" in beat.lower() or "pc" in beat.lower() else ("golden" if i == 0 else "day"))

        if style in {"mechanical", "physics", "map"}:
            # The selected 3D style stages its own relevant demonstration geometry.
            props = []
        elif any(p["type"] in {"keyboard", "monitor", "gaming_pc"} for p in props) and not any(p["type"] == "desk" for p in props):
            props.insert(0, {"id":"support_desk", "type":"desk", "position":[0,0,-1.5]})
        actors = []
        primary_id = "host" if style in {"deadpan"} else "lead"
        if style not in {"mechanical", "physics", "map", "parallax"}:
            actors.append({
                "id": primary_id,
                "pose": pose,
                "end_pose": pose,
                "expression": expr,
                "end_expression": expr,
                "position": [-0.55 if "roommate" in beat.lower() else 0.0, 0.0, 0.2],
                "rotation_y": 0.25 if i % 2 == 0 else -0.2,
                "fatigue": 0.7 if expr in {"tired", "exhausted"} else 0.0,
                "speaking": style in {"deadpan", "hybrid"},
            })
        if re.search(r"\b(roommate|friend|brother|sister|leo)\b", beat.lower()):
            actors.append({
                "id": "roommate",
                "pose": "sleep" if "sleep" in beat.lower() else "idle",
                "expression": "asleep" if "sleep" in beat.lower() else "curious",
                "position": [1.25, 0.0, -0.8],
                "rotation_y": -1.2,
            })
        elif re.search(r"\b(clerk|broker|seller|merchant|boss|judge)\b", beat.lower()):
            actors.append({
                "id": "clerk",
                "pose": "hand_over",
                "expression": "smug",
                "position": [1.0, 0.0, -0.9],
                "rotation_y": -0.6,
            })

        if style.startswith("stickman") and len(actors) > 1:
            # Explicit companion reactions belong to the companion, not both performers.
            companion = r"(?:roommate|friend|brother|sister|leo|clerk|boss|judge)"
            if re.search(r"\b"+companion+r"\b.{0,20}\b(shocked|surprised|gasped|screamed)\b", beat.lower()):
                actors[1].update(pose="shock", end_pose="shock", expression="shocked", end_expression="shocked")
                actors[0].update(pose="idle", end_pose="idle", expression="curious", end_expression="curious")
            elif re.search(r"\b"+companion+r"\b.{0,20}\b(smiles?|laughed|laughs?)\b", beat.lower()):
                actors[1].update(pose="talk", end_pose="talk", expression="happy", end_expression="happy")

        sfx = []
        if sfx_used < sfx_budget:
            candidate_sfx = _infer_sfx(beat, est_dur)
            if candidate_sfx:
                sfx = candidate_sfx[:1]
                sfx_used += 1

        topic_tags = [p["type"] for p in props[:4]]
        shots.append({
            "id": f"shot_{i:02d}",
            "scene_variant": variant,
            "beat": "hook" if i == 0 else ("payoff" if i == len(beats) - 1 else "story"),
            "location": location,
            "lighting": lighting,
            "shot_type": stype,
            "camera_move": cmove,
            "camera_pos": cpos,
            "camera_end_pos": cend,
            "camera_target": [0.0, 1.25, -0.4],
            "camera_end_target": [0.0, 1.25, -0.4],
            "fov": fov,
            "transition": "cut",
            "duration": round(est_dur, 3),
            "lead_pause": 0.06,
            "hold_tail": 0.35 if i == len(beats) - 1 else 0.18,
            "narration": beat,
            "caption": beat,
            "speaker": "narrator",
            "voice_direction": vdir,
            "actors": actors,
            "props": props,
            "sfx": sfx,
            "topic_tags": topic_tags,
            "pc_power": bool(re.search(r"\b(pc|computer|gaming|screen|monitor)\b", beat.lower())),
        })

    if style.startswith("stickman") or production_notes:
        stage_cues(shots, production_notes)
        sfx_used = sum(bool(s["sfx"]) for s in shots)

    # A restrained room-tone bed is better than unrelated effects. For outdoor
    # or unsupported actions, keep intentional silence rather than invent foley.
    if sfx_used == 0:
        for shot in shots:
            if shot["location"] in {"bedroom", "dorm", "room", "shop", "school", "classroom", "noir_office"}:
                shot["sfx"] = [{"category":"ambience", "asset":"room_tone_quiet",
                                "at":0.0, "duration":shot["duration"], "loop":True,
                                "gain_db":-28, "reason":"Quiet interior room tone"}]
                break

    # Keep within 90s cap by compressing softly if needed
    total = sum(s["duration"] for s in shots)
    if total > 86.0:
        scale = 86.0 / total
        for s in shots:
            s["duration"] = round(max(1.2, s["duration"] * scale), 3)

    return validate_plan({
        "title": job.get("title") or (beats[0][:60] if beats else "Studio Short"),
        "style": style,
        "aspect": "9:16",
        "narrator_voice": "Charon",
        "target_fps": target_fps,
        "caption_style": "editorial" if style == "editorial" else "storytime",
        "characters": characters,
        "shots": shots,
    })
