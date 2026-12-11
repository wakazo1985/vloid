import unittest
from auto_generate import scope_args, ALLOWED
class AgentScopeTests(unittest.TestCase):
    def test_no_attach(self):
        self.assertNotIn("attach_open_vroid",ALLOWED)
        with self.assertRaises(ValueError):
            scope_args("attach_open_vroid",{},"test")
    def test_native_paths(self):
        self.assertEqual(scope_args("save_as",{"filename":"../bad"},"job")["filename"],"job.vroid")
        self.assertEqual(scope_args("export_vrm",{"filename":"bad","version":0},"job")["version"],1)
    def test_no_confirm_attached(self):
        self.assertFalse(scope_args("create_from_menu",{"confirm_attached":True},"job")["confirm_attached"])
if __name__=="__main__":
    unittest.main()
