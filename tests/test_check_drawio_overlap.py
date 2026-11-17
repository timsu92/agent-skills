import contextlib
import dataclasses
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = (Path(__file__).resolve().parent.parent
          / "plugins/doc-formats/skills/checking-drawio-diagrams/check-drawio-overlap.py")
spec = importlib.util.spec_from_file_location("check_drawio_overlap", SCRIPT)
assert spec and spec.loader
overlap = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = overlap  # @dataclass looks its module up there
spec.loader.exec_module(overlap)


class Rerun(Exception):
    """Raised by the fake os.execv, which would otherwise replace the test process."""


@dataclasses.dataclass
class Result:
    code: object  # the exit code, or RERAN when main() replaced itself
    out: str
    err: str
    execv_calls: list
    probes: list


RERAN = "reran"
UV = "/fake/bin/uv"
UV_RUN = [UV, "run", "-q", "--no-project", "--python", sys.executable, "--with", "pillow>=8.0"]


def fake_pillow(has_getlength=True, freetype=True):
    """A PIL package whose fonts measure every character as 0.6 em, and which
    cannot read a font file whose name contains `broken`."""
    class Font:
        def __init__(self, size):
            self.size = size

        if has_getlength:
            def getlength(self, text):
                return len(text) * self.size * 0.6

    def truetype(path, size):
        if "broken" in path:
            raise OSError("unknown file format")
        return Font(size)

    image_font = types.SimpleNamespace(FreeTypeFont=Font, truetype=truetype)
    features = types.SimpleNamespace(check=lambda name: freetype and name == "freetype2")
    return types.SimpleNamespace(ImageFont=image_font, features=features)


