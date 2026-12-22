"""python -m unittest discover tests   (needs numpy, Pillow and FFmpeg)"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

SCRIPTS = Path(__file__).parent.parent / "skills" / "davinci-colorist" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import color, lut, match, render, resolve_apply, scopes  # noqa: E402

GRAY = np.full((1, 3), 0.18)


def picture(seed=1, h=90, w=160):
    """Smooth, colourful scene-linear test picture."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:1:h * 1j, 0:1:w * 1j]
    waves = [np.sin(x * a + y * b + c) for a, b, c in rng.uniform(1, 7, (3, 3))]
    return 0.18 * 2 ** (np.stack(waves, -1) * 0.8 + (x * 6 - 3.5)[..., None])


class Color(unittest.TestCase):
    # Middle gray code values, checked against the colour-science library 0.4
    MIDDLE_GRAY = {"slog3": 0.4106, "slog3-sg3": 0.4106, "logc3": 0.3910, "logc4": 0.2784, "vlog": 0.4233,
                   "clog2": 0.3983, "clog3": 0.3434, "log3g10": 0.3333, "applelog": 0.4883, "nlog": 0.3637,
                   "flog2": 0.3910, "dlog": 0.3988, "bmdfilm5": 0.3836, "hlg": 0.38, "di": 0.3360}

    def test_every_log_input_puts_gray_in_the_same_place(self):
        self.assertEqual(set(self.MIDDLE_GRAY) | {"rec709"}, set(color.INPUTS))
        for name, code in self.MIDDLE_GRAY.items():
            with self.subTest(name):
                np.testing.assert_allclose(color.to_di(np.full((1, 3), code), name), color.MID_GRAY_DI, atol=4e-3)

    def test_hlg_lands_at_normal_sdr_levels(self):
        # BT.2408: 38% signal is 18% grey, 75% is diffuse white. Phones go on up to 100%
        x = np.repeat([[0.38], [0.75], [0.9], [1.0]], 3, 1)
        np.testing.assert_allclose(lut.render(x, "hlg", {}), x, atol=0.01)

    def test_di_round_trip(self):
        x = np.linspace(-0.01, 50, 999)
        np.testing.assert_allclose(color.di_decode(color.di_encode(x)), x, atol=1e-5)

    def test_neutral_recipe_leaves_rec709_alone(self):
        x = np.random.default_rng(0).uniform(0, 1, (500, 3)) * 0.65 + 0.3
        np.testing.assert_allclose(lut.render(x, "rec709", {}), x, atol=0.01)

    def test_gray_ramp_stays_gray_and_monotonic_in_untinted_looks(self):
        ramp = np.repeat(np.linspace(0, 1, 200)[:, None], 3, 1)
        for name, look in lut.LOOKS.items():
            with self.subTest(name):
                out = lut.render(ramp, "di", look)
                self.assertTrue(np.isfinite(out).all())
                self.assertGreater(np.diff(out @ color.LUMA).min(), -1e-3)
                if not (look.get("temp") or "shadow_tint" in look or "highlight_tint" in look):
                    self.assertLess(np.ptp(out, axis=1).max(), 1e-6)

    def test_exposure_is_in_stops(self):
        out = color.di_decode(color.grade(color.di_encode(GRAY), {"exposure": 1}))
        np.testing.assert_allclose(out, 0.36, rtol=1e-6)

    def test_hue_controls_move_only_their_hue(self):
        di = color.di_encode(np.array([[0.1, 0.1, 0.4], [0.4, 0.1, 0.1]]))
        out = color.grade(di, {"hue_sat": {"blue": 0}})
        self.assertLess(np.ptp(out[0]), 1e-6)
        np.testing.assert_allclose(out[1], di[1])

    def test_bad_keys_are_refused(self):
        for bad in ({"contrsat": 1}, {"hue_sat": {"teal": 1}}):
            with self.assertRaises(ValueError):
                color.grade(color.di_encode(GRAY), bad)


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def test_ffmpeg_reads_the_cube_and_gets_the_same_picture(self):
        src = color.di_encode(picture())
        scopes.save_image(src, self.dir / "in.png")
        src = scopes.load_frame(self.dir / "in.png")
        for space in ("display", "di"):
            with self.subTest(space):
                lut.write_cube(self.dir / "x.cube", "di", lut.LOOKS["film-print"], space)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "in.png", "-vf",
                                "format=gbrpf32le,lut3d=x.cube:interp=tetrahedral,format=rgb48be", "out.png"],
                               cwd=self.dir, check=True)
                want = lut.render(src, "di", lut.LOOKS["film-print"], space)
                self.assertLess(np.abs(scopes.load_frame(self.dir / "out.png") - want).mean(), 0.005)

    def test_video_seek_and_scopes(self):
        clip = self.dir / "clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:d=1", "-f", "lavfi", "-i",
                        "color=white:s=320x180:d=1", "-filter_complex", "concat", str(clip)], check=True)
        self.assertLess(scopes.load_frame(f"{clip}@0.2").mean(), 0.02)
        self.assertGreater(scopes.load_frame(f"{clip}@1.7").mean(), 0.98)
        with self.assertRaises(SystemExit):
            scopes.load_frame(f"{clip}@99")
        scopes.draw(color.di_to_display(color.di_encode(picture())), self.dir / "s.png", [0.1, 0.1, 0.2, 0.2])
        self.assertTrue((self.dir / "s.png").stat().st_size)

    def test_skin_reads_near_the_skin_line(self):
        # Published sRGB values of the ColorChecker's two skin patches
        for rgb in ((194, 150, 130), (115, 82, 68)):
            got = scopes.measure(np.full((20, 20, 3), rgb) / 255, [0, 0, 1, 1])["box"]
            self.assertLess(abs(got["degrees_off_skin_line"]), 8)

    def test_casts_are_named_correctly(self):
        for rgb, name in (((0.5, 0.5, 0.4), "yellow"), ((0.4, 0.5, 0.4), "green"), ((0.4, 0.5, 0.5), "cyan")):
            self.assertIn(f"Highlights lean {name}", " ".join(scopes.measure(np.full((9, 9, 3), rgb))["notes"]))

    def test_flat_frame_has_no_empty_bands(self):
        json.dumps(scopes.measure(np.full((9, 9, 3), 0.4)), allow_nan=False)

    def test_match_recovers_a_known_error(self):
        ref = color.di_encode(picture())
        shot = color.di_encode(picture() * 2.0 ** np.array([-0.4, 0.1, 0.5]))
        cdl = match.fit(shot, ref)
        self.assertGreater(match.gap(shot, ref), 4)
        self.assertLess(match.gap(color.apply_cdl(shot, cdl), ref), 0.6)

    def test_command_line_end_to_end(self):
        scopes.save_image(color.di_encode(picture()), self.dir / "in.png")
        (self.dir / "r.json").write_text(json.dumps({"cdl": {"slope": [1.1, 1, 1]}}))

        def run(script, *args):
            return subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=self.dir, capture_output=True, text=True)
        ok = run("lut.py", "--look", "night", "--recipe", "r.json", "--set", "hue_sat.blue=0.5", "--input", "di",
                 "--out", "a.cube", "--preview", "in.png")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(len((self.dir / "a.cube").read_text().splitlines()), 4 + 33**3)
        self.assertIn("unknown recipe key", run("lut.py", "--set", "nope=1", "--out", "b.cube").stderr)
        self.assertEqual(run("match.py", "in.png", "in.png", "--input", "di").returncode, 0)
        self.assertEqual(run("scopes.py", "in.png", "--input", "di").returncode, 0)


