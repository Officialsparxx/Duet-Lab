"""Compare isolated legacy synth rebuilds to the actual 0.7.1 release inputs."""

import argparse
import hashlib
import json
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[2] / "Factory"


def same_file(original, rebuilt):
    def digest(path):
        with path.open("rb") as source:
            return hashlib.file_digest(source, "sha256").digest()

    if digest(original) != digest(rebuilt):
        raise ValueError(f"Content mismatch at {rebuilt}")


def check_recordings(bank, root, expected_count, rename=None):
    reference = FACTORY / "Audio" / bank
    count = 0
    for src in reference.rglob("*"):
        if src.is_file():
            same_file(src, root / (rename or src.relative_to(reference)))
            count += 1
    if count != expected_count:
        raise ValueError(f"Expected {expected_count} assets in {bank}, got {count}")
    print(f"{bank} matched {count} files byte for byte")


def program(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_room(root):
    kit = root / "kit"
    check_recordings("Smoke Room", kit, 530)
    originals = sorted((FACTORY / "Programs" / "Smoke Room").glob("Smoke Room - *.json"))
    if len(originals) != 8:
        raise ValueError("Incomplete Smoke Room program tree")
    for src in originals:
        expected = program(src)
        rebuilt = program(root / "design" / src.name.removeprefix("Smoke Room - "))
        for field in ("grainFile", "grainFileB", "sampleMap", "sampleMapB"):
            if field in rebuilt:
                local = Path(rebuilt[field]).resolve(strict=True)
                rebuilt[field] = "factory:Smoke Room/" + local.relative_to(kit.resolve()).as_posix()
        if rebuilt != expected:
            keys = [k for k in set(expected) | set(rebuilt) if expected.get(k) != rebuilt.get(k)]
            raise ValueError(f"Program mismatch at {src.name}, fields {sorted(keys)}")
    print("Verified 8 Smoke Room programs including controls, text and source mappings")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--silk", type=Path, help="BlackSilk model working directory")
    parser.add_argument("--room", type=Path, help="SmokeRoom model working directory")
    parser.add_argument("--cutlass", type=Path, help="Cutlass model working directory")
    args = parser.parse_args()
    if not (args.silk or args.room or args.cutlass):
        parser.error("Choose at least one folder to check")
    try:
        if args.silk:
            check_recordings("Black Silk", args.silk, 103)
        if args.cutlass:
            check_recordings("Cutlass", args.cutlass / "bench", 1, "Blade.wav")
        if args.room:
            check_room(args.room)
    except (ValueError, OSError, KeyError) as err:
        parser.exit(1, f"Rebuild check failed. {err}\n")


if __name__ == "__main__":
    main()
