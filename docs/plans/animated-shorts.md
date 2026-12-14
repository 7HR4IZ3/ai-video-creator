# Double Take: animated interactive Shorts

Status: renderer spike in `animation/` (5 s test clip, renders in about 5 s on CPU). Everything else is planned.

## Decisions

- Series name: **Double Take**.
- Format: **not fixed.** Every episode is built from reusable story devices. **Loop** is the default spine; **Two Angles** and **Pick a Door** are first-class devices, and others (witnesses, forged log) can be added later. See "Story devices".
- Mood and style: **comic**. Chunky ink outlines, flat fills, halftone textures, squash-and-stretch, bouncy easing, word-pop captions.
- Narration: **one narrator** for every episode, with extra character voices only when a scene needs them. Voice models: see `docs/local-voice-research.md` (December 2026 update).
- Answer reveal: **both** a comment on the video and a short recap at the start of the next episode.
- Release time: any. Publish on merge, optionally with `publishAt`.
- Review before publish: yes, merging the episode PR is the approval.
- No affiliate monetization.
- **No paid external APIs.** Everything runs from local, open tools that also run on a stock GitHub runner. See "Local-only toolchain".

## Product contract

One original, code-drawn animated YouTube Short per day. Each episode is a short interactive puzzle story that is easy to follow on the first watch, but hides a twist that is only obvious on a second watch. The viewer answers in the comments; the answer is revealed in a pinned comment and/or the next episode.

- Format: 1080×1920, 30 fps, 30–50 s (short enough that the Shorts autoloop invites the rewatch).
- Everything is drawn in code. No AI image or video models. Sound effects are synthesized; narration uses the existing local Chatterbox Turbo voice.
- Original characters, settings and art direction. Genre conventions are fine; copying any existing channel's look, characters or stories is not.
- Nothing is published without the owner's review.

## Who does what

| Step | Owner |
| --- | --- |
| Style bible, renderer code, scene functions, sound design | Claude, in an interactive session, once (then maintained) |
| Episode writing: story, clue placement, twist, captions, title, description | Claude, per episode, when asked |
| Render, inspect stills, diff against intent, fix, re-render | Claude, in the session |
| Review and approve | Owner, by merging the episode PR |
| Final render (reproducible) and YouTube upload | GitHub Actions, no AI involved |
| Answer comment after N hours | GitHub Actions, from the episode file (owner pins it in YouTube Studio) |

Claude performs the jobs the "Astra" article assigns to a video model: building the style bible, writing the renderer, the render/compare/fix loop, and episode JSON. Claude cannot ingest video with sound natively; for any reference study it extracts frames with ffmpeg and transcribes or analyzes audio with tools.

## Local-only toolchain

| Need | Tool | Where it runs | Cost |
| --- | --- | --- | --- |
| Story, script, clue design, captions, metadata | Claude, in the owner's interactive session | Session | Owner's existing Claude plan |
| Drawing | pycairo (prebuilt wheels on PyPI) | Session and CI | Free |
| Sound effects | numpy synthesis | Session and CI | Free |
| Narration | Chatterbox Turbo, CPU, locked env already in `requirements/` | CI (see note) | Free |
| Caption timing | Existing local forced alignment (`RENDER_PYTHON`) | CI | Free |
| Encode and mux | FFmpeg | Session and CI | Free |
| Upload and comment | YouTube Data API v3 with existing OAuth secrets | CI | Free, within the daily quota |

No LLM or other model API is called from CI: the creative work is already committed in `episode.json` by the time CI runs. The YouTube Data API is the only external service. Publishing to YouTube requires it, and it is free within its quota. The API can post comments but cannot pin them, so the owner pins the answer comment by hand (one tap in Studio). The next episode's opening recap also carries the answer.

Note: this cloud session's network does not allow Hugging Face, so Chatterbox weights cannot be downloaded here. In-session previews therefore use synthesized sound only, with timing estimated from the script. The PR preview workflow renders the voiced version. Allowing the Hugging Face hosts in the environment would enable voiced previews in-session too.

## Story devices

There is no fixed format. An episode is a list of beats, and each beat uses one of a small set of devices that the renderer and validator understand. Episodes combine devices freely: for example, a Loop whose middle is told from Two Angles, or a Pick a Door whose right answer is only visible on the loop's second pass.

All devices share one rule: the twist is **fair**. Every clue is on screen on the first watch, just not where the eye is directed. The answer comment points to the timestamp.

**Supported from the start:**

- **Loop (default spine).** The last frame matches the first frame, so the Shorts autoloop carries the viewer straight into a second watch, and the ending recontextualizes the opening. The validator checks that the final frame and the first frame are visually continuous (same scene, camera and character poses within tolerance) and that the narration's last line flows into its first.
- **Two Angles.** The same span of story time is shown twice from different viewpoints. The second view reveals what the first missed. The renderer replays the same timeline with a different camera and character focus, so both angles are consistent by construction.
- **Pick a Door.** Two or three choices on screen, and the viewer votes in the comments. One choice is right, decided by a hint shown earlier. The result opens the next episode.

**Later candidates:** Three Witnesses (one alibi contradicts what is on screen) and Night Log (one forged entry).

The device catalog grows only when a device has renderer support, validation rules and one tested episode.

### Original idea list (for reference)

