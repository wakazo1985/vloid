import unittest
from pathlib import Path
import seethrough_adapter as a
class SeeThroughTests(unittest.TestCase):
    def test_official_cli(self):
        cmd = a.command(Path("example.png"), Path("result"))
        self.assertEqual(cmd[1], "inference/scripts/inference_psd.py")
        self.assertIn("--save_to_psd",cmd)
        self.assertIn("--group_offload",cmd)
    def test_refuse_outside_output(self):
        with self.assertRaises(ValueError):
            a.run(a.ROOT/"x.png", a.ROOT/"outside")
if __name__ == "__main__":
    unittest.main()