def drawio(*cells):
    """A one-page .drawio file holding vertices given as (id, value, x, y, w, h)."""
    xml = "".join(
        f'<mxCell id="{cid}" value="{value}" style="fontSize=18;" vertex="1" parent="1">'
        f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        for cid, value, x, y, w, h in cells)
    return ('<mxfile><diagram><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            f"{xml}</root></mxGraphModel></diagram></mxfile>")


class CheckDrawioOverlapTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.latin = self.dir / "DejaVuSans.ttf"
        self.cjk = self.dir / "DroidSansFallbackFull.ttf"
        self.latin.write_bytes(b"")
        self.cjk.write_bytes(b"")
        self.os_release = self.dir / "os-release"
        self.diagram = self.dir / "fig.drawio"
        self.diagram.write_text(drawio(("a", "far apart", 0, 0, 200, 40),
                                       ("b", "far apart", 0, 400, 200, 40)))

    def run_main(self, *args, pillow: object = None, latin=None, cjk=None,
                 os_release: str | None = None, uv: str | None = UV, probe=0, rerun=False):
        """Run main() with `pillow` as the importable PIL (None: not installed),
        `latin` and `cjk` as the font paths searched (default: fonts that
        exist), `os_release` as /etc/os-release (None: no such file), `uv` as
        what PATH finds (None: not installed), `probe` as the exit code of uv's
        trial import, and `rerun` saying whether this already is the rerun."""
        if os_release is not None:
            self.os_release.write_text(os_release)
        out, err = io.StringIO(), io.StringIO()
        probe_result = subprocess.CompletedProcess([], probe, "", "error: no network\n")
        modules = {"PIL": pillow, "PIL.ImageFont": getattr(pillow, "ImageFont", None),
                   "PIL.features": getattr(pillow, "features", None)}
        with mock.patch.dict(sys.modules, modules), \
                mock.patch.dict(os.environ), \
                mock.patch.object(overlap, "LATIN_FONTS", latin or (str(self.latin),)), \
                mock.patch.object(overlap, "CJK_FONTS", cjk or (str(self.cjk),)), \
                mock.patch.object(overlap, "OS_RELEASE", (str(self.os_release),)), \
                mock.patch.object(overlap.shutil, "which", return_value=uv), \
                mock.patch.object(overlap.subprocess, "run", return_value=probe_result) as run, \
                mock.patch.object(overlap.os, "execv", side_effect=Rerun) as execv, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop(overlap.RERUN_ENV, None)
            if rerun:
                os.environ[overlap.RERUN_ENV] = "1"
            try:
                code = overlap.main(list(args or [str(self.diagram)]))
            except Rerun:
                code = RERAN
            return Result(code, out.getvalue(), err.getvalue(),
                          execv.call_args_list, run.call_args_list)

    def missing(self, name):
        return (str(self.dir / name),)

    def test_missing_fonts_on_ubuntu_stop_with_the_apt_command(self):
        r = self.run_main(pillow=fake_pillow(), latin=self.missing("none.ttf"),
                          os_release='ID=ubuntu\nID_LIKE=debian\n')
        self.assertEqual(r.code, 3)
        self.assertIn("apt install fonts-dejavu-core fonts-droid-fallback", r.err)
        self.assertIn("Ask the user", r.err)
        self.assertEqual(r.out, "")

    def test_missing_fonts_on_alpine_stop_with_the_apk_command(self):
        r = self.run_main(pillow=fake_pillow(), cjk=self.missing("none.ttf"),
                          os_release='ID=alpine\n')
        self.assertEqual(r.code, 3)
        self.assertIn("apk add font-dejavu font-droid-nonlatin", r.err)
        self.assertNotIn("sudo", r.err)  # Alpine has no sudo by default

    def test_missing_fonts_on_an_unknown_system_name_the_fonts_and_where_they_are_looked_for(self):
        r = self.run_main(pillow=fake_pillow(), cjk=self.missing("none.ttf"))
        self.assertEqual(r.code, 3)
        self.assertIn("DejaVu Sans and Droid Sans Fallback", r.err)
        self.assertIn(str(self.latin), r.err)

    def test_a_distro_only_like_ubuntu_gets_the_apt_command(self):
        r = self.run_main(pillow=fake_pillow(), latin=self.missing("none.ttf"),
                          os_release='ID=elementary\nID_LIKE=ubuntu\n')
        self.assertIn("apt install", r.err)

    def test_single_quoted_os_release_values_are_understood(self):
        r = self.run_main(pillow=fake_pillow(), latin=self.missing("none.ttf"),
                          os_release="ID='debian'\n")
        self.assertIn("apt install", r.err)

    def test_missing_fonts_message_names_the_missing_one(self):
        r = self.run_main(pillow=fake_pillow(), cjk=self.missing("none.ttf"))
        self.assertIn("missing: Droid Sans Fallback", r.err)
        self.assertNotIn("missing: DejaVu Sans", r.err)

    def test_a_font_file_pillow_cannot_read_stops_with_exit_3(self):
        broken = self.dir / "broken.ttf"
        broken.write_bytes(b"")
        r = self.run_main(pillow=fake_pillow(), cjk=(str(broken),),
                          os_release='ID=ubuntu\nID_LIKE=debian\n')
        self.assertEqual(r.code, 3)
        self.assertIn(str(broken), r.err)
        self.assertIn("unknown file format", r.err)
        self.assertIn("apt install --reinstall fonts-dejavu-core fonts-droid-fallback", r.err)
        self.assertEqual(r.out, "")

    def test_pillow_built_without_freetype_counts_as_missing(self):
        r = self.run_main(pillow=fake_pillow(freetype=False))
        self.assertEqual(r.code, RERAN)

    def test_fonts_in_a_later_location_are_used(self):
        r = self.run_main(pillow=fake_pillow(), latin=self.missing("none.ttf") + (str(self.latin),))
        self.assertEqual(r.code, 0)

    def test_missing_pillow_reruns_the_script_under_uv(self):
        r = self.run_main()
        self.assertEqual(r.code, RERAN)
        self.assertEqual(r.probes[0].args[0][:len(UV_RUN)], UV_RUN)
        self.assertEqual(r.execv_calls,
                         [mock.call(UV, UV_RUN + ["python", str(SCRIPT), str(self.diagram)])])

    def test_old_pillow_without_getlength_counts_as_missing(self):
        r = self.run_main(pillow=fake_pillow(has_getlength=False))
        self.assertEqual(r.code, RERAN)

    def test_missing_pillow_without_uv_stops_with_exit_3(self):
        r = self.run_main(uv=None)
        self.assertEqual(r.code, 3)
        self.assertIn("not on PATH", r.err)
        self.assertIn(sys.executable, r.err)

    def test_uv_that_cannot_fetch_pillow_stops_with_exit_3(self):
        r = self.run_main(probe=1)
        self.assertEqual(r.code, 3)
        self.assertIn("error: no network", r.err)
        self.assertEqual(r.execv_calls, [])

    def test_missing_pillow_after_the_rerun_stops_instead_of_looping(self):
        r = self.run_main(rerun=True)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.probes, [])
        self.assertEqual(r.execv_calls, [])

    def test_overlapping_labels_are_reported_with_exit_1(self):
        self.diagram.write_text(drawio(("a", "first label", 0, 0, 200, 40),
                                       ("b", "second label", 20, 10, 200, 40)))
        r = self.run_main(pillow=fake_pillow())
        self.assertEqual(r.code, 1)
        self.assertIn("OVERLAP a × b", r.out)

    def test_labels_far_apart_pass_with_exit_0(self):
        r = self.run_main(pillow=fake_pillow())
        self.assertEqual(r.code, 0)
        self.assertIn("0 problem(s)", r.out)


if __name__ == "__main__":
    unittest.main()
