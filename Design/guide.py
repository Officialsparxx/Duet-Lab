"""Write the listening notes and optional effect-chain directory."""

from collections import defaultdict
import sys
from book import LEADS, write_checked, program_rows
from deposit import DESK
from render import read

START = """DUET   /   WILDCARDS 01

Start with Play Wildcards.html in Edge or Chrome. Keep Data beside it.
Everything plays locally. There are no demo compositions.

LISTEN

Start with Picks. The first 36 cover different jobs in a beat. Try Wrist
Action four times on the same key. Push the mod wheel on Slushy. Play one
short note on Side Eye, then hit it harder. Hold Abandoned Pool and listen
to the tail. For the low end, try Swing Arm at MIDI 36.

Arrow keys browse. Space plays. F stars. P pins the current take, then
A and B compare it against a new one. Use Save stars before moving this
folder or clearing your browser. Import reads that text file back in.

First listen.mp3 plays ten short examples. Signal path.mp3 compares each
dry input with the actual effect return and the playable Duet patch. Start
at 13.49 seconds for Swing Arm or 27.18 seconds for Side Chapel.

PLAY

In Duet Synth 0.7.0, choose My presets and search Wildcards or the sound
name. The loose presets and .vstpreset exports use D drive sources. Keep
D:\\Sounds\\Duet Originals for those and for projects made with them.

In 0.7.1, use the Wildcards or Wildcards picks filter in Library. The
factory sounds travel inside the plug-in. You can use them without Rack,
Waves, this player or a network connection. Keep imported personal samples
beside the projects that depend on them.

To start with audio instead, use C WAV for a 24-bit C-key render. The MIDI
number is also in a WAV sampler root tag. If the sampler ignores the tag,
set the root manually using that number. This describes the key pressed.
An effect, cluster or pitch sweep may have no single stable fundamental.
Note WAV is the original main take. Neither button exports the wheel or
alternate velocity preview.

EXPERIMENT

Try the Rack tab and compare Raw and Rack. Search by the name of a chain
or effect. Follow a sound back to a Duet preset or switch inputs if the
preset has more than one. The final patch can use a different key, take,
envelope, tuning, grain position or an extra layer.

For the DAW, start with Studio\\Matched. These stereo WAVs have headroom.
The original Studio\\Rack float files can exceed 0 dBFS by up to 8.53 dB.
Lower their gain before sending them to a DAC, fixed-point export or a
processor that clips its input.

To run effects live, open Duet Rack FX and choose Recall, then a preset
starting with Wildcards. Use the dry signal so you apply the processing
once. Each chain needs the same licensed Waves plug-ins in Rack's catalog.
Save variations under new names. Studio\\Chain guide.txt lists the routes
and differences between design prints and live settings.

BACKUP

The optional Player archive includes previews and preset files. Extract
C-keys, Notes and Studio into the same parent to restore the WAV links.
Your personal stars and FL projects need separate backups.

PICKS IN PLAYBACK ORDER
"""


def intro():
    sounds = {c["title"]: c for c in program_rows()}
    items = []
    for i, name in enumerate(LEADS, 1):
        c = sounds[name]
        items.append(f"{i:>2}   {name:<20} {c['family']:<16} MIDI {c['pitch']:>2}")
    write_checked(DESK / "Start here.txt", START + "\n" + "\n".join(items) + "\n")


def chains():
    studio = DESK / "Studio"
    rows = read(studio / "Index.json")
    groups = defaultdict(list)
    for r in rows:
        groups[r["chain"]].append(r)
    if len(groups) != 25 or len(rows) != 99:
        raise ValueError("Unexpected studio index")
    lines = [
        "DUET RACK FX    /    WILDCARDS     •     25 CHAINS     •     99 INPUTS",
        "",
        "Recall these on a fresh Duet Rack FX. Start with the Raw input at its",
        "recorded level for the original gain into distortion. Begin monitoring",
        "quietly and attenuate after the chain. For direct use of a finished",
        r"sound, choose Matched\Rack. The unscaled float files can exceed 0 dBFS.",
        r"Matched\Levels.tsv lists the gain changes for the safer WAV copies.",
        "",
        "Raw is the signal immediately before this chain. A second pass can",
        "already contain an earlier print or resynthesis. All inputs holds the",
        "825 individual dry takes from the first set of recording passes.",
        "Index.json records the displayed note, levels, length and latency.",
        "Matched WAVs, previews and final presets come from the saved audio.",
        "Live effects can move between runs, especially modulation and tape.",
        "",
        "Settings contains the normalized controls used for the original print.",
        "Chains contains the live .duetrack versions, which also initialize",
        "linked controls for project recall. See Live settings.json for the",
        "exact live values. The linked V10 controls are version specific.",
        "The two J37 chains marked below use nominal bias and a small trim in",
        "the live version to keep the level consistent across project reloads.",
        "Keep the recorded take when exact repeatability matters.",
        "",
        "After a move, rescan your licensed plug-ins in Duet Rack first.",
        "Copy only missing .duetrack files to the following folder.",
        r"%LOCALAPPDATA%\Duet Lab\Rack\presets\effect",
        "",
        "No commercial effect plug-in, activation or vendor preset is included.",
        "",
    ]
    live = {}
    import xml.etree.ElementTree as ET

    for name, items in sorted(groups.items()):
        root = ET.fromstring((studio / "Chains" / (name + ".duetrack")).read_bytes()[8:-1])
        live[name] = [
            dict(
                name=slot.get("name"),
                version=slot.find("WAVES").get("version"),
                controls={k.get("name"): float(k.get("v")) for k in slot.findall("WAVES/P")},
            )
            for slot in root.findall("SLOT")
        ]
        names = [s["name"].removesuffix(" Stereo") for s in live[name]]
        if names != items[0]["slots"]:
            raise ValueError("Studio slots changed " + name)
        lines.extend([name, "    " + "  >  ".join(names)])
        if name.endswith(("Ground Floor", "Bleed Through")):
            lines.append("    Live J37 uses nominal bias and a trim of about half a dB.")
        for row in sorted(items, key=lambda s: s["name"]):
            second = "   •   processed input" if row["generation"] == 2 else ""
            lines.append(
                f"    {row['name']:<21}   MIDI {row['pitch']:>2}   •   return peak {row['rack']['peak']:>7.2f} dBFS{second}"
            )
        lines.append("")
    import json

    write_checked(studio / "Live settings.json", json.dumps(live, ensure_ascii=False, indent=2) + "\n")
    write_checked(studio / "Chain guide.txt", "\n".join(lines) + "\n")


if __name__ == "__main__":
    intro()
    if "--chains" in sys.argv:
        chains()
