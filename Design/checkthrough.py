"""Probe the new resampling path with every real Rack return on two Synth versions."""

from __future__ import annotations

from pathlib import Path
import argparse
import tempfile
import numpy as np

import ThroughRack as tool
from deposit import DESK
from render import SR, PLUGIN, TEMP, QA, note, run, audio, read, save


def check(root: Path, package: Path, desk: Path, after=False):
    rows = read(desk / "Studio/Index.json")
    previous = read(QA / "freeze-check.json") if after else {}
    jobs = []
    names = {}
    for index, row in enumerate(rows):
        d = root / str(index)
        d.mkdir()
        source = desk / "Studio/Rack" / (row["name"] + ".wav")
        sr = tool.read_audio(source)
        key = row["pitch"]
        play = d / "Play.wav"
        x, _ = tool.safe_wav(play, sr, key)
        assert np.max(abs(tool.read_audio(play) - x)) < 1e-6
        both = tool.patches(play, x, key, row["name"], 144.0)
        if after:
            s = previous[row["name"]]
            tool.trim_levels(
                both,
                dict(
                    ShotKey=s["Shot"],
                    ShotLoad=s["Multi"],
                    FreezeKey=s["Freeze"],
                    FreezeHalf=s["Middle"],
                    FreezeWheel=s["Wheel"],
                    FreezeLoad=s["Stack"],
                ),
            )
        prefix = "n" + str(index)
        for mode, keys, cc in [
            ("Shot", [key], 0),
            ("Multi", [key, key + 5, key + 7, key + 12], 0),
            ("Freeze", [key], 0),
            ("Middle", [key], 64),
            ("Wheel", [key], 127),
            ("Stack", [key, key + 5, key + 7, key + 12], 0),
        ]:
            one = mode in ("Shot", "Multi")
            template = both["Shot" if one else "Freeze"]
            vel = 127 if len(keys) > 1 else 108
            playtime = len(sr) / SR + 0.04 if one else 1.42
            event = note(key, vel, playtime, 0.08 if one else 1.08, wheel=cc, keys=keys, block=256)
            jobs.append((prefix + mode, template, event))
        names[prefix] = row["name"]
    dirs = [
        run(jobs, root / n, n, plugin=plug, threads=3, chunk=48)
        for n, plug in [("wet07", PLUGIN), ("wet071", package)]
    ]
    stats = {}
    for code, _, event in jobs:
        a, b = [audio(folder / code) for folder in dirs]
        if not np.array_equal(a, b) or tool.peak(a) < 1.0e-6 or len(a[0]) != event["samples"]:
            raise ValueError(code)
        prefix = code.rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
        family = code[len(prefix) :]
        stats.setdefault(names[prefix], {})[family] = tool.db(tool.peak(a))
    if after and any(max(levels.values()) > -2.0 for levels in stats.values()):
        raise ValueError("Insufficient peak margin after adjustment")
    save(QA / ("freeze-trimmed.json" if after else "freeze-check.json"), stats)
    imbalance = sorted((s["Freeze"] - min(s["Middle"], s["Wheel"]), n) for n, s in stats.items())
    print(len(jobs), "matching renders per version. Post-trim", after, flush=True)
    print("Maximum wheel loss", imbalance[-5:], flush=True)
    for k in next(iter(stats.values())):
        values = [s[k] for s in stats.values()]
        print(
            k,
            "min/median/max",
            np.round(np.percentile(values, [0, 50, 100]), 2),
            "readjustments needed",
            sum(v > -2.0 for v in values),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", required=True, type=Path)
    parser.add_argument("--desk", type=Path, default=DESK)
    parser.add_argument("--after", action="store_true")
    args = parser.parse_args()
    TEMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP, prefix="wheelcheck-") as t:
        check(Path(t), args.plugin, args.desk, args.after)
