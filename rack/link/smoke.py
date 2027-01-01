"""Exercise packaged CLI against a disposable rack instance in RackCheck.exe."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[2] / "outputs" / "Duet Rack" / "Link" / "rack.py"
SOURCE = Path(os.environ["LOCALAPPDATA"]) / "Duet Lab" / "Rack"


def check(role, wave=False, chain=False):
    name = "Duet Rack FX" if role == "effect" else "Duet Rack Instrument"
    vst = next((HERE.parent / "build").glob(f"*_artefacts/Release/VST3/*.vst3/Contents/x86_64-win/{name}.vst3"))
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        folder = Path(folder)
        sandbox = folder / "Duet Lab" / "Rack"
        (sandbox / "imports").mkdir(parents=True)
        for path in ("catalog.xml", "imports/DX Keys.vstpreset"):
            shutil.copyfile(SOURCE / path, sandbox / path)
        temp_exe = shutil.copy2(HERE.parent / "tests/build/RackCheck.exe", folder)
        temp_vst = shutil.copy2(vst, folder)
        opts = dict(env={**os.environ, "LOCALAPPDATA": str(folder)}, encoding="utf-8",
                    errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        rid = ""
        seconds = 45 if wave else 20
        host = subprocess.Popen([temp_exe, temp_vst, "--listen", str(seconds)], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, **opts)
        try:
            for line in host.stdout:
                print(line.strip(), flush=True)
                ready = re.fullmatch(r"READY ([0-9a-fA-F]{32}) (\d+)", line.strip())
                if ready and int(ready[2]) == host.pid:
                    rid = ready[1]
                    break
            assert rid, "No unique ID reported by host"

            def cli(op, *args):
                p = subprocess.run([sys.executable, "-B", CLI, op, rid, *map(str, args), "--json"],
                                   **opts, capture_output=True, timeout=seconds)
                if p.returncode:
                    raise RuntimeError((op, args, p.returncode, p.stderr))
                result = json.loads(p.stdout)
                state = result.get("state", result)
                assert state["id"] == rid and state["pid"] == host.pid and state["linked"]
                print(name, state["revision"], op, *args,
                      "readback", [(p["id"], p["display"]) for p in result.get("readback", [])], flush=True)
                return state

            state = cli("show")
            assert state["role"] == role and len(state["slots"]) == 6
            assert cli("label", "Rack smoke", "--revision", state["revision"])["label"] == "Rack smoke"
            if role == "instrument":
                plugin = "UVI Player"
                cli("load", 1, plugin, "--expected", "empty")
                cli("import", 1, "DX Keys", "--expected", plugin)
                time.sleep(1.2)
                macros = cli("show", 1, "--filter", "Macro")["slots"][0]["parameters"]
                print("DX Keys macros:", macros[:4], flush=True)
                assert len(macros) >= 4
                param = "Macro_1"
            elif wave:
                plugin = "SSLComp Stereo"
                state = cli("load", 1, plugin, "--expected", "empty")
                params = state["slots"][0]["parameters"]
                print("Waves controls:", params[:10], flush=True)
                param = next(p["name"] for p in params if "thresh" in p["name"].casefold())
                if chain:
                    alt = "CLA-76 Stereo"
                    pair = cli("load", 2, alt, "--expected", "empty")["slots"][1]
                    print("CLA-76 controls:", pair["parameters"][:7], flush=True)
                    assert pair["name"] == alt
                    control = next(p for p in pair["parameters"] if p["name"].casefold() == "input")
                    second = cli("set", 2, f"{control['id']}=0.42", "--expected", alt)
                    assert second["slots"][0]["name"] == plugin
            else:
                plugin = "Focusrite Red 3 Compressor"
                cli("load", 1, plugin, "--expected", "empty")
                param = "Blend"
            guard = ["--expected", plugin]
            changes = [param + "=0.35"]
            if param == "Blend":
                changes.append("Threshold=0.50")
            adjusted = cli("set", 1, *changes, *guard)["slots"][0]
            target = next(p for p in adjusted["parameters"] if p["name"] == param)
            assert abs(target["value"] - .35) < .01
            mapped = cli("map", 1, param, *guard)["slots"][0]
            assert mapped["macro"] == target["id"]
            assert cli("bypass", 1, "on", *guard)["slots"][0]["bypass"]
            assert not cli("bypass", 1, "off", *guard)["slots"][0]["bypass"]
            saved = cli("save", "My Link Test")["slots"][0]
            observed = next(p for p in saved["parameters"] if p["id"] == target["id"])
            assert abs(observed["value"] - target["value"]) < 1e-4, observed
            assert not cli("remove", 1, *guard)["slots"][0]["name"]
            if chain:
                assert not cli("remove", 2, "--expected", alt)["slots"][1]["name"]
            restored = cli("recall", "My Link Test")["slots"][0]
            assert restored["name"] == plugin and restored["macro"] == target["id"]
            time.sleep(1.1)
            after = cli("show", 1)["slots"][0]
            value = next(p for p in after["parameters"] if p["id"] == target["id"])
            print("Restored", value, flush=True)
            assert abs(value["value"] - target["value"]) < .0001, (value, target)
            if chain:
                restored2 = cli("show", 2)["slots"][0]
                readback = next(p for p in restored2["parameters"] if p["id"] == control["id"])
                print("Restored CLA-76", readback, flush=True)
                assert abs(readback["value"] - .42) < .01, readback
            assert not cli("unmap", 1, *guard)["slots"][0]["macro"]
            print("PASS", role, plugin, flush=True)
        finally:
            try:
                tail, _ = host.communicate(timeout=seconds+10)
                print(tail, flush=True)
            except subprocess.TimeoutExpired:
                host.kill()
                host.communicate()
                raise
            if host.returncode != 0 and sys.exc_info()[0] is None:
                raise RuntimeError(f"Host exited abnormally, code {host.returncode}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("effect", "instrument"))
    parser.add_argument("--waves", action="store_true")
    parser.add_argument("--chain", action="store_true")
    args = parser.parse_args()
    check(args.role, args.waves or args.chain, args.chain)
