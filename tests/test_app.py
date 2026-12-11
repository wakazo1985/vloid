import unittest
from types import SimpleNamespace
from pathlib import Path
import app

class CoreTests(unittest.TestCase):
    def test_points(self):
        self.assertEqual(app.points([SimpleNamespace(x=.1,y=.2,z=.3,visibility=.9)]),
                         [{"x":.1,"y":.2,"z":.3,"visibility":.9}])
    def test_missing_visibility(self):
        self.assertNotIn("visibility", app.points([SimpleNamespace(x=0,y=0,z=0)])[0])
    def test_local_root(self):
        self.assertEqual(app.MODELS.parent, Path(app.__file__).resolve().parent)
    def test_ui_token(self):
        self.assertIn("__TOKEN__", (app.ROOT/"index.html").read_text(encoding="utf8"))
if __name__ == "__main__":
    unittest.main()
