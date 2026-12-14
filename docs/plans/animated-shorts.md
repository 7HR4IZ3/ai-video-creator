# Animated interactive Shorts

Status: renderer spike in `animation/` (5 s test clip, renders in about 5 s on CPU). Everything else is planned.

## Decisions

- Format: **Three Witnesses** first; **The Loop** later as occasional specials.
- Mood and style: **comic**. Chunky ink outlines, flat fills, halftone textures, squash-and-stretch, bouncy easing, word-pop captions.
- Narration: **voice-over**, using the existing local Chatterbox Turbo voice.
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

## Format ideas

All share one rule: the twist is **fair**. Every clue is on screen on the first watch, just not where the eye is directed. The pinned reveal comment points to the timestamp.

1. **Three Witnesses.** A small incident (broken vase, missing cake). Three characters each give a one-line alibi with a short flashback. One flashback contains a visual contradiction (shadow direction, a clock, a wet umbrella). End card: "Who's lying? 1, 2 or 3". Rewatch to catch it. Very repeatable, low production cost.
2. **The Loop.** The story ends on a frame that seamlessly becomes the first frame, and the ending recontextualizes the opening ("the stranger at the door was him all along"). End card: "Watch again. What changed?". Uses the Shorts autoloop directly.
3. **Pick a Door.** A character faces two or three choices. Viewers vote. A tiny hint in the first two seconds decides which choice is right. The next episode opens with the result, so it becomes a running series.
4. **Night Log.** A lighthouse keeper (or space-station watcher) reads tonight's log entries. One entry is forged, with a wrong date, wrong handwriting color or impossible weather. "Which entry is fake?". A light-mystery cousin of rule-horror without copying any one channel.
5. **Two Angles.** Ten seconds of a scene from character A's view, then the same ten seconds from B's view. The second angle reveals what A missed. Ask before the second angle: "What's in the box?".

Recommendation: start with **Three Witnesses**. It is the easiest to understand, the clue mechanic is mechanical enough to template, and episodes vary naturally by swapping incident, cast and contradiction type. Add **The Loop** later as occasional special episodes.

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
  "format": "three-witnesses",
  "title": "Who broke the vase?",
  "duration_s": 42,
  "cast": [{ "id": "mira", "rig": "round-head", "palette": "teal" }],
  "scenes": [
    { "t": 0.0, "scene": "incident", "caption": "The vase is broken.", "sfx": ["crash"] },
    { "t": 6.0, "scene": "alibi", "speaker": "mira", "caption": "I was outside all day.",
      "details": { "umbrella": "wet", "window": "sunny" } }
  ],
  "clue": { "t": 9.2, "description": "Mira's umbrella drips, but the window shows sun" },
  "answer": "Mira",
  "end_card": "Who's lying? 1, 2 or 3",
  "answer_comment": "It was Mira. Her umbrella is dripping at 0:09 but it's sunny outside."
}
```

`validate` checks timing overlaps, caption length (≤ 6 words per line), that the clue timestamp lies inside a scene, and that an answer and answer comment exist.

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
3. **Format template:** scene functions for Three Witnesses (incident, alibi, flashback, end card), plus the episode schema and `validate`.
4. **Episode 0001 end-to-end locally,** with the render, stills and the check loop.
5. **CI preview workflow** on PRs.
6. **Publish workflow:** reuse `src/uploaders/youtube.ts` and the existing YTB_* secrets. Replace the placeholder `youtube-upload.yml`. Upload as private first for testing.
7. **Answer-comment job** (posts the comment; pinning is manual).
8. **Second format** (The Loop) once the first is stable.

## Risks and rules

- **Originality:** no imitating a specific channel's characters, look or stories.
- **YouTube's repetitious-content policy:** vary incidents, settings, cast and contradiction types. Track used clue types in an index so they rotate.
- **Fairness of twists:** a reveal that relies on a clue invisible at phone size breaks trust. Check stills at 360 px wide.
- **Disclosure:** the content is clearly animated, so YouTube's altered/synthetic-content label should not apply. Recheck the current policy before launch.
- **GitHub Actions use:** each episode needs one short render plus an upload, which is in line with the project's CI use.

## Open questions

- Series name.
- Bundled comic display font (an OFL-licensed font committed to the repo, so CI does not depend on system fonts).
- Narrator: a single narrator voice, or the narrator plus distinct witness voices (Chatterbox reference audio per character)?
