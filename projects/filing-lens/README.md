# Filing Lens

[Why I chose this design](design.md) · [Step through the example](https://narendranathe.github.io/case-studies/filing-lens/) · [Estimate the cost](https://narendranathe.github.io/case-studies/filing-lens/#estimate)

Suppose you’re trying to reproduce a stock screen from February 2024. You look up NVIDIA’s diluted earnings per share and find $11.93 in one annual report and $1.19 in another. Both refer to fiscal 2024. A stock split explains the difference, but only one of those reports existed in February.

I built Filing Lens so you can ask for a number as of a particular day and go straight to the SEC filing that supports it. Try moving the cutoff back one day from February 21, 2024. There’s no eligible annual filing yet, so the tool waits.

[Open the research tool](https://financial-data-lab.narendranath9.chatgpt.site/) · [Read an API answer](https://financial-data-lab.narendranath9.chatgpt.site/api/filings?ticker=NVDA&year=2024&asOf=2024-02-21&query=eps) · [Test run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/50835258877) · [Data refresh](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/50833696727)

| Information available through | FY2024 diluted EPS | Reason |
| --- | --- | --- |
| February 20, 2024 | Hold | The selected annual filing had yet to appear |
| February 21, 2024 | $11.93 | [Original 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/0001045810-24-000029-index.html) |
| February 26, 2025 | $1.19 | [Later comparative](https://www.sec.gov/Archives/edgar/data/1045810/000104581025000023/0001045810-25-000023-index.html) after the [ten-for-one split](https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-First-Quarter-Fiscal-2025/) |

The underlying period ends January 28, 2024 in both filings. Overwriting the first value would change what a historical screen sees. This tool selects reported values. A return model would also need consistent price adjustments, precise acceptance timestamps and trading calendars.

[![Filing Lens demo frame](https://narendranathe.github.io/static/demos/filings.webp)](https://narendranathe.github.io/static/demos/filings.mp4)

[22-second recording](https://narendranathe.github.io/static/demos/filings.mp4) · [Case study](https://narendranathe.github.io/case-studies/#filings) · [Portfolio](https://narendranathe.github.io/)

## Flow of evidence

```mermaid
flowchart TD
  S[SEC Companyfacts] --> V[CI validates annual observations]
  V --> R[Review candidate and hashes]
  R --> P[Versioned evidence pack]
  C[Web or MCP client] --> A[Read-only API]
  A --> M[TF-IDF and linear SVM]
  M -->|Uncertain| H[Hold for review]
  M --> O[Metric ontology]
  O --> T[Filter by issuer, period and filing date]
  P --> T
  T -->|Conflict or missing| H
  T --> D[Read fact or subtract compatible inputs]
  D --> E[Citations and tool trace]
```

The [ontology](ontology.json) maps fiscal observations to US GAAP tags, units and a formula. A small supervised classifier routes short English metric questions to six intents. The orchestrator chooses a fact lookup or same-filing arithmetic and returns accession-level evidence. The classifier has no authority to invent values. The tool interface supports AI agents through MCP. There is no generative model call on this path.

For example, [Apple FY2025](https://financial-data-lab.narendranath9.chatgpt.site/api/filings?ticker=AAPL&year=2025&asOf=2025-11-01&query=fcf) gives $111.482B of operating cash less $12.715B of property and equipment purchases, or $98.767B under this lab’s free cash flow definition. Both facts share an accession, unit, issuer and period.

## Reproduce

From this directory use Python 3.11+ and Node 22.13+.

```sh
node --test tests.mjs
python3 -m venv .venv
. .venv/bin/activate
pip install scikit-learn==1.8.0 mcp==1.27.2
python train.py
node --test tests.mjs
python ops/test_mcp.py
```

Use a stdio client with the virtual environment Python executable and the absolute path to [tools_server.py](ops/tools_server.py) as its single argument. The three tools are `metric_contract`, `annual_fact` and `inspect_batch`. The third invokes [Settlement Control](https://github.com/narendranathe/fraud-detection-ml-platform/tree/main/projects/settlement-control). Only public data and listed examples belong in URLs.

### Endpoints

| GET path | Contract |
| --- | --- |
| [/api/health](https://financial-data-lab.narendranath9.chatgpt.site/api/health) | Release, date ceiling and counts |
| [/api/ontology](https://financial-data-lab.narendranath9.chatgpt.site/api/ontology) | Approved metric definitions |
| [/api/filings](https://financial-data-lab.narendranath9.chatgpt.site/api/filings?ticker=MSFT&year=2025&asOf=2025-08-01&query=net+income) | ticker, fiscal end year, inclusive asOf date and short query. Inspect status before using a value |
| [/api/settlement](https://financial-data-lab.narendranath9.chatgpt.site/api/settlement?case=offset) | A named fixture. Choose offset, retry, conflict, currency or clear |

## Release, monitoring and recovery

1. Run [the ingest workflow](https://github.com/narendranathe/portfolio-risk-analytics/actions/workflows/filing-lens.yml) or `python ingest.py --through 2026-11-30`. The importer throttles requests to three [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) company endpoints. A failure leaves the prior pack untouched. The data owner reviews changed accessions, CIKs, tags, units, conflicts and source hashes before replacing [facts.json](facts.json). Change the date ceiling in the UI and tests with any extension.
2. Test the pack and [model](model.json). The 46 checks include 30 hand-written routing probes and one pass over all 117 observations. They are regression checks. They cannot estimate performance on arbitrary analyst questions.
3. Build with `python build.py /path/to/settlement-control worker.mjs` using [the matching settlement release](https://github.com/narendranathe/fraud-detection-ml-platform/tree/99d15b9f03a9912d763d4fd855710e0e0e4ea1f3/projects/settlement-control). Deploy the generated ESM worker as a unit. The public edge service has no write endpoint, credentials or runtime SEC dependency. The build uses a single reviewed snapshot. GitHub CI cannot change the live pack.
4. Verify the health contract, original and comparative EPS, a pre-filing hold, and merchant-level invariants. The [acceptance suite](ops/) uses an MCP client, bounded HTTP probes, mobile checks and two real screen recordings. On incorrect citations or mismatched outcomes, withdraw the release, redeploy the preceding verified bundle and re-run these checks. A first-release failure requires taking the route offline until verified. Monitoring is on release and on demand.

## Usage and cost

The [public run](probe.json) validated 72 read-only responses, 75,312 decoded JSON bytes and zero paid model calls. Across 24 requests per setting, client-side p95 was 195.87 ms at concurrency 1, 107.57 ms at 3 and 100.44 ms at 6. Requests include network and TLS from one runner. Warm-up and geography affect the result. This sample cannot establish a sustained throughput or availability guarantee.

For a comparable self-managed deployment, [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/) lists $0.30 per extra million requests on Standard. If all 72 requests were above the allowance, their request-only cost would be about $0.000022. This excludes base fees, CPU, CI, transfer and any hosting platform charges. It is an illustrative estimate. Actual hosting invoices and business savings are unknown.

### Isolated scalability test

I also ran the same worker module in-process with a mix of six scenarios, including a pre-filing hold, a derived metric and a quarantined payout. Each configuration ran three trials of 24,000 validated calls after warming each worker with 600 calls. There was no network traffic.

| Worker threads | Median calls per second | Relative to one |
| --- | ---: | ---: |
| 1 | 22,967 | 1.00× |
| 2 | 39,796 | 1.73× |
| 4 | 64,145 | 2.79× |

[Raw results](scaling.json) · [Benchmark](bench.mjs). After building the module, run `node bench.mjs worker.mjs` with Node 24.24.0. This measures parsing, routing, calculations, serialization and response validation on a single machine. It excludes TLS, network, cloud scheduling, database I/O and external models. Using four workers improved throughput less than fourfold. CPU profiling and network tests under a realistic request mix would be needed before choosing capacity.

## Coverage and limits

The pack covers annual periods ending 2023–2026 for NVDA, AAPL and MSFT filed through November 30, 2026. Missing XBRL mappings for NVIDIA revenue and property purchases prevent those answers. The filing-day cutoff ignores intraday availability. There is no advice, trading signal or real-time feed. For a larger universe, index observations by issuer, period, tag and filing day and retain source vintages. Measure the query plan and refresh cost before scaling.
