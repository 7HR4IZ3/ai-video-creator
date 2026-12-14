# Local narration research

## December 2026 update: narrator plus character voices for animated Shorts

Researched 2026-12-14 for the comic Shorts in `docs/plans/animated-shorts.md`: one narrator per episode plus occasional character voices, synthesized on CPU-only GitHub-hosted runners, no paid APIs, output used in public (and potentially monetized) videos. Source reading only. Nothing below has been run on a runner yet. "Verified" means read from the project's own GitHub README or LICENSE file. Model-card licenses on Hugging Face could not be opened from this session, so weight licenses must be confirmed there before locking.

### Requirements that change the ranking

- **Expressive, comic delivery** matters more than raw speed. Episodes are 30–50 s, so even 1× real time is acceptable on a 2-core private-repo runner.
- **Several distinct voices from one install.** Character voices should come from the same engine as the narrator (one dependency set, one cache), selected by a reference clip or a preset.
- **Commercially usable weights and voices.** Both the model license and each reference voice's license count.

### Candidates

| Model | Size / CPU claim | Voices | License (code / weights) | Fit |
| --- | --- | --- | --- | --- |
| **Chatterbox Turbo** (already integrated) | 350M; CPU works but slowest here | Clone from reference clip; vocal tags such as `[laugh]` | MIT (verified earlier) | **Narrator default.** Most expressive option already wired into CI. |
| **Chatterbox Nano** | 110M; vendor: 3× real time on 8 cores | Clone from reference; same tags; same `ChatterboxTurboTTS` API with `nano=True` | MIT | Same engine, faster; audition as the narrator or for character lines. |
| **Kyutai Pocket TTS** | ~100M; README: ~6× real time on 2 cores of an M4, "uses only 2 CPU cores", no GPU speedup | Clone from a WAV; 25+ catalog voices with per-voice licenses; voices can be exported to fast-loading embeddings; small 2M–18M English variants | Code MIT (verified LICENSE). Weights: see HF card; secondary sources say CC-BY-4.0, cloning gated behind accepting terms | **Strongest new CPU candidate**, especially for character voices on 2-core runners. Has a CPU-only install path that avoids CUDA wheels. |
| **MOSS-TTS-Nano** | 0.1B; ONNX CPU build with no PyTorch, README: runs on a single M4 core | Zero-shot cloning (main mode); 20 languages; 48 kHz stereo | Apache-2.0 (verified repo LICENSE); the HF card has deferred to that file | Good audition candidate; ONNX makes CI install light. Expressiveness unknown. |
| **Kokoro-82M** | 82M; fast | Presets only, no cloning | Apache-2.0 | Baseline. Also useful for generating **synthetic reference clips** for other engines (see below). |
| **Gradium Phonon 31M** (Oct 2026) | 31M; vendor: ~30× real time on an M5 | English presets (count differs by source); no cloning | 31M English: Apache-2.0. **40M variants: CC BY-NC (exclude)** | Very fast but likely flatter; audition for small side-character lines only. |
| **NeuTTS Air** | 0.5B-class; GGUF Q4/Q8 via llama.cpp on CPU | Clone from 3–15 s reference plus transcript | Air reportedly Apache-2.0; other NeuTTS models use a custom "Open License" | Optional audition. A watermark claim exists but is unconfirmed. |

**Excluded:** Fish S2 Pro (research license), Phonon 40M (non-commercial), Higgs TTS 3 (attribution and product terms; GPU-class), Qwen3-TTS 1.7B (needs GPU for reasonable speed; keep only as an occasional quality reference), and Spero-1 (sources disagree on whether its weights are released at all).

### Where character voices come from

Cloning-based engines need a reference clip for every voice, and that clip's rights matter as much as the model's.

