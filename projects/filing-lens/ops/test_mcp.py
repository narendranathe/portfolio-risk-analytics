import asyncio
import sys
import json
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def result(r):
    assert not r.isError, r
    return r.structuredContent or json.loads(r.content[0].text)

async def check():
    config=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name('tools_server.py'))])
    async with stdio_client(config) as streams, ClientSession(*streams) as s:
        await s.initialize()
        assert len((await s.list_tools()).tools)==3
        assert result(await s.call_tool("metric_contract",{}))["metrics"]["fcf"]["requires"]==["cash","capex"]
        params=dict(ticker="NVDA",year=2024,metric="diluted eps",as_of="2024-02-20")
        assert result(await s.call_tool("annual_fact",params))["status"]=="hold"
        params["as_of"]="2024-02-21"
        assert result(await s.call_tool("annual_fact",params))["value"]==11.93
        assert result(await s.call_tool("inspect_batch",{"scenario":"offset"}))["result"]["groups"]["B-071/USD"]["short"]==14000
        assert (await s.call_tool("inspect_batch",{"scenario":"invalid"})).isError
        print("MCP integration passed")
asyncio.run(check())