class Video(unittest.TestCase):
    """Three shots with sound, planned, graded and exported."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.dir = Path(folder.name)
        frames = []
        for seed, count in ((1, 20), (2, 15), (3, 25)):
            still = color.di_to_display(color.di_encode(picture(seed, 120, 200)))
            frames += [np.roll(still, i, 1) for i in range(count)]
        raw = (np.stack(frames) * 255).astype("u1").tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "200x120", "-r", "25", "-i", "-",
                        "-f", "lavfi", "-i", "sine=d=2.4", "-c:v", "libx264", "-qp", "4", "-vf", "scale=out_color_matrix=bt709",
                        "-pix_fmt", "yuv444p", "-colorspace", "bt709", str(cls.dir / "in.mp4")], input=raw, check=True)
        cls.plan = render.plan(cls.dir / "in.mp4", None, "film-print")

    def grade(self, **changes):
        g = json.loads(json.dumps({**self.plan, **changes}))
        (self.dir / "g.json").write_text(json.dumps(g))
        return render.load(self.dir / "g.json")

    def test_finds_the_cuts_and_ignores_movement(self):
        self.assertEqual([(s["start"], s["end"]) for s in self.plan["shots"]], [(0, 20), (20, 35), (35, 60)])

    def test_export_keeps_length_and_sound_and_grades_each_shot(self):
        g = self.grade()
        g["shots"][1]["recipe"] = {"exposure": -1}
        g["shots"][2]["windows"] = [{"box": [0.2, 0.2, 0.5, 0.5], "recipe": {"exposure": 1}}]
        g = self.grade(shots=g["shots"])
        out = self.dir / "out.mov"
        render.export(g, out)
        found = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=codec_type,nb_read_frames",
                                "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.split()
        self.assertIn("video,60", found)
        self.assertTrue(any(f.startswith("audio") for f in found))
        numbers = [0, 19, 20, 34, 35, 59]
        before = render.frame_images(g["video"], numbers, scopes.probe(g["video"]), 960)
        after = render.frame_images(str(out), numbers, scopes.probe(out), 960)
        for n, x, y in zip(numbers, before, after):
            shot = next(s for s in g["shots"] if s["start"] <= n < s["end"])
            with self.subTest(frame=n):
                self.assertLess(np.abs(render.grade_frame(x, g["input"], shot) - y).mean(), 0.015)

    def test_finish_effects_and_sheet(self):
        g = self.grade(finish={"denoise": 2, "halation": 0.4, "grain": 4})
        render.export(g, self.dir / "fx.mp4")
        self.assertEqual(scopes.load_frame(self.dir / "fx.mp4").shape, (120, 200, 3))
        render.sheet(g, self.dir / "sheet.png")

    def test_smaller_export_keeps_the_grade(self):
        g = self.grade()
        render.export(g, self.dir / "small.mov", size=60)
        got = scopes.load_frame(f"{self.dir / 'small.mov'}@0.1")
        self.assertEqual(got.shape, (60, 100, 3))
        full = render.grade_frame(scopes.load_frame(f"{g['video']}@0.1", 100), g["input"], g["shots"][0])
        self.assertLess(np.abs(got - full).mean(), 0.02)

    def test_never_overwrites_the_original(self):
        with self.assertRaises(SystemExit):
            render.export(self.grade(), self.dir / "in.mp4")

    def test_mistakes_in_the_grade_file_are_named(self):
        for bad in ({"look": "nope"}, {"recipe": {"contrsat": 1}}, {"finish": {"sparkle": 1}},
                    {"shots": [{"start": 5, "end": 60}]}, {"shots": [{"start": 0}]}):
            with self.subTest(bad), self.assertRaises(SystemExit):
                self.grade(**bad)


class Resolve(unittest.TestCase):
    """A stand-in for Resolve. It checks our calls, not Resolve itself."""

    def setUp(self):
        self.graph = mock.Mock(**{"GetNumNodes.return_value": 2, "GetToolsInNode.return_value": [], "GetLUT.return_value": ""})
        self.clip = mock.Mock(**{"GetNodeGraph.return_value": self.graph})

    def test_new_version_comes_before_the_change(self):
        with tempfile.TemporaryDirectory() as d:
            cube = Path(d) / "x.cube"
            cube.write_text("lut")
            resolve_apply.apply(mock.Mock(), self.clip, 2, cube, {"slope": [1.1, 1, 1]}, lut_root=d)
            self.assertEqual(len(list((Path(d) / "davinci-colorist").glob("x_*.cube"))), 1)
        names = [c[0] for c in self.clip.mock_calls]
        self.assertLess(names.index("LoadVersionByName"), names.index("GetNodeGraph().SetLUT"))
        self.assertLess(names.index("LoadVersionByName"), names.index("SetCDL"))
        self.assertEqual(self.clip.SetCDL.call_args[0][0]["Slope"], "1.1 1 1")

    def test_refuses_missing_or_used_node(self):
        with self.assertRaises(SystemExit):
            resolve_apply.apply(mock.Mock(), self.clip, 3, cdl={})
        self.graph.GetToolsInNode.return_value = ["Primary"]
        with self.assertRaises(SystemExit):
            resolve_apply.apply(mock.Mock(), self.clip, 1, cdl={})
        self.clip.AddVersion.assert_not_called()


if __name__ == "__main__":
    unittest.main()