1. **Three Witnesses.** A small incident (broken vase, missing cake). Three characters each give a one-line alibi with a short flashback. One flashback contains a visual contradiction (shadow direction, a clock, a wet umbrella). End card: "Who's lying? 1, 2 or 3". Rewatch to catch it. Very repeatable, low production cost.
2. **The Loop.** The story ends on a frame that seamlessly becomes the first frame, and the ending recontextualizes the opening ("the stranger at the door was him all along"). End card: "Watch again. What changed?". Uses the Shorts autoloop directly.
3. **Pick a Door.** A character faces two or three choices. Viewers vote. A tiny hint in the first two seconds decides which choice is right. The next episode opens with the result, so it becomes a running series.
4. **Night Log.** A lighthouse keeper (or space-station watcher) reads tonight's log entries. One entry is forged, with a wrong date, wrong handwriting color or impossible weather. "Which entry is fake?". A light-mystery cousin of rule-horror without copying any one channel.
5. **Two Angles.** Ten seconds of a scene from character A's view, then the same ten seconds from B's view. The second angle reveals what A missed. Ask before the second angle: "What's in the box?".


## Repository layout (proposed)

```
animation/
  style/bible.json          # palette, canvas, character specs, camera moves, caption rules, audio cues
  renderer/                 # scene functions, character rig, caption layout, sfx synthesis
  renderer/render.py        # render | stills | preview | validate (Python CLI)
episodes/
  0001/episode.json         # script, cast, scenes, timings, clue, answer, captions
  0001/meta.json            # title, description, tags, publish time, answer comment
.github/workflows/
  shorts-publish.yml        # on merge: validate, render, upload, schedule pinned answer
  shorts-preview.yml        # on PR: validate, render, attach preview artifact
```

Rendered MP4s are **not** committed. CI re-renders from `episode.json` (renders are expected to take well under a minute on CPU), so what was reviewed is what gets published: the PR preview and the publish render come from the same inputs and code revision.

## Episode file (sketch)

```json
{
  "id": "0001",
  "title": "Which door hides the cake?",
  "devices": ["loop", "two-angles", "pick-a-door"],
  "previously": { "episode": "0000", "line": "Last time: it was the cat." },
  "voices": { "narrator": "narrator", "mira": "voice-b" },
  "cast": [{ "id": "mira", "rig": "bean", "colors": "teal" }],
  "beats": [
    { "id": "open", "set": "hallway", "camera": "wide", "narration": "Mira swore she'd never touch the cake.",
      "caption": ["never", "touch"], "loop_anchor": "start" },
    { "id": "angle-a", "device": "two-angles", "span": "kitchen-0-6s", "camera": "mira" },
    { "id": "angle-b", "device": "two-angles", "span": "kitchen-0-6s", "camera": "fridge",
      "reveal": "frosting on Mira's elbow" },
    { "id": "doors", "device": "pick-a-door", "choices": ["red", "blue"], "correct": "blue",
      "hint": { "beat": "open", "description": "blue crumbs on the hallway rug" } },
    { "id": "close", "set": "hallway", "camera": "wide", "narration": "...so Mira swore",
      "loop_anchor": "end" }
  ],
  "answer": "blue",
  "answer_comment": "Blue! Look at the rug at 0:02: blue crumbs."
}
```

Beat times are not written by hand. They come from the narration's measured duration plus per-beat padding, so voice changes never break sync.

`validate` checks that every device's rules hold (loop anchors present and continuous, both angles cover the same span, exactly one correct door with an earlier hint), that captions are 6 words per line or fewer, that every hint or reveal is on screen for at least 0.5 s, and that an answer comment exists.

## Daily workflow

1. Owner opens a session: "make today's episode" (optionally with a theme).
2. Claude writes `episodes/NNNN/`, renders locally, inspects stills at key beats (hook, clue, end card) and the full render, fixes issues, and states where the clue is.
3. Claude opens a PR. `shorts-preview.yml` renders and attaches the MP4 as an artifact.
4. Owner watches the preview, requests changes or merges.
5. `shorts-publish.yml` renders again and uploads via the YouTube Data API (title with #Shorts, description, tags, `publishAt` for a scheduled release). It records the video ID back in `meta.json`.
6. A scheduled job posts the answer comment after the configured delay; the owner pins it. The next episode opens with a two-second "Last time: it was Mira!" recap.

## Build order

1. **Renderer spike (done):** Python + pycairo piped to FFmpeg; one character rig, a room, a word-pop caption, synthesized sound effects, a 5 s 1080×1920 clip and review stills.
2. **Style bible v1:** an original art direction (palette, character rig, camera moves, caption style, sfx list). Owner signs off on still frames.
3. **Device engine:** the beat schema, timeline from narration durations, the three devices (Loop, Two Angles, Pick a Door) with their validation rules, and an end card and "previously" opener.
4. **Episode 0001 end-to-end locally,** with the render, stills and the check loop.
5. **CI preview workflow** on PRs.
6. **Publish workflow:** reuse `src/uploaders/youtube.ts` and the existing YTB_* secrets. Replace the placeholder `youtube-upload.yml`. Upload as private first for testing.
7. **Answer-comment job** (posts the comment; pinning is manual).
8. **More devices** (Three Witnesses, Night Log) once the first three are stable.

## Risks and rules

- **Originality:** no imitating a specific channel's characters, look or stories.
- **YouTube's repetitious-content policy:** vary settings, cast, device combinations and clue types. Track them in an episode index so they rotate.
- **Fairness of twists:** a reveal that relies on a clue invisible at phone size breaks trust. Check stills at 360 px wide.
- **Disclosure:** the content is clearly animated, so YouTube's altered/synthetic-content label should not apply. Recheck the current policy before launch.
- **GitHub Actions use:** each episode needs one short render plus an upload, which is in line with the project's CI use.

## Open questions

- Bundled comic display font (an OFL-licensed font committed to the repo, so CI does not depend on system fonts).
- Narrator and character voice model: run **Double Take cast voice audition** (`.github/workflows/cast-voice-audition.yml`, script and cast in `animation/voices/`) and choose by listening.
