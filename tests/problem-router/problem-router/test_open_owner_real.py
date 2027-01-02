"""open-owner-real/cases.py replaces settings in the home folder, so it has to refuse to run outside its container."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

CASES = pathlib.Path(__file__).with_name("open-owner-real") / "cases.py"


class CasesOutsideTheContainer(unittest.TestCase):
    def test_writes_nothing(self):
        with tempfile.TemporaryDirectory() as home:
            # Without git, tmux and claude on PATH it could not get further than this folder either.
            result = subprocess.run([sys.executable, str(CASES), "first_prompt"], env={"HOME": home, "PATH": home},
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 1)
            self.assertIn("run.sh", result.stderr)
            self.assertEqual(list(pathlib.Path(home).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
