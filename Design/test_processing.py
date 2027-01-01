"""Host-independent checks for parallel mixing, root tags and range selection."""

import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import ThroughRack as rack


class PrintTest(unittest.TestCase):
    def test_passthrough_and_parallel(self):
        x = np.random.default_rng(74).normal(0, 0.05, size=(rack.SR, 2))
        y = np.pad(x, ((0, 1200), (0, 0))) * -0.5
        self.assertTrue(np.array_equal(rack.blend(x, y, 1, 0), y))
        expected = np.pad(x, ((0, 1200), (0, 0))) * 0.55
        np.testing.assert_allclose(rack.blend(x, y, 0.30, 0), expected, atol=1e-12)
        with self.assertRaisesRegex(ValueError, "silent"):
            rack.blend(x, -x, 0.5, 0)

    def test_preserve_mid_and_stereo_treble(self):
        t = np.arange(2 * rack.SR) / rack.SR
        mid = 0.24 * np.sin(2 * np.pi * 71 * t)
        bass = 0.11 * np.sin(2 * np.pi * 41 * t)
        air = 0.09 * np.sin(2 * np.pi * 2023 * t)
        stereo = np.column_stack([mid + bass + air, mid - bass - air])
        y = rack.blend(stereo, stereo, 1, 120)
        np.testing.assert_allclose(mid, y.mean(axis=1), atol=1e-12)
        select = slice(rack.SR // 2, rack.SR * 3 // 2)
        diff = 0.5 * (y[select, 0] - y[select, 1])
        self.assertLess(np.std(diff - air[select]), 0.001 * np.std(bass[select]))

    def test_two_regions_with_empty_tail(self):
        x = np.zeros((3 * rack.SR, 2))
        x[1000:9000] = 0.5
        x[83000:88000] = 0.4
        size, start, motion = rack.region(x)
        self.assertTrue(18 <= size <= 600)
        self.assertLess(max(start, start + motion), 9000 / len(x))
        self.assertGreaterEqual(min(start, start + motion), -1e-6)

    def test_mono_to_stereo_and_wav_metadata(self):
        with tempfile.TemporaryDirectory() as name:
            src = Path(name) / "one.wav"
            out = Path(name) / "two.wav"
            a = np.sin(np.arange(44100) * 0.073)
            wavfile.write(src, 44100, np.asarray(a * 22000, "<i2"))
            x = rack.read_audio(src)
            self.assertEqual(x.shape, (48000, 2))
            np.testing.assert_array_equal(x[:, 0], x[:, 1])
            trimmed, _ = rack.safe_wav(out, x, 36)
            decoded = rack.read_audio(out)
            self.assertAlmostEqual(rack.db(rack.peak(trimmed)), -3.0, places=3)
            self.assertLess(rack.peak(trimmed - decoded), 1.0e-7)
            self.assertEqual(rack.peak(decoded[-1]), 0)
            header = out.read_bytes()[:120]
            self.assertEqual(struct.unpack_from("<I", header, header.index(b"smpl") + 20)[0], 36)
            with self.assertRaises(FileExistsError):
                rack.safe_wav(out, x, 36)

    def test_malformed_wav_and_recipe(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as name:
            src = Path(name) / "bad.wav"
            wavfile.write(src, 48000, np.full(2000, np.nan, dtype="f"))
            with self.assertRaises(ValueError):
                rack.read_audio(src)
            rec = Path(name) / "recipe.json"
            rec.write_text('[{"name":"example","path":"x.dll"}]', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Unexpected recipe fields"):
                rack.recipe(SimpleNamespace(recipe=rec), [])

    def test_no_overwrite(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(bpm=120, root=60, wet=1, mono_below=0, gain=0, tail=1, output=Path(folder))
            with self.assertRaisesRegex(ValueError, "destination"):
                rack.render(args)


if __name__ == "__main__":
    unittest.main()
