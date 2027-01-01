"""Gate live settings on fresh recall and an independent VST3 host reopen."""

from pathlib import Path
import argparse
import os
import tempfile

from render import TEMP, digest, read
from stems import DRY, LOCAL, chain_title, chain_map, no_link, single
from reopen import SWEEP, MONDO, TAPE

OCTAVES = {"BleedThrough": 440.0, "Meltwater": 110.0}


def validated(tag, names):
    base = TEMP / "Ready" / tag
    old = base / (tag + ".duetrack")
    known = read(base / "check.json")
    if known["sha"] != digest(old) or set(names) != set(known["comparisons"]):
        raise ValueError("Missing original recall check " + tag)
    method = (
        "tuned"
        if tag in SWEEP + MONDO
        else "tape"
        if tag in TAPE
        else "aligned"
        if tag in OCTAVES
        else "as-saved"
    )
    test = TEMP / "Reopen" / method / tag
    corrected = test / old.name
    proof = read(test / "comparison.json")
    expected = OCTAVES.get(tag, 220.0)
    limit = 0 if tag in OCTAVES else 2.0
    if (
        proof["sha"] != digest(corrected)
        or proof["controls"]
        or len(proof["tones"]) != 2
        or any(abs(x - expected) > limit for x in proof["tones"])
    ):
        raise ValueError("Octave or control mismatch " + tag)
    if set(proof["results"]) != set(names):
        raise ValueError("Missing reopened notes " + tag)
    for name, x in proof["results"].items():
        for check in (x, x["manual"]):
            # A moving comb notch can cross a partial. For strongly modulated
            # returns, require an independent long-tone measurement and close
            # envelope and level matches before accepting a spectral outlier.
            motion_verified = False
            if (
                check is x
                and tag in MONDO
                and check["timbre"] < 0.90
                and check["shape"] >= 0.95
                and abs(check["level"]) < 0.5
            ):
                rates = read(TEMP / "Modulation" / tag / "rate.json")
                features = [f for f, a in rates["OriginalRecall"] if f > 0.5 and a >= 0.4]
                motion_verified = bool(features) and all(
                    any(abs(f - target) < 0.05 and a > 0.25 for f, a in rates[k])
                    for k in ("LinkedRecall", "LinkedHost")
                    for target in features
                )
            if (
                check["timbre"] < (0.80 if motion_verified else 0.90)
                or check["shape"] < 0.90
                or abs(check["level"]) > 1.5
            ):
                raise ValueError("Review " + name)
    allowed = {known["sha"]}
    if tag == "BleedThrough":
        previous = TEMP / "Reopen/aligned" / tag
        prior = read(previous / "comparison.json")
        if prior["sha"] == digest(previous / old.name) and prior["tones"] == [440.0, 440.0]:
            allowed.add(prior["sha"])
    return corrected, allowed


def inspect_target(f, old_sha, current):
    no_link(f)
    if not f.exists():
        return "new"
    if not f.is_file() or f.stat().st_nlink != 1:
        raise ValueError("Keep redirected destination " + str(f))
    actual = digest(f)
    if actual == current:
        return "verified"
    if actual not in old_sha:
        raise ValueError("Kept changed file " + str(f))
    return "upgrade"


def apply(f, src, old_sha, current, action):
    if action == "verified":
        return
    if action == "new":
        single(src, f, checksum=current)
    else:
        with tempfile.NamedTemporaryFile(dir=f.parent, suffix=".duet-new", delete=False) as file:
            tmp = Path(file.name)
            file.write(src.read_bytes())
        try:
            if digest(tmp) != current or inspect_target(f, old_sha, current) != "upgrade":
                raise ValueError("Concurrent edit at " + str(f))
            os.replace(tmp, f)
        finally:
            tmp.unlink(missing_ok=True)
    if inspect_target(f, old_sha, current) != "verified":
        raise ValueError("Failed write " + str(f))


def verify(apply_updates=False):
    tasks = []
    groups = chain_map()
    if len(groups) != 25:
        raise ValueError("Incomplete collection")
    for tag, names in groups.items():
        src, old_sha = validated(tag, names)
        current = digest(src)
        for directory in (DRY / "Chains", LOCAL):
            file = directory / (chain_title(tag) + ".duetrack")
            tasks.append((file, src, old_sha, current, inspect_target(file, old_sha, current)))
    for task in tasks:
        if task[-1] != "verified":
            print(task[-1], task[0])
            if apply_updates:
                apply(*task)
    if not apply_updates and any(t[-1] != "verified" for t in tasks):
        raise ValueError("Run with --apply to publish")
    print("Checked", len(tasks), "Rack presets on disk")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    verify(parser.parse_args().apply)
