"""Duet Synth VST3 export shared by the renderer and resampling tool."""

import json
import struct


def preset(p):
    if p.get("duet") != 1 or p.get("kind") != "synth":
        raise ValueError("Expected a Duet Synth patch")
    # Compact UTF-8 state followed by JUCE's default wrapper state.
    private = (
        bytes(8)
        + b"JUCEPrivateData\0\x01\x01Bypass\0\x01\x01\x03\0"
        + struct.pack("<Q", 29)
        + b"JUCEPrivateData"
    )
    data = json.dumps(p, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    state = data.encode("utf8") + private
    n = len(state)
    return (
        b"VST3\x01\x00\x00\x00ABCDEF019182FAEB4475655444737941"
        + struct.pack("<Q", 48 + n)
        + state
        + b"List"
        + struct.pack("<I4sQQ4sQQ", 2, b"Comp", 48, n, b"Cont", 48 + n, 0)
    )
