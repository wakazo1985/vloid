import asyncio,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from checked_mcp import CheckedSession
from jsonschema.exceptions import ValidationError

class Tool:
    def __init__(self,name,schema):self.name=name;self.schema=schema
    def model_dump(self,by_alias=False):return {"inputSchema":self.schema}

class CheckedTests(unittest.TestCase):
    def test_runtime_validates_nested_types_and_logs(self):
        with tempfile.TemporaryDirectory() as d:
            log=Path(d)/"calls.jsonl";sent=[]
            async def call(name,args):
                sent.append((name,args));return {"ok":True}
            schema={"type":"object","properties":{"changes":{"type":"array","items":{"type":"object","required":["id","value"],"properties":{"id":{"type":"string"},"value":{"type":"number"}}}}},"required":["changes"]}
            catalog={"tools":[{"name":"set_parameters","parameters":[{"name":"changes","required":True}]}]}
            c=CheckedSession(call,[Tool("set_parameters",schema)],catalog,log)
            async def check():
                self.assertEqual(await c("set_parameters",{"changes":[{"id":"x","value":.5}]}),{"ok":True})
                with self.assertRaises(ValidationError):await c("set_parameters",{"changes":[{"id":"x","value":"invalid"}]})
                with self.assertRaises(ValueError):await c("set_parameters",{"changes":[],"extra":1})
                with self.assertRaises(ValueError):await c("set_parameters",{})
                with self.assertRaises(ValueError):await c("unknown",{})
                with self.assertRaises(ValueError):await c("set_parameters",{"changes":[{"id":"x","value":float("nan")}]})
            asyncio.run(check())
            self.assertEqual(len(sent),1)
            rows=[json.loads(x) for x in log.read_text().splitlines()]
            self.assertEqual([x["status"] for x in rows],["sent","returned"]+["rejected"]*5)
    def test_missing_tool_fails_before_call(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,"Pinned MCP tools missing"):
                CheckedSession(None,[],{"tools":[{"name":"x","parameters":[]}]},Path(d)/"log")
    def test_transport_failure_logged(self):
        with tempfile.TemporaryDirectory() as d:
            log=Path(d)/"log"
            async def call(name,args):raise RuntimeError("native failed")
            c=CheckedSession(call,[Tool("get_status",{"type":"object"})],{"tools":[{"name":"get_status","parameters":[]}]},log)
            with self.assertRaises(RuntimeError):asyncio.run(c("get_status",{}))
            self.assertEqual(json.loads(log.read_text().splitlines()[-1])["status"],"failed")
if __name__=="__main__":unittest.main()
