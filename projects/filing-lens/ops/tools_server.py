"""Read-only stdio tools for an analyst's MCP client. No free-form URLs."""
from urllib.parse import urlencode
from urllib.request import urlopen
from typing import Literal
from mcp.server.fastmcp import FastMCP
import json

ORIGIN='https://financial-data-lab.narendranath9.chatgpt.site'
app=FastMCP("Financial Data Lab")

def read(path, **params):
    with urlopen(ORIGIN+path+'?'+urlencode(params),timeout=12) as r:
        if not r.url.startswith(ORIGIN+'/'):
            raise ValueError("Off-domain redirect")
        return json.loads(r.read(64000))

@app.tool()
def annual_fact(ticker:Literal["NVDA","AAPL","MSFT"], year:int, as_of:str, metric:str) -> dict[str,object]:
    """Read a supported annual fact known through the cutoff day. Cite the returned filing and unit.
    On hold, explain the reason without supplying an estimate. Use only public metric names.
    """
    if len(metric)>100 or not 2023<=year<=2026 or len(as_of)!=10:
        raise ValueError("Invalid metric or date")
    return read("/api/filings",ticker=ticker,year=year,asOf=as_of,query=metric)

@app.tool()
def inspect_batch(scenario:Literal["offset","conflict","retry","currency","clear"]) -> dict[str,object]:
    """Replay a simulated payout case. Report the affected merchants and avoid double counting."""
    return read("/api/settlement",case=scenario)

@app.tool()
def metric_contract() -> dict[str,object]:
    """Look up the XBRL concepts, units and formula approved for research."""
    return read("/api/ontology")

if __name__=="__main__":
    app.run()
