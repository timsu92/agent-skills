import shutil
import unittest

from .test_open_owner import CI
from .test_open_owner_outcome import Outcome

if CI or shutil.which("zsh"):
    class OutcomeFromZsh(Outcome, unittest.TestCase):
        shell, rc = "zsh", ".zshrc"
        ask = "read -q '?update? [y/n] '"
