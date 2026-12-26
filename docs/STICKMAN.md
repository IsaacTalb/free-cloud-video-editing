# Stickman director (offline code engine adaptation)

Design reference: [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director), MIT, pinned reference revision
`d21e968649924e6631d2f95ab5f92dfdd8018716`. See
[upstream license](attribution/stickman-video-director-LICENSE.txt). Its
Code Engine B1 minimal line art, B2 colorful hand-drawn, and B3 retro television
direction informed these original procedural scenes. The complete upstream
agent runtime, paid model pathways, example films, soundtrack assets and its
other style presets are not installed or copied. This implementation does not
claim to reproduce the upstream approved samples.

## Telegram
- `/new stickman [voice:male] Your narration` — warm white minimal line art.
- `/new stickman-pop [voice:female] Your narration` — color-pop story/comedy.
- `/new stickman-retro [voice:male] Your narration` — dark CRT-style story.
- Use `scenes` for one narrated scene per line. The standard Render button and
  list approve exactly the submitted draft. No new secret, browser runtime,
  voice or media dataset is required. The optional existing creator media
  library is shared; its contextual SFX and muted reaction cards still work.

## Design and acceptance
This native portrait Canvas adapter uses original deterministic articulated
stick figures with consistent proportions, expressions and character accents,
script-driven environments and props, walking/typing/exchange/reaction poses,
small localized motion, and phrase-timed reveals. Keep the main character and
object readable, place captions below acting, and let the shot's visible action
give the line meaning; don't add unrelated objects or constant motion for its
own sake. Use the existing 1.3x pitch-preserving offline KittenTTS cadence
and dialogue-first mix rather than third-party TTS or music. Caption timing
is estimated from processed speech, not ASR word alignment. Human review of
encoded picture and voice is still required before publishing. Draft takes
720x1280/24fps; final takes 1080x1920/30fps. Canvas rendering avoids 3D
WebGL overhead but still uses the already configured offline Chromium.

## Story staging upgrade

The reference B2 is an agent-authored layered-illustration workflow, including
image generation and a human-approved storyboard. The offline studio is still
an original procedural adaptation, not the full upstream image-generation
engine. Read the B2, native-portrait and B10 scene-staging reference guides
at the pinned revision for the distinction. No new paid model or music source
is used.

Send natural narration. The director now selects reusable illustrated settings,
cutaways, character actions, insert shots and reactions for bedtime,
exam/time pressure, meetings, flashbacks, conversations/imagined arguments,
wealth fantasies, assignments, deadline reveals and wake-up reactions.
Unrecognized story actions retain the general stickman staging. This is
deterministic semantic-pattern direction, not an LLM storyboard or a promise
of a bespoke illustration for every line.

Standalone production-note lines such as

    SFX: Meeting bell, typing, flashback whoosh, alarm clock, dramatic impact

or `[SFX: bell, typing]` are **not narration or captions**. They suggest
sound effects which are placed on relevant scenes when supported, with at most
six accents and no forced unrelated cues. Quoted dialogue mentioning SFX
remains spoken. The four new built-in bell, whoosh, alarm and impact effects
are original local non-musical sound effects; the user's approved SFX library
continues to work. No extra Kaggle dataset or Worker deployment is needed.
