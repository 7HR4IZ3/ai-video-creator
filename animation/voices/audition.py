"""Double Take cast voice audition: one narrator plus character voices, CPU only.

Two steps, each run in the Python environment of the engine involved:

  # 1. Synthetic reference clips (Kokoro presets, pitch-shifted). No real person's voice is used.
  python animation/voices/audition.py refs --out audition/refs

  # 2. Render the fixed script with one engine, cloning from those references where supported.
  python animation/voices/audition.py render --engine chatterbox-turbo --refs audition/refs --out audition/chatterbox-turbo

Engines: kokoro, chatterbox-turbo, chatterbox-nano, pocket-tts, moss-onnx.
Every run writes one WAV per line, the assembled episode as MP3, and report.json with timings and peak memory.
"""

import argparse
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ENGINES = ["kokoro", "chatterbox-turbo", "chatterbox-nano", "pocket-tts", "moss-onnx"]
CHATTERBOX_TAGS = {"chuckle", "laugh", "sigh"}
TAG = re.compile(r"\[([a-z]+)\]\s*")


def load(name):
    return json.loads((HERE / name).read_text())


def profiles():
    return json.loads((REPO / "config" / "voice-profiles.json").read_text())


def threads():
    return max(1, min(os.cpu_count() or 2, int(os.getenv("TTS_CPU_THREADS", "4"))))


def plain(text):
    """Text for engines without vocal-event tags."""
    return TAG.sub("", text).strip()


def chatterbox_text(text):
    def keep(match):
        return f"[{match.group(1)}] " if match.group(1) in CHATTERBOX_TAGS else ""
    return TAG.sub(keep, text).strip()


def peak_rss_mb():
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(own, children) / 1024, 1)  # Linux reports KiB


def seed_everything():
    import random

    import numpy as np
    seed = int(os.getenv("TTS_SEED", "42"))
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed)
        torch.set_num_threads(threads())
    except ImportError:
        pass
    return seed


# ---------------------------------------------------------------- Kokoro


def kokoro_pipeline():
    from huggingface_hub import snapshot_download
    from kokoro import KModel, KPipeline
    revision = profiles()["kokoro"]["revision"]
    path = Path(snapshot_download("hexgrad/Kokoro-82M", revision=revision,
                                  allow_patterns=["config.json", "kokoro-v1_0.pth", "voices/*.pt"]))
    model = KModel(repo_id="hexgrad/Kokoro-82M", config=str(path / "config.json"),
                   model=str(path / "kokoro-v1_0.pth")).to("cpu").eval()
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=model, device="cpu")

    def speak(text, voice, speed=1.0):
        voice_path = path / "voices" / f"{voice}.pt"
        if not voice_path.is_file():
            raise ValueError(f"Kokoro voice not found: {voice}")
        import numpy as np
        chunks = [r.audio.detach().cpu().numpy() for r in pipeline(text, voice=str(voice_path), speed=speed)]
        if not chunks:
            raise RuntimeError("Kokoro returned no audio")
        return np.concatenate(chunks)

    return speak, 24000, {"revision": revision}


def make_refs(out):
    import soundfile as sf
    seed_everything()
    cast = load("cast.json")
    speak, rate, info = kokoro_pipeline()
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    for speaker, spec in cast["speakers"].items():
        raw = out / f"{speaker}.raw.wav"
        sf.write(raw, speak(cast["reference_text"], spec["kokoro_voice"]), rate, subtype="PCM_16")
        factor = 2 ** (spec["pitch_semitones"] / 12)
        # Shift pitch while keeping duration: resample up/down, then restore tempo.
        filters = f"asetrate={rate}*{factor:.6f},aresample={rate},atempo={1 / factor:.6f}"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af", filters,
                        "-ac", "1", "-ar", str(rate), str(out / f"{speaker}.wav")], check=True)
        raw.unlink()
        made[speaker] = {"kokoro_voice": spec["kokoro_voice"], "pitch_semitones": spec["pitch_semitones"]}
    (out / "refs.json").write_text(json.dumps({"source": "kokoro", **info, "speakers": made,
                                               "text": cast["reference_text"]}, indent=2))
    print(f"[Refs] wrote {', '.join(made)} to {out}")


