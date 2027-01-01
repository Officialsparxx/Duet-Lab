"""Protocol tests. All files live in temporary test folders. No DAW required."""
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

import rack


UID = "aabc1234567890abcdef123456789012"
FX_UID = "VST3-Red Three-123-456"
PIANO_UID = "VST3-Piano-abc-DEF"
CATALOG = f"""<CATALOG>
<PLUGIN name="Red Three" identifier="{FX_UID}" isInstrument="0" manufacturer="Focusrite"/>
<PLUGIN name="Piano" identifier="{PIANO_UID}" isInstrument="1"/>
<PLUGIN name="Twin" identifier="VST3-Twin-a-b" isInstrument="0" manufacturer="Waves"/>
<PLUGIN name="Twin" identifier="VST3-Twin-c-d" isInstrument="0" manufacturer="Waves"/>
</CATALOG>"""


class TestLink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = rack.parser()

    def setUp(self):
        root = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(root.cleanup)
        self.home = Path(root.name)
        (self.home / "catalog.xml").write_text(CATALOG)
        self.live = self.home / "live"
        self.live.mkdir()
        self.state_file = self.live / f"{UID}.json"
        self.cmd_file = self.state_file.with_suffix(".cmd")
        self.ack_file = self.state_file.with_suffix(".ack")
        self.state = {
            "id": UID, "label": "Snare", "linked": True, "role": "effect", "revision": "1",
            "slots": [{"index": 1, "name": "Red Three", "uid": FX_UID, "bypass": False,
                       "macro": "17", "parameters": [
                           {"id": "17", "name": "Blend", "value": 1, "display": "100%"},
                           {"id": "18", "name": "Threshold", "value": .5, "display": "-25dB"},
                           {"id": "19", "name": "EQ", "value": .5, "display": "0"},
                           {"id": "20", "name": "EQ", "value": .5, "display": "0"}]},
                      {"index": 2, "name": "", "uid": "", "bypass": False,
                       "macro": "", "parameters": []}]}
        self.publish()

    def publish(self):
        self.state_file.write_text(json.dumps(self.state), encoding="utf-8-sig")

    def cli(self, *argv):
        return rack.run(self.parser.parse_args(argv), self.home)

    def preview(self, *argv):
        return self.cli(*argv, "--dry-run")["preview"]

    def test_list_show(self):
        self.assertEqual(self.cli("list")[0]["id"], UID)
        self.assertEqual(len(self.cli("show", "AABC")["slots"]), 2)
        filtered = self.cli("show", "aabc", "1", "--filter", "blend")
        self.assertEqual(filtered["slots"][0]["parameters"][0]["id"], "17")
        self.assertEqual(len(filtered["slots"][0]["parameters"]), 1)
        self.assertTrue(self.parser.parse_args(["--json", "list"]).json)
        self.assertTrue(self.parser.parse_args(["list", "--json"]).json)

    def test_unlinked_stale_and_ambiguous(self):
        self.state["linked"] = False
        self.publish()
        self.assertFalse(self.cli("list")[0]["linked"])
        with self.assertRaisesRegex(rack.RackError, "private"):
            self.cli("show", UID)
        with self.assertRaisesRegex(rack.RackError, "off"):
            self.preview("bypass", UID, "1", "on")
        self.state["id"] = UID[:4] + "0000"
        second = self.live / (self.state["id"] + ".json")
        second.write_text(json.dumps(self.state))
        with self.assertRaisesRegex(rack.RackError, "Ambiguous"):
            self.cli("show", "aabc")
        os.utime(self.state_file, (10, 10))
        with self.assertRaisesRegex(rack.RackError, "fresh"):
            self.cli("show", UID)
        second.write_text("{")
        self.assertEqual(self.cli("list"), [])

    def test_catalog_and_slots(self):
        self.assertEqual(len(self.cli("catalog", "waves")), 2)
        self.assertEqual(self.cli("catalog", "--role", "instrument")[0]["uid"], PIANO_UID)
        self.assertEqual(self.preview("load", UID, "2", "red three")["value"], FX_UID)
        self.assertEqual(self.preview("load", UID, "2", "VST3-Twin-c-d")["value"], "VST3-Twin-c-d")
        for command in [
            ("load", UID, "2", "Twin"), ("load", UID, "1", "Red Three"),
            ("load", UID, "2", "Piano"), ("remove", UID, "1", "--expected", "Other"),
            ("remove", UID, "2", "--expected", "empty"), ("load", UID, "0", "Twin"),
            ("set", UID, "2", "Blend=.1"), ("show", "aab", "1"),
            ("bypass", UID, "1", "on", "--revision", "old"),
        ]:
            with self.subTest(command=command), self.assertRaises(rack.RackError):
                self.cli(*command)
        self.state["role"] = "instrument"
        self.publish()
        replace = self.preview("load", UID, "1", "Piano", "--expected", "Red Three")
        self.assertEqual(replace["value"], PIANO_UID)
        self.assertEqual(self.preview("load", UID, "2", FX_UID)["value"], FX_UID)

    def test_set_map_and_bypass(self):
        cmd = self.preview("set", UID, "1", "blend=.35", "18=.7", "--expected", "Red Three")
        self.assertEqual(cmd["values"], {"17": .35, "18": .7})
        self.assertEqual(self.preview("map", UID, "1", "blend")["value"], "17")
        clear = self.preview("unmap", UID, "1")
        self.assertEqual((clear["op"], clear["value"]), ("map", ""))
        self.assertIs(self.preview("bypass", UID, "1", "off")["value"], False)
        self.assertFalse(self.cmd_file.exists())
        for values in [("EQ=.1",), ("17=.8", "blend=.2"), ("Blend=-.01",), ("Blend=nan",),
                       ("Blend=Inf",), ("Blend=1.01",), ("Ben=1",), ("=1",), ("Blend",)]:
            with self.subTest(values=values), self.assertRaises(rack.RackError):
                self.preview("set", UID, "1", *values)

    def test_labels_presets(self):
        self.assertEqual(self.preview("label", UID, "--clear")["value"], "")
        self.assertEqual(self.preview("label", UID, "Piano")["value"], "Piano")
        self.assertEqual(self.preview("save", UID, "Snare 2")["value"], "Snare 2")
        folder = self.home / "presets" / "effect"
        folder.mkdir(parents=True)
        (folder / "Snare 2.duetrack").touch()
        self.assertEqual(self.cli("presets"), [{"role": "effect", "name": "Snare 2"}])
        self.assertEqual(self.preview("recall", UID, "Snare 2", "--replace")["value"], "Snare 2")
        for args in [("label", UID, "x" * 49), ("recall", UID, "Snare 2"), ("save", UID, "Snare 2"),
                     ("recall", UID, "Missing", "--replace"), ("save", UID, "con"),
                     ("save", UID, "../x"), ("save", UID, "a "), ("save", UID, "a" * 65)]:
            with self.subTest(command=args), self.assertRaises(rack.RackError):
                self.preview(*args)

    def test_native_import(self):
        path = self.home / "imports"
        path.mkdir()
        (path / "Red Bus.vstpreset").touch()
        (path / "ignored.file").touch()
        self.assertEqual(self.cli("imports"), ["Red Bus"])
        args = ("import", UID, "1")
        cmd = self.preview(*args, "Red Bus", "--expected", FX_UID)
        self.assertEqual(cmd["op"], "import")
        self.assertEqual(cmd["value"], "Red Bus")
        for name in ("Red Bus.vstpreset", "missing", "../Red Bus", "NUL"):
            with self.subTest(name=name), self.assertRaises(rack.RackError):
                self.preview(*args, name, "--expected", FX_UID)

    def test_exclusive_delivery_and_matching_ack(self):
        self.ack_file.write_text(json.dumps({"token": "old", "ok": False}))

        def responder():
            deadline = time.monotonic() + 3
            while not self.cmd_file.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            cmd = rack.read_json(self.cmd_file)
            self.cmd_file.unlink()
            try:
                self.cli("label", UID, "Second", "--timeout", ".1")
            except rack.RackError as e:
                self.second_error = str(e)
            self.state["revision"] = "2"
            self.state["slots"][0]["parameters"][0].update(value=cmd["values"]["17"], display="35%")
            self.publish()
            self.ack_file.write_text(json.dumps({"token": cmd["token"], "ok": True, "message": "Done"}))

        host = threading.Thread(target=responder)
        host.start()
        reply = self.cli("set", UID, "1", "Blend=.35", "--timeout", "4")
        host.join(timeout=5)
        self.assertIn("busy", self.second_error)
        self.assertEqual(reply["state"]["revision"], "2")
        self.assertEqual(reply["readback"][0]["display"], "35%")
        self.assertFalse(self.state_file.with_suffix(".lock").exists())

    def test_pending_never_overwritten(self):
        with self.assertRaisesRegex(rack.RackError, "unknown"):
            self.cli("label", UID, "Pending", "--timeout", ".1")
        prior = rack.read_json(self.cmd_file)
        with self.assertRaisesRegex(rack.RackError, "pending"):
            self.cli("label", UID, "Second", "--timeout", ".1")
        self.assertEqual(rack.read_json(self.cmd_file), prior)
        self.assertFalse(list(self.live.glob("*.tmp")))

    def test_rejected_ack_and_revision_race(self):
        preview = self.preview("label", UID, "Rejected")
        self.ack_file.write_text(json.dumps({"token": preview["token"], "ok": False, "message": "Denied"}))
        with self.assertRaisesRegex(rack.RackError, "Denied"):
            rack.exchange(self.live, preview, .5)
        self.cmd_file.unlink()
        self.state["revision"] = "3"
        self.publish()
        with self.assertRaisesRegex(rack.RackError, "revision changed"):
            rack.exchange(self.live, preview, .5)
        self.assertFalse(self.cmd_file.exists())


if __name__ == "__main__":
    unittest.main()
