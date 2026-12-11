"""Validate every MCP request against the actual session's published input schema."""
import json,time,uuid
from detail_diagnostics import record,error
from pathlib import Path
from contextlib import asynccontextmanager

@asynccontextmanager
async def logged_session(toolset,log):
    ident=uuid.uuid4().hex
    record(log,call_id=ident,tool="session",status="session_starting")
    try:
        async with toolset:
            record(log,call_id=ident,tool="session",status="session_open")
            yield toolset
    except BaseException as exc:
        record(log,call_id=ident,tool="session",status="session_failed",**error(exc));raise
    else:record(log,call_id=ident,tool="session",status="session_closed")

class CheckedSession:
    def __init__(self,call,tools,catalog,log):
        from jsonschema import validators
        self.call=call;self.log=Path(log);self.schemas={}
        self.catalog={r["name"]:r for r in catalog["tools"]}
        for tool in tools:
            name=tool.name
            if name in self.schemas:raise RuntimeError("Duplicate MCP tool: "+name)
            schema=tool.model_dump(by_alias=True).get("inputSchema")
            if not isinstance(schema,dict):raise RuntimeError("Missing MCP input schema: "+name)
            validator=validators.validator_for(schema)
            validator.check_schema(schema)
            self.schemas[name]=validator(schema)
        missing=set(self.catalog)-set(self.schemas)
        if missing:raise RuntimeError("Pinned MCP tools missing: "+", ".join(sorted(missing)))
    @classmethod
    async def connect(cls,toolset,root,log):
        record(log,tool="list_tools",status="connecting")
        try:
            catalog=json.loads((Path(root)/"docs/03-tool-catalog.json").read_text(encoding="utf8"))
            instance=cls(toolset.direct_call_tool,await toolset.list_tools(),catalog,log)
            record(log,tool="list_tools",status="connected",tool_count=len(instance.schemas))
            return instance
        except BaseException as exc:
            record(log,tool="list_tools",status="connection_failed",**error(exc));raise
    def record(self,entry):
        record(self.log,**entry)
    async def __call__(self,name,args):
        start=time.monotonic()
        entry={"call_id":uuid.uuid4().hex,"arguments":args,"tool":name,"keys":sorted(args) if isinstance(args,dict) and all(isinstance(k,str) for k in args) else [],"status":"rejected"}
        try:
            if name not in self.catalog or name not in self.schemas:raise ValueError("Unknown MCP tool")
            if not isinstance(args,dict) or not all(isinstance(k,str) for k in args):raise ValueError("Invalid argument object")
            pinned=self.catalog[name]["parameters"]
            unknown=set(args)-{p["name"] for p in pinned}
            missing={p["name"] for p in pinned if p["required"]}-set(args)
            if unknown or missing:raise ValueError("MCP arguments differ from pinned catalog: missing="+str(sorted(missing))+" unknown="+str(sorted(unknown)))
            # Reject non-JSON numbers and objects before passing to the SDK.
            json.dumps(args,allow_nan=False)
            self.schemas[name].validate(args)
        except Exception as exc:
            entry.update(error(exc));self.record(entry);raise
        entry["status"]="sent";self.record(entry)
        try:
            result=await self.call(name,args)
        except BaseException as exc:
            self.record({**entry,"status":"failed",**error(exc),"seconds":round(time.monotonic()-start,3)})
            raise
        self.record({**entry,"status":"returned","response":result,"seconds":round(time.monotonic()-start,3)})
        return result