# ---------------------------------------------------------------- Engines


def engine_kokoro(refs):
    speak, rate, info = kokoro_pipeline()
    presets = load("cast.json")["engines"]["kokoro"]["presets"]
    return (lambda speaker, text: speak(plain(text), presets[speaker])), rate, {**info, "voices": presets}


def engine_chatterbox(refs, nano):
    import torch
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    from huggingface_hub import snapshot_download
    name = "chatterbox-nano" if nano else "chatterbox-turbo"
    profile = profiles()[name]
    path = snapshot_download(f"ResembleAI/{name}", revision=profile["revision"],
                             allow_patterns=["*.safetensors", "*.json", "*.txt", "*.pt", "*.model"])
    model = ChatterboxTurboTTS.from_local(path, device="cpu", nano=nano)
    conds = {}

    def speak(speaker, text):
        with torch.inference_mode():
            if speaker not in conds:
                # prepare_conditionals builds a fresh Conditionals object, so keeping a reference per
                # speaker is enough (its tensors are not graph leaves and cannot be deep-copied).
                model.prepare_conditionals(str(refs / f"{speaker}.wav"))
                conds[speaker] = model.conds
            model.conds = conds[speaker]
            wav = model.generate(chatterbox_text(text), temperature=profile["temperature"], top_p=profile["top_p"],
                                 repetition_penalty=profile["repetition_penalty"])
        return wav.detach().cpu().numpy().reshape(-1)

    return speak, model.sr, {"revision": profile["revision"], "voices": "cloned from refs"}


def engine_pocket(refs):
    from pocket_tts import TTSModel
    model = TTSModel.load_model()
    presets = load("cast.json")["engines"]["pocket-tts"]["presets"]
    states, used = {}, {}

    def speak(speaker, text):
        if speaker not in states:
            try:
                states[speaker] = model.get_state_for_audio_prompt(str(refs / f"{speaker}.wav"))
                used[speaker] = "cloned from refs"
            except Exception as error:  # gated cloning weights unavailable: fall back to catalog voice
                print(f"[Pocket] cloning unavailable for {speaker} ({type(error).__name__}: {error}); "
                      f"using catalog voice {presets[speaker]}", flush=True)
                states[speaker] = model.get_state_for_audio_prompt(presets[speaker])
                used[speaker] = f"catalog:{presets[speaker]}"
        return model.generate_audio(states[speaker], plain(text)).detach().cpu().numpy().reshape(-1)

    import importlib.metadata
    return speak, model.sample_rate, {"version": importlib.metadata.version("pocket-tts"), "voices": used}


def engine_moss(refs):
    import numpy as np
    import soundfile as sf
    moss_dir = Path(os.environ["MOSS_DIR"])
    tmp = Path(tempfile.mkdtemp(prefix="moss-"))
    seed = os.getenv("TTS_SEED", "42")

    def speak(speaker, text):
        out = tmp / "line.wav"
        # The upstream CLI reloads the model on every call; load time is part of each line's cost here.
        subprocess.run([sys.executable, "infer_onnx.py", "--prompt-audio-path", str((refs / f"{speaker}.wav").resolve()),
                        "--text", plain(text), "--output-audio-path", str(out), "--cpu-threads", str(threads()),
                        "--disable-wetext-processing", "--seed", seed], cwd=moss_dir, check=True)
        audio, rate = sf.read(out, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        speak.rate = rate
        return audio

    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=moss_dir, capture_output=True, text=True).stdout.strip()
    return speak, 48000, {"commit": commit, "voices": "cloned from refs", "note": "per-line subprocess, includes model load"}


# ---------------------------------------------------------------- Render


