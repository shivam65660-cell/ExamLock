"""Unit tests for the standalone Google Forms responder URL validator."""
import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "validate_form_url.py"
spec = importlib.util.spec_from_file_location("validate_form_url", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


class ResponderUrlTests(unittest.TestCase):
    def test_accepts_published_responder_link(self):
        ok, _ = module.validate("https://docs.google.com/forms/d/e/1FAIpQLScExample/viewform?usp=sf_link")
        self.assertTrue(ok)

    def test_rejects_editor_link(self):
        ok, _ = module.validate("https://docs.google.com/forms/d/1FAIpQLScExample/edit")
        self.assertFalse(ok)

    def test_rejects_non_google_host(self):
        ok, _ = module.validate("https://attacker.example/forms/d/e/abc/viewform")
        self.assertFalse(ok)

    def test_rejects_plain_http(self):
        ok, _ = module.validate("http://docs.google.com/forms/d/e/abc/viewform")
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
