"""Run isolated black-box tests with no FL instance, editor, or audio device."""

import argparse
import concurrent.futures
import hashlib
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent
HOST = ROOT / "build" / "RackCheck.exe"
FX = "Duet Rack FX.vst3"
KEYS = "Duet Rack Instrument.vst3"
BUILDS = {
    FX: ROOT.parent / "build/RackFx_artefacts/Release/VST3" / FX,
    KEYS: ROOT.parent / "build/RackKeys_artefacts/Release/VST3" / KEYS,
}
SWEEP = {
    KEYS: ["Baervaag", "Addictive Keys", "UVI Player", "SyndtSphere"],
    FX: ["Focusrite Red 2 EQ", "Focusrite Red 3 Compressor", "FreeAMP", "Revolv",
         "Tape Chorus", "Tape Color", "Tape Delay", "Tape Flanger"],
}
# Red 2 and Baervaag are already covered by the two main suites. Values are
# normalized test inputs chosen for measurable level changes on the test source.
CONTROLS = [
    (FX, "SSLComp Stereo", "Makeup", "0.65"),
    (FX, "CLA-76 Stereo", "Output", "0.5"),
    (FX, "C4 Stereo", "Output Gain", "0.35"),
    (FX, "F6 Stereo", "Band 1 Gain", "0.67"),
    (FX, "L1 limiter Stereo", "Threshold", "0.82"),
    (FX, "SSLChannel Stereo", "LF Gain", "0.65"),
    (FX, "SSLEQ Stereo", "Gain", "0.67"),
    (FX, "SSLGChannel Stereo", "LF Gain", "0.65"),
    (FX, "Focusrite Red 3 Compressor", "Blend", "0.35"),
    (FX, "FreeAMP", "Drive", "0.25"),
    (FX, "Revolv", "Mix", "1"),
    (FX, "Tape Chorus", "Output Gain", "0.35"),
    (FX, "Tape Flanger", "Output Gain", "0.35"),
    (FX, "Tape Color", "Output Gain", "0.35"),
    (FX, "Tape Delay", "Mix", "1"),
    (KEYS, "Addictive Keys", "Ch1_Level", "0.5"),
    (KEYS, "UVI Player", "Macro_1", "0.2"),
    (KEYS, "SyndtSphere", "Volume", "0.3"),
]


def stage(src, target):
    # Only copy build artifacts into an isolated temporary location. A running
    # regression test must not hold a lock on the developer's next build.
    if src.is_dir():
        shutil.copytree(src, target)
        binary = target / "Contents/x86_64-win" / target.name
    else:
        shutil.copyfile(src, target)
        binary = target
    print(target.name, hashlib.sha256(binary.read_bytes()).hexdigest(), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sweep", action="store_true", help="Probe the twelve additional plug-ins")
    parser.add_argument("--full", action="store_true", help="Check audio and host recall for all twenty test plug-ins")
    parser.add_argument("--folder", type=pathlib.Path, help="Override the build tree with a VST3 folder")
    parser.add_argument("--waves", nargs="+", action="append", metavar="INPUT",
                        help="FX catalog name or full identifier, optionally followed by parameter and value")
    parser.add_argument("--instrument", nargs="+", action="append", metavar="INPUT",
                        help="Instrument catalog name or ID, optionally followed by parameter and value")
    parser.add_argument("--only", choices=["fx", "keys", "extra"], help="Restrict the default suite")
    args = parser.parse_args()
    if args.full and args.only:
        parser.error("--full requires both core suites")
    cases = []
    if args.only in (None, "fx"):
        cases.append((FX,))
    if args.only in (None, "keys"):
        cases.append((KEYS,))
    if args.full:
        cases.extend(CONTROLS)
    if args.sweep:
        for product, names in SWEEP.items():
            cases.extend((product, name) for name in names)
    for wave in args.waves or []:
        if len(wave) not in (1, 3):
            parser.error("--waves takes one or three arguments")
        cases.append((FX, *wave))
    for instrument in args.instrument or []:
        if len(instrument) not in (1, 3):
            parser.error("--instrument takes one or three arguments")
        cases.append((KEYS, *instrument))
    if not cases:
        parser.error("No test selected")
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
        folder = pathlib.Path(temp)
        stage(HOST, folder / HOST.name)
        for product in sorted({case[0] for case in cases}):
            stage(args.folder / product if args.folder else BUILDS[product], folder / product)

        def run(case):
            cmd = [folder / HOST.name, folder / case[0], *case[1:]]
            try:
                result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        timeout=180, encoding="utf-8", errors="replace")
                print(" ".join(case), result.stdout, f"Exit {result.returncode}", sep="\n", flush=True)
                return result.returncode == 0
            except subprocess.TimeoutExpired as exc:
                print("TIMEOUT", case, exc.stdout, flush=True)
                return False

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, cases))
    print(f"Passed {sum(results)} of {len(results)}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
