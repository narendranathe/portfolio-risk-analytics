"""Build a single self-contained ES module from two reviewed source directories."""
import json
from pathlib import Path
import sys

src=Path(__file__).resolve().parent
settlement=Path(sys.argv[1])
target=Path(sys.argv[2])
files={"facts":src/"facts.json","model":src/"model.json","ontology":src/"ontology.json",
       "cases":settlement/"cases.json"}
assets={k:[(src/"web"/f).read_text(),t] for k,f,t in [
    ("/","index.html","text/html"),("/style.css","style.css","text/css"),("/app.js","app.js","text/javascript")]}
parts=["const "+k+"="+json.dumps(json.loads(p.read_text()),separators=(",",":"))+";" for k,p in files.items()]
parts.append("const assets="+json.dumps(assets)+";")
parts.extend(p.read_text() for p in (src/"engine.mjs",settlement/"replay.mjs",src/"web/worker.mjs"))
target.write_text("\n".join(parts))
