"""Render a local WAV through Duet Rack FX and make editable Duet patches."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import wave
import warnings
import xml.etree.ElementTree as ET

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfiltfilt

from preset_file import preset

SR = 48_000
HERE = Path(__file__).resolve().parent
RACK = Path(os.environ["CommonProgramFiles"]) / "VST3/Duet Rack FX.vst3"
LIB = Path(os.environ["LOCALAPPDATA"]) / "Duet Lab/Rack"
CHAINS = LIB / "presets/effect"
HOST = HERE / "RackCheck.exe"
if not HOST.is_file():
    HOST = HERE.parent / "rack/tests/build/RackCheck.exe"
PRINT = HOST.with_name("DuetPrint.exe")
SYNTH = RACK.with_name("Duet Synth.vst3")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(f):
    with f.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def save(path, body):
    with path.open("x", encoding="utf8") as f:
        json.dump(body, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def regular(f):
    return f.is_file() and not f.is_symlink() and not getattr(f.lstat(), "st_file_attributes", 0) & 0x400


def catalog():
    root = ET.parse(LIB / "catalog.xml").getroot()
    require(root.tag == "CATALOG", "Unsupported Rack catalog")
    return [
        p
        for p in root.findall("PLUGIN")
        if p.get("isInstrument") == "0"
        and p.get("format") == "VST3"
        and not p.get("name", "").startswith("Duet Rack")
    ]


def named(name, entries):
    matches = [p for p in entries if name in (p.get("name"), p.get("identifier"))]
    require(matches, f"No match for {name} in the local Duet Rack effect list")
    require(len(matches) == 1, f"Multiple matches for {name}. Choose the full identifier.")
    return matches[0]


def recipe(args, entries):
    """Allow locally scanned effects only. Read a preset without editing it."""
    if args.recipe:
        effects = json.loads(args.recipe.read_text(encoding="utf-8-sig"))
        require(isinstance(effects, list), "The recipe must be an array")
        for fx in effects:
            require(
                isinstance(fx, dict) and set(fx) in ({"name"}, {"name", "controls"}),
                "Unexpected recipe fields",
            )
            require(isinstance(fx["name"], str), "Missing effect name")
            named(fx["name"], entries)
            controls = fx.get("controls", {})
            require(
                isinstance(controls, dict)
                and all(k and type(v) in (float, int) and 0 <= v <= 1 for k, v in controls.items()),
                "Use normalized values from 0 to 1",
            )
        source = None
    else:
        names = {f.stem.casefold(): f for f in CHAINS.glob("*.duetrack") if regular(f)}
        key = args.chain.casefold()
        source = names.get(key) or names.get("wildcards - " + key)
        require(source, "Missing chain. Use list to see available names.")
        require(8 < source.stat().st_size < 128 * 1024**2, "Invalid Rack file size")
        blob = source.read_bytes()
        require(
            blob[:4] == b"VC2!" and struct.unpack_from("<I", blob, 4)[0] == len(blob) - 9, "Invalid Rack file"
        )
        tree = ET.fromstring(blob[8:-1])
        require(tree.tag == "DUET_RACK" and tree.get("role") == "effect", "Expected an effect rack")
        effects = []
        for index, slot in enumerate(tree.findall("SLOT")):
            require(
                slot.get("n") == str(index) and slot.get("bypass") == "0", "Use consecutive, active slots"
            )
            item = named(slot.get("id"), entries)
            guard = slot.find("WAVES")
            if guard is not None:
                require(
                    guard.get("version") == item.get("version"),
                    "WaveShell version changed for " + item.get("name"),
                )
            effects.append({"name": item.get("identifier")})
    require(1 <= len(effects) <= 6, "Use one to six effects")
    return effects, source


def read_audio(path):
    require(regular(path) and path.suffix.lower() == ".wav", "Provide a regular, local WAV")
    require(path.stat().st_size < 128 * 1024**2, "Use a WAV smaller than 128 MiB")
    # scipy skips ancillary metadata on sampler WAVs. Retain warnings
    # about malformed or truncated sample data.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"Chunk \(non-data\) not understood, skipping it\.",
            category=wavfile.WavFileWarning,
        )
        rate, x = wavfile.read(path)
    require(8_000 <= rate <= 192_000 and 64 <= len(x) <= rate * 60, "Use a WAV up to 60 s, 8 to 192 kHz")
    if x.ndim == 1:
        x = x[:, None]
    require(x.ndim == 2 and 1 <= x.shape[1] <= 2, "Expected a mono or stereo WAV")
    if x.dtype.kind == "i":
        x = x.astype("d") / float(2 ** (x.dtype.itemsize * 8 - 1))
    elif x.dtype == np.uint8:
        x = (x.astype("d") - 128.0) / 128.0
    else:
        require(x.dtype.kind == "f", "Unsupported format")
        x = x.astype("d")
    require(np.isfinite(x).all() and 1e-7 < peak(x) < 32.0, "Bad level or invalid samples")
    if rate != SR:
        g = math.gcd(rate, SR)
        x = resample_poly(x, SR // g, rate // g, axis=0)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x


def peak(x):
    return float(np.max(np.abs(x)))


def db(v):
    return round(20 * math.log10(max(1.0e-12, v)), 4)


def invoke_host(job, source, fx, items):
    require(
        regular(HOST) and regular(RACK), "RackCheck.exe and an installed flat Duet Rack FX.vst3 are required"
    )
    rack = job / "Duet Lab/Rack"
    presets = rack / "presets/effect"
    presets.mkdir(parents=True)
    shutil.copyfile(LIB / "catalog.xml", rack / "catalog.xml")
    if source:
        shutil.copyfile(source, presets / "Input.duetrack")
    ticket = job / "job.json"
    save(ticket, dict(passes=[dict(id="Result", fx=fx, recall="Input" if source else "", files=items)]))
    env = dict(os.environ, LOCALAPPDATA=str(job))
    p = subprocess.run(
        [str(HOST), str(RACK), "--print", str(ticket)],
        env=env,
        capture_output=True,
        timeout=420,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    require(p.returncode == 0, (p.stdout + p.stderr).decode("utf8", "replace")[-700:])
    return json.loads((job / "Result.json").read_text(encoding="utf-8-sig"))


def inspect_effect(args):
    item = named(args.effect, catalog())
    with tempfile.TemporaryDirectory(prefix="duet-inspect-") as temp:
        fx = [{"name": item.get("identifier")}]
        status = invoke_host(Path(temp).resolve(), None, fx, [])
        slot = status["slots"][0]
        require(slot["uid"] == fx[0]["name"], "Unexpected effect")
        print(slot["name"], item.get("version"), "| samples of latency", status["compensatedSamples"])
        print("Parameter ID  Normalized    Control and displayed value")
        for p in slot.get("parameters", []):
            if args.filter.casefold() in p["name"].casefold():
                print(f"{p['id']:<13}  {p['value']:>8.5f}     {p['name']}    {p['display']}")


def process(job, source, fx, x, bpm, tail):
    pad = round(0.31 * SR)
    frames = np.pad(x, ((pad, round(tail * SR)), (0, 0)))
    np.ascontiguousarray(frames.T, dtype="<f4").tofile(job / "signal.dry")
    report = invoke_host(job, source, fx, [dict(id="signal", bpm=bpm)])
    y = np.fromfile(job / "signal.wet", dtype="<f4")
    require(y.size == frames.size, "Incorrect print length")
    y = y.reshape(2, -1).T[pad:].copy()
    require(np.isfinite(y).all() and 1e-7 < peak(y) < 32, "Empty or invalid effect return")
    return y, report


def blend(dry, wet, amount, mono_hz):
    """Linear parallel gain and an optional zero-phase high-pass on Side only."""
    out = wet.astype("d") * amount
    if amount < 1.0:
        out[: len(dry)] += dry * (1.0 - amount)
    if mono_hz:
        side = (out[:, 0] - out[:, 1]) * 0.5
        mid = (out[:, 0] + out[:, 1]) * 0.5
        sos = butter(4, mono_hz, btype="highpass", fs=SR, output="sos")
        side = sosfiltfilt(sos, side, padlen=min(len(side) - 2, round(SR * 0.1)))
        out = np.column_stack([mid + side, mid - side])
    require(np.isfinite(out).all() and peak(out) > 1e-7, "Blend is silent. Check stereo phase and wet gain.")
    return out


def safe_wav(path, data, root):
    # Leave 3 dB of peak headroom. Preserve relative gain in the float master.
    x = data.astype("d")
    fall = min(len(x) // 4, round(0.012 * SR))
    x[-fall:] *= np.cos(np.linspace(0, np.pi / 2, fall))[:, None] ** 2
    gain = 10 ** (-3 / 20) / peak(x)
    x *= gain
    pcm = np.rint(x * 8388608.0).astype("<i4")
    three = pcm.view("u1").reshape(-1, 4)[:, :3].tobytes()
    smpl = struct.pack("<9I", 0, 0, round(1e9 / SR), root, 0, 0, 0, 0, 0)
    fmt = struct.pack("<HHIIHH", 1, 2, SR, SR * 6, 6, 24)

    def chunk(tag, content):
        return tag + struct.pack("<I", len(content)) + content

    body = b"WAVE" + chunk(b"fmt ", fmt) + chunk(b"smpl", smpl) + chunk(b"data", three)
    with path.open("xb") as f:
        f.write(chunk(b"RIFF", body))
    with wave.open(str(path), "rb") as f:
        require(
            f.getnchannels() == 2
            and f.getsampwidth() == 3
            and f.getframerate() == SR
            and f.readframes(len(data)) == three,
            "WAV readback failed",
        )
    return x, db(gain)


def region(x):
    """Find an audible sweep without dragging a short sound into a silent tail."""
    step = SR // 1000
    bins = len(x) // step
    power = (x[: bins * step].reshape(bins, step, 2) ** 2).mean(axis=(1, 2))
    useful = np.flatnonzero(power >= 0.025 * power.max())
    width = min(int(np.clip(0.38 * (useful[-1] - useful[0] + 1), 52, 211)), bins // 2)
    u = np.linspace(0.0, 1.0, width)
    # Match the square of Cloud.h's amplitude window, in 1 ms bins.
    weights = (8 * (u * (1 - u)) ** 2) ** 2
    energy = np.correlate(power, weights, "valid")
    center = int(energy.argmax())
    left = right = center
    floor = energy.max() * 0.31
    while left and energy[left - 1] > floor:
        left -= 1
    while right + 1 < len(energy) and energy[right + 1] > floor:
        right += 1
    other = right if right - center >= center - left else left
    span = np.clip((other - center) / bins, -0.47, 0.47)
    return width, round(center / bins, 6), round(float(span), 6)


def patches(path, x, key, title, bpm):
    """Two editable starting points made from the processed signal."""
    name = title[:48]
    shot = dict(
        duet=1,
        kind="synth",
        name="Rack shot / " + name,
        description=f"Play MIDI {key} for the recorded speed. Adjust Body, Punch, Tail and Width.",
        oneShotFile=str(path),
        values=dict(tempo=bpm, osOn=1, osSample=50, osTune=60 - key, role=2, output=-9),
    )
    ms, start, motion = region(x)
    v = dict(
        tempo=bpm,
        role=3,
        levelA=0,
        levelB=0,
        sub=0,
        panA=0,
        panB=0,
        phase=1,
        drift=0,
        amt1=0,
        amt2=0,
        amt3=0,
        edge=0.4,
        depth=0.3,
        res=0.077,
        envAmt=0.55,
        attack=17,
        decay=884,
        sustain=0.78,
        release=523,
        cutoff=9600,
        grClip=8,
        grMode=2,
        grRoot=key,
        grLevel=0.91,
        grStart=start,
        grSize=ms,
        grSpray=0.064,
        grSpread=0.65,
        grDrift=3.5,
        mx1src=3,
        mx1dst=41,
        mx1amt=motion,
        mx2src=2,
        mx2dst=1,
        mx2amt=0.18,
        mx3src=3,
        mx3dst=1,
        mx3amt=-0.21,
        output=4,
    )
    cloud = dict(
        duet=1,
        kind="synth",
        name="Rack freeze / " + name,
        description="Hold a key and use the mod wheel to scrub the return. Velocity opens the filter.",
        grainFile=str(path),
        values=v,
    )
    return {"Shot": shot, "Freeze": cloud}


def audition(folder, stage, designs, key, bpm, wave_seconds):
    jobs = []
    for label, p in designs.items():
        temp_state = dict(p)
        temp_state["oneShotFile" if label == "Shot" else "grainFile"] = str(stage / "Play.wav")
        path = folder / (label + ".vstpreset")
        path.write_bytes(preset(temp_state))
        for test, wheel in (
            [("Key", 0), ("Load", 0)]
            if label == "Shot"
            else [("Key", 0), ("Half", 64), ("Wheel", 127), ("Load", 0)]
        ):
            whole = test == "Load"
            notes = [key, key + 5, key + 7, key + 12] if whole else [key]
            dur = wave_seconds + 0.12 if label == "Shot" else 2.5
            held = round(SR * (dur - 0.08 if label == "Shot" else 1.42))
            events = [[0, 176, 1, wheel]]
            events.extend([0, 144, k, 127 if whole else 108] for k in notes)
            events.extend([held, 128, k, 0] for k in notes)
            jobs.append(
                dict(
                    id=label + test,
                    rate=SR,
                    block=256,
                    tempo=bpm,
                    ppq=0.0,
                    samples=round(dur * SR),
                    preset=str(path),
                    events=events,
                )
            )
    ticket = folder / "notes.json"
    save(ticket, dict(jobs=jobs, output=str(folder), plugin=str(SYNTH)))
    proc = subprocess.run(
        [str(PRINT), str(ticket)],
        env=dict(os.environ, LOCALAPPDATA=str(folder)),
        capture_output=True,
        timeout=180,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    require(proc.returncode == 0, (proc.stdout + proc.stderr).decode("utf8", "replace")[-500:])
    signals = {}
    for event in jobs:
        name = event["id"]
        y = np.fromfile(folder / (name + ".f32"), "<f4")
        require(
            len(y) == event["samples"] * 2 and np.isfinite(y).all() and peak(y) > 1.0e-6,
            "Silent or invalid preview in " + name + ". Try a shorter tail or use --wav-only.",
        )
        signals[name] = y.reshape(2, -1).T
    return signals


def trim_levels(designs, peaks):
    changes = {}
    for label, p in designs.items():
        v = p["values"]
        high = max(level for name, level in peaks.items() if name.startswith(label))
        if high > -2.0:
            changes[label] = max(-36.0, round(v["output"] - high - 3.0, 1))
        elif label == "Freeze" and peaks["FreezeKey"] < -14 and v["output"] < 6 and high < -5.0:
            changes[label] = min(6.0, round(v["output"] - high - 3, 1))
    for label, level in changes.items():
        designs[label]["values"]["output"] = level
    return changes


def verify_patches(stage, designs, key, bpm, temp, wave_seconds):
    """Play the actual VST3 before publishing. A bad print leaves no output."""
    require(
        regular(PRINT) and regular(SYNTH),
        "DuetPrint.exe and Duet Synth are required. Use --wav-only for audio.",
    )
    for attempt in range(3):
        folder = temp / ("pass" + str(attempt))
        folder.mkdir()
        signals = audition(folder, stage, designs, key, bpm, wave_seconds)
        peaks = {n: db(peak(y)) for n, y in signals.items()}
        if not trim_levels(designs, peaks):
            for label in ("FreezeKey", "FreezeWheel"):
                # Preserve relative wheel level in both listening files.
                pcm = np.rint(signals[label].astype("d") * 32767.0).astype("<i2")
                wavfile.write(stage / (label + ".wav"), SR, pcm)
            return peaks
    raise ValueError("High level in stress test. Choose a different root or use --wav-only.")


def render(args):
    require(
        40 <= args.bpm <= 240 and 0.05 <= args.tail <= 15 and -60 <= args.gain <= 18,
        "Invalid BPM, tail or gain",
    )
    require(36 <= args.root <= 84, "One Shot maps MIDI roots 36 to 84")
    require(0 <= args.wet <= 1, "Wet gain must be in the range 0 to 1")
    require(
        args.mono_below == 0 or 30 <= args.mono_below <= 350, "Use a side cutoff of 30–350 Hz, or 0 for off"
    )
    require(not os.path.lexists(args.output), "Choose a new, empty destination name")
    dest = args.output.absolute()
    require(
        dest.parent.is_dir() and dest.parent.resolve() == dest.parent,
        "Choose an existing, regular parent directory",
    )
    entries = catalog()
    effects, source = recipe(args, entries)
    src = args.input
    before = sha(src) if regular(src) else ""
    data = read_audio(src) * 10 ** (args.gain / 20)
    require(peak(data) <= 8, "Reduce input gain before sending to the chain")
    require(len(data) + round(args.tail * SR) >= 4800, "Leave at least 100 ms for the complete sound")
    require(
        args.wav_only or len(data) + round(args.tail * SR) <= SR * 12,
        "Duet imports up to 12 seconds including the tail. Reduce --tail or select --wav-only.",
    )
    print("Rendering", src.name, "through", len(effects), "effect(s)", flush=True)
    with tempfile.TemporaryDirectory(prefix="duet-print-") as temp:
        job = Path(temp).resolve()
        y, status = process(job, source, effects, data, args.bpm, args.tail)
        require(before == sha(src), "Source changed during render")
        copied = job / "Duet Lab/Rack/presets/effect/Input.duetrack"
        if source:
            require(sha(source) == sha(copied), "Rack preset changed during render")
        slots = []
        for fx, slot in zip(effects, status["slots"][: len(effects)], strict=True):
            require(
                fx["name"] in (slot["name"], slot["uid"]) and not slot.get("bypass", False), "Effect mismatch"
            )
            params = [
                {k: p[k] for k in ("id", "name", "value", "display")} for p in slot.get("parameters", [])
            ]
            for key, value in fx.get("controls", {}).items():
                values = [
                    p["value"] for p in params if p["id"] == key or p["name"].casefold() == key.casefold()
                ]
                require(
                    len(values) == 1 and abs(values[0] - value) < 0.001,
                    "Control did not settle at the requested value. Check " + key,
                )
            item = named(slot["uid"], entries)
            slots.append(
                dict(name=slot["name"], identifier=slot["uid"], version=item.get("version"), readouts=params)
            )
        conditional = {"chain": source.stem, "chain_sha256": sha(source)} if source else {"recipe": effects}
        length = len(y) / SR
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix="prepare-") as tempout:
            stage = Path(tempout) / "print"
            stage.mkdir()
            master = stage / "Return float.wav"
            wavfile.write(master, SR, y.astype("<f4"))
            sr, restored = wavfile.read(master)
            require(sr == SR and np.array_equal(restored, y), "Float master readback failed")
            mix = blend(data, y, args.wet, args.mono_below)
            processed, trim = safe_wav(stage / "Play.wav", mix, args.root)
            trials = {}
            if not args.wav_only:
                designs = patches(dest / "Play.wav", processed, args.root, src.stem, args.bpm)
                trials = verify_patches(stage, designs, args.root, args.bpm, job, length)
                for label, p in designs.items():
                    save(stage / (label + ".json"), p)
                    (stage / (label + ".vstpreset")).write_bytes(preset(p))
            report = dict(
                input=src.name,
                input_sha256=before,
                input_gain_db=args.gain,
                wet_fraction=args.wet,
                side_highpass_hz=args.mono_below,
                tempo_bpm=args.bpm,
                sample_rate=SR,
                seconds=length,
                tail_seconds=args.tail,
                original_key=args.root,
                rack_sha256=sha(RACK),
                compensated_samples=status["compensatedSamples"],
                float_peak_dbfs=db(peak(y)),
                play_trim_db=trim,
                preview_peaks_dbfs=trials,
                slots=slots,
                **conditional,
            )
            save(stage / "Receipt.json", report)
            # Windows directory rename refuses a destination that appeared during printing.
            os.rename(stage, dest)
    print(f"Verified {length:.2f} s at {SR} Hz. Return {db(peak(y))} dBFS. Play.wav peaks at -3 dBFS.")
    if db(peak(y[-min(len(y), 480) :])) > -48:
        print("There is still energy at the end. Try a longer --tail if the release sounds cut.")
    print("Output", dest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    show = sub.add_parser("list", help="Show available local Rack FX chains")
    show.add_argument(
        "--effects", action="store_true", help="Show individual scanned effects and identifiers"
    )
    show.add_argument("--filter", default="")
    info = sub.add_parser("inspect", help="Read controls from one fresh local effect in a private Rack")
    info.add_argument("effect", help="Exact name or identifier as shown by list --effects")
    info.add_argument("--filter", default="", help="Limit results to matching control names")
    proc = sub.add_parser("print", help="Record one dry input through a preset or a new effect recipe")
    proc.add_argument("input", type=Path)
    proc.add_argument("output", type=Path, help="New folder to create")
    mode = proc.add_mutually_exclusive_group(required=True)
    mode.add_argument("--chain", help="Local FX preset name. The Wildcards prefix is optional.")
    mode.add_argument(
        "--recipe", type=Path, help="List of 1 to 6 named local effects and normalized control edits"
    )
    proc.add_argument("--gain", type=float, default=0.0, help="Pre-FX gain in dB")
    proc.add_argument("--wet", type=float, default=1.0, help="Wet proportion in Play.wav and Duet, 0 to 1")
    proc.add_argument(
        "--mono-below", type=int, default=0, help="Filter low Side energy below 30–350 Hz, 0 for off"
    )
    proc.add_argument("--bpm", type=float, default=144.0)
    proc.add_argument("--tail", type=float, default=2.0, help="Additional tail time, 0.05 to 15 seconds")
    proc.add_argument(
        "--root", type=int, default=60, help="MIDI key that plays the sound at the recorded speed"
    )
    proc.add_argument("--wav-only", action="store_true", help="Allow longer prints without Duet patches")
    args = parser.parse_args(argv)
    try:
        if args.action == "list":
            if args.effects:
                names = [
                    p.get("manufacturer", "") + " | " + p.get("name", "") + " | " + p.get("identifier", "")
                    for p in catalog()
                ]
            else:
                names = [f.stem for f in CHAINS.glob("*.duetrack") if regular(f)]
            for name in sorted(names, key=str.casefold):
                if args.filter.casefold() in name.casefold():
                    print(name)
        elif args.action == "inspect":
            inspect_effect(args)
        else:
            render(args)
    except (ValueError, KeyError, ET.ParseError, OSError, subprocess.SubprocessError) as err:
        parser.exit(1, f"Through Rack failed. {err}\n")


if __name__ == "__main__":
    main()
