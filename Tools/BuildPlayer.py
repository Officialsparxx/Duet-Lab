"""Rebuild the offline Wildcards player from a previously extracted player.

Run python Tools/BuildPlayer.py path/to/Wildcards path/to/Wildcards-Player.zip.
Only the reviewed manifest and preview files are read from the previous edition.
The page templates, license and notices come from the source checkout.
"""

import argparse
import hashlib
import json
import re
import tempfile
import zipfile
from pathlib import Path


PAGE = "Play Wildcards.html"
NOTICES = ("LICENSE", "Notices/SOURCES.md", "Notices/CC0-1.0.txt")

# Pin the 0.7.1 listening edition, including the executable preview wrappers.
# The first digest covers compact UTF-8 JSON without the WAV download fields.
# The second covers each ASCII ID and binary SHA-256 of its JS file, in ID order.
MANIFEST_SHA = "f47cddcd92ad5f2fa4cd3ef69b7a3dd76bab6b404052afe1ff8cef5482285b92"
PREVIEWS_SHA = "198000373e197d8c3d62bcae036d7f8f83d865a428d94000024a3e0f96031fdd"

README = """# Duet Lab · Wildcards

Extract the entire ZIP. Open **Play Wildcards.html** in Chrome or Edge and
keep **Data** beside it. You can listen offline without installing a plug-in.

Start with the 36 Picks or browse all 987 sounds. Choose **Low Tide** and
compare Raw, Rack and Duet to hear how the room tail becomes part of the
instrument. Try **Slushy** with Wheel up and **Wrist Action** with 4 hits.
The 5,157 previews include 4,959 synth takes and 99 pairs of Rack inputs
and returns. These are recordings. To play the sounds yourself, use the
Wildcards collection in Duet Synth.

Space plays or stops. The arrow keys move between sounds. P pins a take,
A and B compare it with another, and F stars a favorite. Save stars exports
a list you can import later. Press ? for the full guide.

## Source and permission

[Duet Lab source and build instructions](https://github.com/Officialsparxx/Duet-Lab)

The player and original Duet Lab material are licensed under the GNU Affero
General Public License version 3 (see LICENSE). As an additional permission,
you may use the original sounds in commercial and noncommercial music,
royalty-free. You do not need a separate license, attribution, source
disclosure or any particular license for your music. This permission covers
your music. Distribution of the player or sound library itself remains
subject to the applicable licenses. See Notices/SOURCES.md and
Notices/CC0-1.0.txt for the CC0 recording credits and terms.
"""


def load_catalogue(source: Path) -> tuple[str, list[str]]:
    page = (source / PAGE).read_text(encoding="utf-8")
    match = re.search(r'<script id="manifest" type="application/json">(.*?)</script>', page, re.S)
    if not match:
        raise ValueError("Missing Wildcards manifest")
    data = json.loads(match[1])
    for item in data["bank"]:
        item.pop("root", None)
        item.pop("wav", None)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if hashlib.sha256(payload.encode()).hexdigest() != MANIFEST_SHA:
        raise ValueError("Unrecognized Wildcards manifest. Review this edition first.")
    ids = sorted(item["id"] for item in data["bank"] + data["studio"])
    return payload.replace("<", r"\u003c"), ids


def replace_once(text: str, pattern: str, replacement: str = "") -> str:
    result, matches = re.subn(pattern, lambda _: replacement, text, flags=re.M)
    if matches != 1:
        raise ValueError(f"Player template changed at {pattern!r}")
    return result


def make_page(templates: Path, payload: str) -> str:
    html = (templates / "index.html").read_text(encoding="utf-8")
    js = (templates / "desk.js").read_text(encoding="utf-8")
    css = (templates / "desk.css").read_text(encoding="utf-8")

    # Remove the local session's file links and their JavaScript, keeping
    # the star list export (it writes its own text file in the browser).
    for name in ("preset", "root", "wav"):
        html = replace_once(html, rf'^ +<a id="{name}" .*</a>\n')
    js = replace_once(js, r"^function saveLink\(.*\n")
    js = replace_once(js, r"^ +el\('preset'\)\.hidden=.*\n")
    js = replace_once(js, r"^  if\(!chosen\.isRack\)saveLink\([\s\S]*?(?=^  if\(studio\)\{)")
    js = js.replace("Duet Rack FX → Recall → ", "Duet Rack FX → ")
    js = js.replace("Duet Synth → My presets → ", "Duet Synth → Library → ")

    guide = {
        "In FL": "In Duet Synth, choose Library and filter by Wildcards or Wildcards picks. Copy a sound name here to find it in the instrument.",
        "Rack": "Compare Raw with the Rack return. Select Duet to hear the finished preset. It may use another pitch, a second layer or a different envelope.",
        "Files": "Keep Data beside this page. Previews load from that folder as you listen.",
        "Stars": "Stars are stored in this browser when available. Use Save stars to keep a copy and Import to restore it.",
    }
    for title, body in guide.items():
        html = replace_once(html, rf"<p><b>{title}</b>.*?</p>", f"<p><b>{title}</b> · {body}</p>")
    html = replace_once(html, r"<noscript>.*</noscript>", "<noscript>Enable JavaScript to play the previews.</noscript>")
    for marker, contents in (("DESK_STYLE", css), ("DESK_APP", js), ("MANIFEST", payload)):
        html = replace_once(html, re.escape(f"/*{marker}*/"), contents)
    return html


def build(source: Path, output: Path, repo: Path) -> None:
    payload, ids = load_catalogue(source)
    page = make_page(repo / "Design/Player", payload)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        archive = Path(tmp) / "Wildcards-Player.zip"
        with zipfile.ZipFile(archive, "w") as z:
            def write(name: str, contents: bytes) -> None:
                entry = zipfile.ZipInfo(f"Wildcards/{name}")
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, contents, compress_type=zipfile.ZIP_DEFLATED, compresslevel=1)

            write("README.md", README.encode())
            write(PAGE, page.encode())
            for name in NOTICES:
                write(name, (repo / name).read_text(encoding="utf-8").encode())
            digest = hashlib.sha256()
            for ident in ids:
                name = f"Data/{ident}.js"
                data = (source / name).read_bytes()
                digest.update(ident.encode("ascii") + hashlib.sha256(data).digest())
                write(name, data)
            if digest.hexdigest() != PREVIEWS_SHA:
                raise ValueError("Wildcards preview files have changed. Review them before packaging.")
        with zipfile.ZipFile(archive) as z:
            bad = z.testzip()
            if bad:
                raise ValueError(f"ZIP integrity check failed on {bad}")
        archive.replace(output)
    with output.open("rb") as stream:
        print(hashlib.file_digest(stream, "sha256").hexdigest(), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Extracted Wildcards folder containing Data")
    parser.add_argument("output", type=Path, help="New .zip file")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    if args.output.suffix.lower() != ".zip" or args.output.exists():
        parser.error("Choose an unused .zip output path")
    build(args.source, args.output, args.repo)
