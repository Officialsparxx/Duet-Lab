"""Recreate loose sample paths for projects saved on 0.7.0.

This recovery tool is independent of both the sound design lab and the DAW.
Use the same absolute audio root the original project used. A factory install
of 0.7.1 needs neither tree. Only missing files are created, never replaced.
"""

from pathlib import Path
import argparse
import json
import os
import tempfile
from Pack import SOURCE, FIELDS, catalog, sha, read, require


def guard(path):
    for folder in (path, *path.parents):
        reparse = folder.exists() and getattr(folder.stat(), "st_file_attributes", 0) & 0x400
        if folder.is_symlink() or reparse:
            raise ValueError(f"Redirected destination {folder}")


def restore(audio, user, apply=False, check=False):
    require(audio.is_absolute() and user.is_absolute(), "Use two absolute paths")
    guard(audio)
    guard(user)
    audio = audio.resolve()
    user = user.resolve()
    for x, y in [(audio, user), (audio, SOURCE), (user, SOURCE)]:
        require(
            not x.is_relative_to(y) and not y.is_relative_to(x), "Use separate directories outside Factory"
        )
    _, refs = catalog()
    todo = []
    for rel, src in sorted(refs.items()):
        f = audio / rel
        guard(f)
        if not f.exists():
            todo.append((f, src))
        else:
            require(f.is_file() and sha(f) == sha(src), f"Unrecognized sample or map. Kept {f}")
    programs = SOURCE / "Programs"
    n = 0
    for src in sorted(programs.rglob("*.json")):
        f = user / src.relative_to(programs)
        guard(f)
        p = read(src)
        for field in FIELDS:
            if field in p:
                key = p[field][8:]
                require(key in refs, key)
                p[field] = str(audio / key)
        if f.exists():
            require(f.is_file() and read(f) == p, f"Changed preset. Kept {f}")
        else:
            body = (json.dumps(p, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            todo.append((f, body))
        n += 1
    print(f"Checked {len(refs)} audio/map files and {n} presets. Missing files: {len(todo)}.", flush=True)
    if check and todo:
        raise FileNotFoundError(todo[0][0])
    if not apply:
        if todo:
            print("Dry run. Supply --apply to restore the missing entries.")
        return
    for dest, content in todo:
        dest.parent.mkdir(exist_ok=True, parents=True)
        guard(dest)
        with tempfile.NamedTemporaryFile(dir=dest.parent, suffix=".restoring", delete=False) as tmp:
            tmpfile = Path(tmp.name)
            try:
                tmp.write(content if isinstance(content, bytes) else content.read_bytes())
            except BaseException:
                tmp.close()
                tmpfile.unlink(missing_ok=True)
                raise
        try:
            if isinstance(content, bytes):
                require(tmpfile.read_bytes() == content, tmpfile)
            else:
                require(sha(tmpfile) == sha(content), tmpfile)
            # A hard link cannot replace an existing file. The temporary file and
            # the destination are in the same directory on the same NTFS volume.
            os.link(tmpfile, dest)
        finally:
            tmpfile.unlink(missing_ok=True)
    print("Restored", len(todo), "files. Existing files retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--user", type=Path, required=True, help="Directory for Duet Lab/Synth")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true")
    action.add_argument("--check", action="store_true")
    restore(**vars(parser.parse_args()))