def render(engine, refs, out):
    import numpy as np
    import soundfile as sf
    seed = seed_everything()
    script = load("audition-script.json")
    started = time.perf_counter()
    if engine == "kokoro":
        speak, rate, info = engine_kokoro(refs)
    elif engine.startswith("chatterbox"):
        speak, rate, info = engine_chatterbox(refs, nano=engine == "chatterbox-nano")
    elif engine == "pocket-tts":
        speak, rate, info = engine_pocket(refs)
    else:
        speak, rate, info = engine_moss(refs)
    loaded = time.perf_counter()

    lines_dir = out / "lines"
    lines_dir.mkdir(parents=True, exist_ok=True)
    pieces, report_lines, failures = [], [], []
    for index, line in enumerate(script["lines"]):
        t0 = time.perf_counter()
        try:
            audio = np.asarray(speak(line["speaker"], line["text"]), dtype=np.float32).reshape(-1)
            line_rate = getattr(speak, "rate", rate)
        except Exception as error:
            failures.append({"line": index + 1, "error": f"{type(error).__name__}: {error}"})
            print(f"[{engine}] line {index + 1} failed: {error}", flush=True)
            continue
        seconds = audio.size / line_rate
        words = len(plain(line["text"]).split())
        problems = []
        if not audio.size or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-5:
            problems.append("empty or silent")
        elif seconds < words / 6 or seconds > max(10, words / 0.8):
            problems.append(f"implausible duration {seconds:.1f}s for {words} words")
        sf.write(lines_dir / f"{index + 1:02}-{line['speaker']}.wav", audio, line_rate, subtype="PCM_16")
        report_lines.append({"line": index + 1, "speaker": line["speaker"], "text": line["text"],
                             "audioSeconds": round(seconds, 2), "generationSeconds": round(time.perf_counter() - t0, 2),
                             "problems": problems})
        pieces.append((lines_dir / f"{index + 1:02}-{line['speaker']}.wav", line.get("pause_ms", 200)))
        print(f"[{engine}] line {index + 1}/{len(script['lines'])} {line['speaker']}: {seconds:.1f}s audio "
              f"in {report_lines[-1]['generationSeconds']:.1f}s", flush=True)

    if pieces:
        # Assemble at 48 kHz mono with the script's pauses, then loudness-normalize.
        inputs, filters = [], []
        for i, (path, pause) in enumerate(pieces):
            inputs += ["-i", str(path)]
            filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad=pad_dur={pause / 1000:.3f}[a{i}]")
        chain = "".join(f"[a{i}]" for i in range(len(pieces)))
        graph = ";".join(filters) + f";{chain}concat=n={len(pieces)}:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", graph,
                        "-map", "[out]", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "192k", str(out / "episode.mp3")],
                       check=True)

    total = time.perf_counter() - started
    audio_seconds = sum(l["audioSeconds"] for l in report_lines)
    generation = sum(l["generationSeconds"] for l in report_lines)
    report = {
        "engine": engine, "script": script["version"], "seed": seed, "cpuThreads": threads(), "cpuCount": os.cpu_count(),
        "engineInfo": info, "loadSeconds": round(loaded - started, 1), "totalSeconds": round(total, 1),
        "audioSeconds": round(audio_seconds, 1), "generationSeconds": round(generation, 1),
        "realtimeFactor": round(generation / audio_seconds, 2) if audio_seconds else None,
        "peakRssMb": peak_rss_mb(), "lines": report_lines, "failures": failures,
        "note": "realtimeFactor = generation time / audio time, excluding model load (lower is faster). "
                "Duration checks catch gross failures only; listen to judge omissions and delivery.",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("engine", "loadSeconds", "audioSeconds", "generationSeconds",
                                              "realtimeFactor", "peakRssMb")}), flush=True)
    if failures or any(l["problems"] for l in report_lines):
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    refs = sub.add_parser("refs")
    refs.add_argument("--out", type=Path, required=True)
    run = sub.add_parser("render")
    run.add_argument("--engine", choices=ENGINES, required=True)
    run.add_argument("--refs", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "refs":
        make_refs(args.out)
    else:
        render(args.engine, args.refs.resolve(), args.out)


if __name__ == "__main__":
    main()
