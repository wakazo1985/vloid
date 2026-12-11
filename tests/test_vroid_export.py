import unittest
from vroid_export import batch_for
class NativeBatchTests(unittest.TestCase):
    def test_uses_native_api(self):
        b = batch_for("sample")
        self.assertEqual([x["name"] for x in b][-2:],["save_as","export_vrm"])
        self.assertEqual(b[-2]["arguments"]["filename"],"sample.vroid")
        self.assertEqual(b[-1]["arguments"]["expected_model"],"$model")
        self.assertNotIn("attach_open_vroid",[x["name"] for x in b])
if __name__ == "__main__":
    unittest.main()