1. **Preferred: synthetic references.** Generate a short neutral clip with an Apache-licensed preset engine (Kokoro or Phonon 31M), then use it as the reference for Chatterbox, Pocket TTS or MOSS. No real person's voice is involved. Pitch and speed can be shifted before cloning to widen the cast.
2. **Catalog voices with permissive per-voice licenses** (for example, Pocket TTS's catalog notes the license for each voice; VCTK-derived voices are CC-BY 4.0, which requires attribution in the description).
3. **The owner's own voice, or friends with written consent.**

Never clone a recognizable real person (celebrity or creator) without permission.

Store each voice as `animation/voices/<id>/` containing the reference clip, its source and license, and the engine settings. Commit that directory so CI is reproducible.

### Proposed audition (extends the existing Expressive voice workflow)

- **Script:** one 40 s comic episode script: a narrator with a deadpan setup, a punchline with a laugh tag, a whispered aside, and two short character lines.
- **Engines:** Chatterbox Turbo, Chatterbox Nano, Pocket TTS (default and 18M), MOSS-TTS-Nano ONNX, Kokoro, Phonon 31M. Each runs as its own matrix job on `ubuntu-latest`, cold and warm.
- **Record:** synthesis time, peak memory, real-time factor, artifacts, and a word-level check against the script (alignment failures).
- **Decide by listening:** narrator first (comic timing, identity stability), then the character voices (distinctness next to the narrator).

### Measured on GitHub-hosted runners (2026-12-14)

[Run 49328142993](https://github.com/7HR4IZ3/ai-video-creator/actions/runs/49328142993): `ubuntu-latest`, 4 CPU threads, the fixed 10-line script in `animation/voices/audition-script.json`. "Time ratio" is generation time divided by audio length, excluding model load; below 1 means faster than real time.

| Engine | Load s | Audio s | Generation s | Time ratio | Peak RAM | Voices |
| --- | --- | --- | --- | --- | --- | --- |
| Pocket TTS 4.0.1 | 5.7 | 38.5 | 10.6 | 0.28 | 1.1 GB | catalog voices (no HF token, so cloning unavailable) |
| Kokoro | 7.4 | 37.2 | 10.3 | 0.28 | 1.9 GB | presets |
| Chatterbox Nano | 32.8 | 33.6 | 71.9 | 2.14 | 4.5 GB | cloned from synthetic refs |
| Chatterbox Turbo | 51.3 | 33.5 | 100.0 | 2.98 | 6.4 GB | cloned from synthetic refs |
| MOSS-TTS-Nano ONNX | (per line) | 35.4 | 110.3 | 3.11 | 2.2 GB | cloned from synthetic refs; each line reloads the model, so this is pessimistic |

Every engine finishes a 40 s episode in under 2.5 minutes, so speed does not decide the choice for one episode a day; listening does. Chatterbox Turbo's 6.4 GB peak is close to the 8 GB limit of private-repository standard runners. Chatterbox output carries Resemble's inaudible Perth watermark by design. The first run failed for both Chatterbox jobs because the adapter deep-copied conditioning tensors; it now keeps them by reference.

### Sources

- [Kyutai Pocket TTS repository](https://github.com/kyutai-labs/pocket-tts), [model card](https://huggingface.co/kyutai/pocket-tts), [voice licenses](https://huggingface.co/kyutai/tts-voices), [launch post](https://kyutai.org/blog/2026-01-13-pocket-tts)
- [MOSS-TTS-Nano repository](https://github.com/OpenMOSS/MOSS-TTS-Nano), [model card](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M)
- [Gradium Phonon announcement](https://gradium.ai/blog/release-phonon-open-weight), [MarkTechPost summary](https://www.marktechpost.com/2026/10/22/gradium-phonon-31m-on-device-tts/)
- [NeuTTS repository](https://github.com/neuphonic/neuTTS), [NeuTTS Air model card](https://huggingface.co/neuphonic/neutts-air)
- [Chatterbox repository](https://github.com/resemble-ai/chatterbox)
- Secondary roundups (used for discovery, not as evidence): [Thunder Compute](https://www.thundercompute.com/blog/best-open-source-text-to-speech-models), [ocdevel](https://ocdevel.com/blog/20250720-tts)

## Earlier research (October 2026)

Verified against primary sources on 2026-10-14. This is source research, not a listening test or a benchmark on this computer. No models were installed or downloaded. Context7 was used to resolve and query `/blaizzy/mlx-audio`, then cross-checked against upstream documentation.

## Recommendation

The user prioritizes voice quality over model size or runtime. The audition workflow therefore includes Qwen3-TTS 1.7B CustomVoice as the main direction-controllable candidate, Chatterbox Turbo and Nano, and Kokoro as a baseline. The CPU practicality discussion below is an operating-cost comparison, not a reason to select the smallest voice before listening.

For the clarified target—**standard Ubuntu CPU-only GitHub Actions**—start with **Kokoro-82M as the dependable small baseline**, and audition **Chatterbox Nano** for a more expressive CPU alternative. Keep Qwen3-TTS 1.7B as an optional quality audition when runtime budgets permit, rather than the automated default. MLX is an Apple-only local development option and must not be used by the Ubuntu worker. This recommendation concerns deployment practicality and controls, not an established quality ranking.

Do not select a narrator from a leaderboard alone. Render the same suspense, embarrassment, confrontation, and quiet-payoff passages with each candidate, without music. Reject omitted/repeated words, inconsistent identity, clipped endings, and exaggerated acting before scoring preference. Measure generation time and peak memory on the actual machine.

## Candidates

### Qwen3-TTS: controllable optional audition

The official release is dated January 22, 2026 and includes 0.6B and 1.7B checkpoints. **1.7B CustomVoice** supports nine preset speakers and natural-language delivery instructions; English-native presets include Ryan and Aiden. **1.7B VoiceDesign** creates voices from descriptions. **Base** checkpoints clone a reference voice; the published cloning interface takes reference audio and its transcript. These are separate checkpoints, not interchangeable modes. The official model table marks instruction control for the 1.7B CustomVoice and VoiceDesign models, but not the 0.6B CustomVoice model. Models are Apache-2.0. The official implementation demonstrates CUDA inference. [Qwen upstream](https://github.com/QwenLM/Qwen3-TTS)

MLX Audio provides an Apple Silicon implementation and quantized checkpoints. Its Qwen adapter exposes `generate_custom_voice` with `speaker`, `language`, and `instruct`; its model documentation covers CustomVoice, VoiceDesign, and Base. Use the 1.7B CustomVoice variant when performance directions matter; use 0.6B as a speed comparison rather than assuming equivalent control. MLX is a community port, distinct from the upstream CUDA implementation. [MLX Qwen documentation](https://github.com/Blaizzy/mlx-audio/blob/main/mlx_audio/tts/models/qwen3_tts/README.md)

### Chatterbox: expressive alternative, with several distinct models

The upstream repository currently lists Turbo (350M English), Nano (110M English), Multilingual V3 (500M), and the original English model. Turbo supports vocal-event tags such as laughter and a voice-reference clip. The original supports exaggeration and classifier-free-guidance controls. The repository is MIT licensed. The documented development environment is Debian/Python 3.11; CUDA examples do not establish Mac throughput. The original model has an official Mac example selecting MPS when available. Do not assume that example validates Turbo on MPS. [Repository and model table](https://github.com/resemble-ai/chatterbox), [official Mac example](https://github.com/resemble-ai/chatterbox/blob/master/example_for_mac.py)

Chatterbox Flash also exists as a separate block-diffusion research implementation. Treat it as a later audition candidate, not a drop-in Turbo upgrade. Its existence alone does not prove this project's hardware or dependency compatibility. [Flash repository](https://github.com/resemble-ai/chatterbox-flash)

### Kokoro: useful baseline and preview voice

Kokoro-82M is a small Apache-2.0 model. Its upstream pipeline returns generated chunks and audio; it supports preset voices and speed adjustment. It is a reasonable cheap preview/control condition, but the reviewed interface does not offer the same free-form emotional directions or reference-voice cloning as Qwen's larger variants. Do not confuse low model size with poor quality without listening. [Model card](https://huggingface.co/hexgrad/Kokoro-82M), [upstream usage](https://github.com/hexgrad/kokoro)

### Fish S2 Pro: expressive, but unsuitable as an unrestricted default

S2 Pro exposes inline natural-language emotion/prosody tags and multi-speaker generation. Its architecture contains a 4B slow model plus a 400M fast model. The published low-latency measurements are on an NVIDIA H200, not a Mac. Its weights use the **Fish Audio Research License**: research/noncommercial use is free; commercial use requires a separate license. That prevents treating it as an unrestricted default for monetized story output. [Official model card and license summary](https://huggingface.co/fishaudio/s2-pro)

The current Fish repository also advertises **Drama 3**, a larger 35B-A3B model with revision and infilling features, under a different community license. The repository explicitly says S2 Pro retains its research license. Newer repository licensing therefore must not be applied retroactively to S2 Pro weights. Drama 3 needs its own license/hardware evaluation before consideration. [Fish upstream](https://github.com/fishaudio/fish-speech)

### Higgs TTS 3: later audition, license-specific

Higgs TTS 3 provides voice cloning and inline emotion/style/prosody controls. Its creator grant permits monetized videos with prominent attribution, while embedding or hosting the model in a product requires a separate commercial license. This distinction matters for a distributable video application. Its reported server speed uses an H100 and is not a Mac promise. [Official model card](https://huggingface.co/bosonai/higgs-tts-3-4b)

## Optional Mac development path

MLX Audio documents Apple Silicon, Python 3.10+, MLX, and FFmpeg for compressed audio output. It supports Kokoro, Qwen3-TTS, Chatterbox multilingual, and other architectures, but support in a library is not evidence of acceptable memory or speed on this Mac. It also supplies an OpenAI-compatible server, so a Bun application can call a separate local Python worker. Pin the worker version and model revision after evaluation. [MLX Audio requirements and supported models](https://github.com/Blaizzy/mlx-audio)

No credible minimum RAM/VRAM or runtime for the deployment runner was established. Do not promise real-time generation based on these sources.

## Captions and quality gate

TTS chunk boundaries are not word timestamps. Generate short coherent story beats, preserve their exact spoken text, concatenate with deliberate pauses, then align the final waveform against that text. MLX Audio documents **Qwen3-ForcedAligner** with word start/end times; this is a better conceptual fit than allowing a fresh transcript to silently rewrite approved captions. [Forced alignment example](https://github.com/Blaizzy/mlx-audio#qwen3-asr--forcedaligner)

Proposed acceptance procedure (product decisions, not published model capabilities):

1. Use the same 30–60 second script for every voice audition, and a longer 3-minute script to expose drift.
2. Listen blind for believable intent, pronunciation, phrase rhythm, and consistent identity.
3. Check audio against the approved text; reject omitted or added words and retry only the failed beat.
4. Check the joins, clipping, loudness, and caption alignment after assembly.
5. Save model revision, voice settings, seed where supported, reference identity, and generation timings with each take.

A new voice cannot fix a flat script. Narration should receive beat-level intent (for example, restrained disbelief) separately from spoken words, with renderer-specific control tags generated by the voice adapter. Never send one model's tags blindly to another model.

## GitHub Actions CPU deployment

Chatterbox Nano is a particularly relevant newer candidate: its official MIT model card explicitly supports CPU inference through the Turbo class with `nano=True`, and claims three times real time on eight CPU cores. The card supplies no equivalent GitHub Actions measurement. Do not extrapolate that result to a smaller shared runner. It supports vocal tags and reference-voice input. [Nano model card](https://huggingface.co/ResembleAI/chatterbox-nano)

GitHub documents different standard Linux resources for public and private repositories; the common x64 Ubuntu public runner has four CPUs and 16 GB RAM, while private repository standard Linux runners have two CPUs and 8 GB. Larger/GPU runners are a different offering. These resources make small CPU models the sensible baseline, but do not establish synthesis speed. [GitHub runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

Proposed CI policy: pin the Ubuntu image, Python minor version, dependency lock, model repository revision, and voice asset checksum. Cache model weights using the model revision in the cache key; cache Python downloads separately. Emit cold-start/download time, warm synthesis time, generated duration, and peak memory. Run a short smoke narration before a complete job; retain audio and script as job artifacts when quality checks fail. Never rely on an unpinned latest checkpoint or imply that a cache hit verifies model integrity. These are engineering recommendations, not commands tested here.

A CPU benchmark on the actual GitHub-hosted runner remains required before choosing Nano over Kokoro or setting timeout budgets. No runner job was executed during this research.

### Verified upstream API entry points

For Kokoro, the upstream example uses `KPipeline(lang_code="a")`, then `pipeline(text, voice="af_heart")` and yields `(graphemes, phonemes, audio)` chunks at 24 kHz. CPU can be selected explicitly rather than relying on accelerator auto-detection. Its documented dependencies include the `kokoro` Python package and eSpeak NG fallback. [Kokoro upstream](https://github.com/hexgrad/kokoro)

For Nano, the published entry point is `ChatterboxTurboTTS.from_pretrained(device="cpu", nano=True)` followed by `model.generate(text, audio_prompt_path=reference_path)` and saving at `model.sr`. The documentation recommends Python 3.11 and installs `chatterbox-tts`. Treat that as an API discovery result, not a verified release pin: confirm that the selected package release actually includes Nano before locking it, or pin an audited upstream commit. [Nano official usage](https://huggingface.co/ResembleAI/chatterbox-nano)

There is no tested package lock or model revision in this research note. Implementation must resolve and record exact immutable revisions; inventing a version number here would make the automation less repeatable.
