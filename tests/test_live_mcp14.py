"""Exercise the actual pinned MCP SDK transport and JSON Schema extraction."""
import asyncio,json,tempfile,unittest,sys,os
from pathlib import Path
from checked_mcp import CheckedSession

SERVER="""from mcp.server.fastmcp import FastMCP
mcp=FastMCP('fixture')
@mcp.tool()
def echo(value: int) -> dict:
    return {'value':value}
if __name__=='__main__':mcp.run()
"""
class LiveTransport(unittest.TestCase):
    def test_live_schema_and_response(self):
        from fastmcp.client.transports import StdioTransport
        from pydantic_ai.mcp import MCPToolset
        from jsonschema.exceptions import ValidationError
        async def run(root):
            server=root/"server.py";server.write_text(SERVER,encoding="utf8")
            (root/"docs").mkdir()
            (root/"docs/03-tool-catalog.json").write_text(json.dumps({"tools":[{"name":"echo","parameters":[{"name":"value","required":True}]}]}),encoding="utf8")
            toolset=MCPToolset(StdioTransport(command=os.environ.get('VLOID_TEST_SERVER_PYTHON',sys.executable),args=[str(server)],keep_alive=False),tool_error_behavior="error",read_timeout=60)
            async with toolset:
                call=await CheckedSession.connect(toolset,root,root/"audit.jsonl")
                with self.assertRaises(ValidationError):await call("echo",{"value":"invalid"})
                result=await call("echo",{"value":42})
                self.assertIn("42",str(result))
            records=[json.loads(x) for x in (root/"audit.jsonl").read_text().splitlines()]
            self.assertEqual([x["status"] for x in records],["connecting","connected","rejected","sent","returned"])
        with tempfile.TemporaryDirectory() as d:asyncio.run(run(Path(d)))
if __name__=="__main__":unittest.main()
