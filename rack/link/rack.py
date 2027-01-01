"""Command line control for local, opted-in Duet Rack instances. Python 3.12."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import secrets
import sys
import time
import xml.etree.ElementTree as ET

ROLES = ("effect", "instrument")
FRESH_SECONDS = 5
SLOT_OPS = ("load", "remove", "bypass", "set", "map", "unmap", "import")


class RackError(Exception):
    """A command is unsafe, incomplete or rejected by the host."""


def require(ok, message):
    if not ok:
        raise RackError(message)


def parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="return machine-readable output")
    root = argparse.ArgumentParser(description=__doc__, parents=[common], allow_abbrev=False)
    subs = root.add_subparsers(dest="op", required=True)

    def command(name, description):
        return subs.add_parser(name, help=description, description=description,
                               parents=[common], allow_abbrev=False)

    for op in ("catalog", "presets"):
        cmd = command(op, f"search the local {op}")
        cmd.add_argument("query", nargs="?", default="")
        cmd.add_argument("--role", choices=ROLES)
    command("imports", "list trusted local VST3 presets")

    command("list", "list fresh rack instances and link status")
    show = command("show", "show a rack or inspect the parameters in one slot")
    show.add_argument("rack", help="rack ID or unique prefix of at least four characters")
    show.add_argument("slot", type=int, nargs="?")
    show.add_argument("--filter", help="filter parameter names and IDs in the selected slot")

    for op, description in (
        ("load", "load a catalog plug-in into a slot"),
        ("remove", "remove the expected plug-in"),
        ("bypass", "switch slot bypass on or off"),
        ("set", "set one or more normalized plug-in parameters"),
        ("map", "assign a plug-in parameter to this slot's DAW macro"),
        ("unmap", "clear the slot macro assignment"),
        ("import", "apply a trusted VST3 preset to a loaded plug-in"),
        ("label", "label the current rack"),
        ("save", "save a new chain preset for this rack role"),
        ("recall", "load a chain preset for this rack role"),
    ):
        cmd = command(op, description)
        cmd.add_argument("rack", help="rack ID or unique prefix of at least four characters")
        cmd.add_argument("--revision", help="reject changes if this revision has moved")
        cmd.add_argument("--dry-run", action="store_true", help="validate and preview without sending")
        timeout = 120 if op in ("load", "recall", "import") else 25
        cmd.add_argument("--timeout", type=float, default=timeout,
                         help=f"seconds to wait for ACK (default {timeout})")
        if op in SLOT_OPS:
            cmd.add_argument("slot", type=int, help="one-based rack slot")
            cmd.add_argument("--expected", required=(op in ("remove", "import")),
                             help="current plug-in name or identifier, required for replacement/removal")
        if op == "set":
            cmd.add_argument("assignments", metavar="PARAM=VALUE", nargs="+",
                             help="exact name or ID with normalized value from 0 to 1")
        elif op == "map":
            cmd.add_argument("parameter", help="exact parameter name or ID")
        elif op == "load":
            cmd.add_argument("plugin", help="exact catalog name or full VST3 identifier")
        elif op == "bypass":
            cmd.add_argument("mode", choices=("on", "off"))
        elif op == "label":
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("text", nargs="?")
            group.add_argument("--clear", action="store_true")
        elif op in ("save", "recall", "import"):
            cmd.add_argument("preset")
            if op == "recall":
                cmd.add_argument("--replace", action="store_true",
                                 help="allow a saved chain to replace occupied slots")
    return root


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def catalog(home):
    path = home / "catalog.xml"
    if not path.is_file():
        path = Path(__file__).resolve().parent.parent / "catalog" / "catalog.xml"
    require(path.is_file(), "No catalog.xml. Run the Duet Rack catalog scanner first.")
    root = ET.parse(path).getroot()
    require(root.tag == "CATALOG", "Invalid rack catalog root.")
    for entry in root.findall("PLUGIN"):
        uid = entry.get("identifier")
        require(uid and entry.get("name"), "Catalog lacks exact identifiers. Rebuild the catalog.")
        yield {"name": entry.get("name"), "uid": uid,
               "role": "instrument" if entry.get("isInstrument") in ("1", "true") else "effect",
               "manufacturer": entry.get("manufacturer", ""), "version": entry.get("version", ""),
               "category": entry.get("category", "")}


def preset_list(home):
    for role in ROLES:
        for path in (home / "presets" / role).glob("*.duetrack"):
            if path.is_file():
                yield {"name": path.stem, "role": role}


def valid_name(name):
    return bool(re.fullmatch(r"[a-zA-Z0-9 _-]{1,64}", name) and name.strip() == name
                and not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", name))


def instances(live):
    for path in live.glob("*.json"):
        try:
            age = time.time() - path.stat().st_mtime
            if not -1 <= age <= FRESH_SECONDS:
                continue
            data = read_json(path)
            if (isinstance(data, dict) and data.get("id") == path.stem
                    and re.fullmatch(r"[A-Za-z0-9_-]+", path.stem)
                    and data.get("role") in ROLES and isinstance(data.get("linked"), bool)
                    and isinstance(data.get("slots"), list) and isinstance(data.get("revision"), str)):
                yield data
        except (OSError, ValueError):
            # A closing rack may remove its file between enumeration and read.
            continue


def resolve(live, prefix):
    require(len(prefix) >= 4, "Use at least four characters of the rack ID.")
    rows = [r for r in instances(live) if r["id"].casefold().startswith(prefix.casefold())]
    require(rows, "No fresh rack matches. Run list and check the rack's Link switch.")
    require(len(rows) == 1, "Ambiguous ID prefix. Use the complete rack ID.")
    return rows[0]


def slot_at(state, index):
    matches = [s for s in state["slots"] if s["index"] == index]
    require(index >= 1 and len(matches) == 1, f"Slot {index} is unavailable in this rack.")
    return matches[0]


def parameter_id(slot, key):
    params = slot["parameters"]
    require(key, "Use a nonempty parameter name or ID.")
    matches = [p for p in params if p["id"] == key]
    if not matches:
        matches = [p for p in params if p["name"].casefold() == key.casefold()]
    require(matches, f"Unknown parameter {key!r}. Inspect the slot with show first.")
    require(len(matches) == 1, f"Ambiguous parameter {key!r}. Use a unique ID.")
    pid = matches[0]["id"]
    require(sum(p["id"] == pid for p in params) == 1, f"Duplicate VST3 ID {pid}.")
    return pid


def parameter_changes(slot, assignments):
    changes = {}
    for assignment in assignments:
        raw, _, number = assignment.rpartition("=")
        key = raw.strip()
        require(key, "Use a parameter name or ID followed by = and a normalized value.")
        pid = parameter_id(slot, key)
        require(pid not in changes, f"Repeated parameter {key!r}.")
        try:
            value = float(number)
        except ValueError:
            raise RackError(f"Expected a normalized number for {key!r}.") from None
        require(math.isfinite(value) and 0 <= value <= 1, f"{key!r} must be between 0 and 1.")
        changes[pid] = value
    return changes


def build_command(args, state, home):
    require(state["linked"], "This rack's Link switch is off.")
    require(args.revision is None or args.revision == state["revision"],
            "Rack revision changed. Inspect it again before editing.")
    require(0 < args.timeout <= 300, "Timeout must be greater than 0 and at most 300 seconds.")
    op = args.op
    cmd = {"id": state["id"], "revision": state["revision"], "token": secrets.token_hex(16),
           "op": op, "slot": getattr(args, "slot", 1), "value": "", "values": {}}
    if op in ("save", "recall", "import"):
        require(valid_name(args.preset),
                "Choose 1–64 letters (A-Z), digits, spaces, underscores or dashes. Avoid reserved names.")
    if op in SLOT_OPS:
        slot = slot_at(state, args.slot)
        occupied = bool(slot["name"] or slot["uid"])
        if args.expected is not None:
            valid = (slot["name"], slot["uid"]) if occupied else ("empty",)
            require(args.expected and args.expected.casefold() in (v.casefold() for v in valid),
                    f"Slot {args.slot} contains {slot['name'] or 'nothing'}, expected {args.expected}.")
        if op == "load":
            require(not occupied or args.expected, "Replacing a plug-in requires --expected NAME or UID.")
            role = "instrument" if state["role"] == "instrument" and args.slot == 1 else "effect"
            entries = [p for p in catalog(home) if p["role"] == role]
            matches = [p for p in entries if p["uid"] == args.plugin]
            if not matches:
                matches = [p for p in entries if p["name"].casefold() == args.plugin.casefold()]
            require(matches, f"No such {role} for slot {args.slot}. Search catalog --role {role}.")
            require(len(matches) == 1, "Multiple versions match. Use the exact catalog identifier.")
            cmd["value"] = matches[0]["uid"]
        else:
            require(occupied, f"Slot {args.slot} is empty.")
            if op == "bypass":
                cmd["value"] = args.mode == "on"
            elif op == "set":
                cmd["values"] = parameter_changes(slot, args.assignments)
            elif op in ("map", "unmap"):
                cmd["op"] = "map"
                cmd["value"] = parameter_id(slot, args.parameter) if op == "map" else ""
            elif op == "import":
                path = home / "imports" / (args.preset + ".vstpreset")
                require(path.is_file() and not path.is_symlink(), "Missing local preset. Use imports.")
                cmd["value"] = args.preset
    elif op == "label":
        label = "" if args.clear else args.text
        require(len(label) <= 48 and label.isprintable(), "Use up to 48 printable characters.")
        cmd["value"] = label
    else:
        name = args.preset
        path = home / "presets" / state["role"] / (name + ".duetrack")
        if op == "save":
            require(not path.exists(), "That preset already exists. Choose a new name.")
        if op == "recall":
            require(path.is_file(), "No saved preset of that name for this rack role.")
            require(args.replace or not any(s["name"] or s["uid"] for s in state["slots"]),
                    "Recalling over a populated chain requires --replace. Consider saving first.")
        cmd["value"] = name
    return cmd


def exchange(live, cmd, timeout):
    """Hold an exclusive per-instance lease until the matching ACK or a timeout."""
    rid = cmd["id"]
    lease = live / (rid + ".lock")
    pending = live / (rid + ".cmd")
    ack = live / (rid + ".ack")
    temp = live / (cmd["token"] + ".tmp")
    flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_TEMPORARY", 0)
    try:
        fd = os.open(lease, flags, 0o600)
    except (FileExistsError, PermissionError) as e:
        raise RackError("Rack is busy or locked. No command sent.") from e
    try:
        state = resolve(live, rid)
        require(state["linked"] and state["revision"] == cmd["revision"],
                "Link or revision changed before dispatch. Inspect the rack again.")
        packet = json.dumps(cmd, ensure_ascii=False, allow_nan=False).encode("utf-8")
        require(len(packet) <= 128 * 1024, "Request exceeds the host's 128 KiB packet limit.")
        with temp.open("xb") as stream:
            stream.write(packet)
        try:
            if os.name == "nt":
                # Atomic on this volume and refuses to overwrite another command.
                os.rename(temp, pending)
            else:
                os.link(temp, pending)
        except FileExistsError as e:
            raise RackError("A prior command is pending. No command sent.") from e
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                reply = read_json(ack)
            except (OSError, ValueError):
                reply = None
            if isinstance(reply, dict) and reply.get("token") == cmd["token"]:
                require(reply.get("ok") is True, reply.get("message") or "Host rejected command.")
                try:
                    updated = resolve(live, rid)
                except RackError as e:
                    raise RackError("ACK received, but state is unavailable. Inspect before retrying.") from e
                return {"ack": reply, "state": updated}
            time.sleep(0.05)
        raise RackError(f"No matching ACK for token {cmd['token']}. Outcome unknown. Inspect before retrying.")
    finally:
        os.close(fd)
        if not hasattr(os, "O_TEMPORARY"):
            lease.unlink(missing_ok=True)
        temp.unlink(missing_ok=True)


def run(args, home):
    live = home / "live"
    if args.op == "imports":
        return sorted((p.stem for p in (home / "imports").glob("*.vstpreset")
                       if p.is_file() and not p.is_symlink() and valid_name(p.stem)), key=str.casefold)
    if args.op in ("catalog", "presets"):
        source = catalog(home) if args.op == "catalog" else preset_list(home)
        return sorted((p for p in source if args.role in (None, p["role"])
                       and args.query.casefold() in " ".join(p.values()).casefold()),
                      key=lambda p: p["name"].casefold())
    if args.op == "list":
        return [{k: row.get(k) for k in ("id", "pid", "role", "label", "linked", "revision")}
                for row in sorted(instances(live), key=lambda r: r["id"])]
    state = resolve(live, args.rack)
    if args.op == "show":
        require(state["linked"], "Link is off. Slot details are private until the rack is linked.")
        if args.slot is None:
            require(args.filter is None, "--filter needs a slot number.")
            return state
        slot = slot_at(state, args.slot)
        if args.filter:
            q = args.filter.casefold()
            slot["parameters"] = [p for p in slot["parameters"]
                                  if q in p["name"].casefold() or q in p["id"]]
        return {**state, "slots": [slot]}
    cmd = build_command(args, state, home)
    if args.dry_run:
        return {"preview": cmd}
    reply = exchange(live, cmd, args.timeout)
    if args.op == "set":
        updated = slot_at(reply["state"], args.slot)
        reply["readback"] = [p for p in updated["parameters"] if p["id"] in cmd["values"]]
    return reply


def headline(rack):
    return (f"{rack['id']}  pid {rack.get('pid')}  {rack['role']}  Link {'on' if rack['linked'] else 'off'}"
            f"  {rack['label'] or '(unlabelled)'}  rev {rack['revision']}")


def display(args, result):
    if getattr(args, "json", False) or getattr(args, "dry_run", False):
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    elif args.op in ("catalog", "presets", "list", "imports"):
        if not result:
            print("No fresh racks found." if args.op == "list" else "No matches.")
        for row in result:
            if args.op == "list":
                print(headline(row))
            elif args.op == "imports":
                print(row)
            elif args.op == "presets":
                print(row["role"], row["name"])
            else:
                print(f"{row['role']:10} {row['name']}  {row['manufacturer']} {row['version']}  {row['uid']}")
    else:
        if "ack" in result:
            print("ACK", result["ack"]["message"])
        rack = result.get("state", result)
        print(headline(rack))
        for slot in rack["slots"]:
            status = " [bypassed]" if slot["bypass"] else ""
            if slot.get("missing"):
                status += " [unavailable]"
            if slot.get("macro"):
                name = next((p["name"] for p in slot["parameters"] if p["id"] == slot["macro"]), slot["macro"])
                status += f" [macro: {name}]"
            print(f"  {slot['index']}  {slot['name'] or '(empty)'}{status}  {slot['uid']}")
            params = []
            if args.op == "show" and args.slot is not None:
                params = slot["parameters"]
            elif args.op == "set" and args.slot == slot["index"]:
                params = result["readback"]
            for p in params:
                print(f"    {p['id']:>10}  {p['name']}  {p['value']:.7g}  {p['display']}")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args()
    try:
        home = Path(os.environ["LOCALAPPDATA"]) / "Duet Lab" / "Rack"
        display(args, run(args, home))
    except (RackError, KeyError, OSError, ValueError, TypeError, ET.ParseError) as e:
        print(json.dumps({"error": str(e)}) if getattr(args, "json", False) else f"Error: {e}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
