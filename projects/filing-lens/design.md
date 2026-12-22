# Which earnings figure was available that day?

[Interactive case study](https://narendranathe.github.io/case-studies/filing-lens/) · [Adjust the cost assumptions](https://narendranathe.github.io/case-studies/filing-lens/#estimate) · [Test run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/51125649071)

I found two figures for NVIDIA’s fiscal 2024 diluted earnings per share. Both were in annual reports. If I were rebuilding a screen from February 2024, only one would belong in it.

At ExponentHR I worked on keeping the right description attached to a historical payment when a label changed. The same question comes up in financial research. If the way a company presents a number changes, can I still reproduce the report an analyst saw last year? [Try the historical join example](https://narendranathe.github.io/impact/#rename)

## Who would use this?

Research analysts can reconstruct a historical screen. Finance teams can check which filing supports a number in a briefing.

## Keep two dates with every fact

The fiscal period identifies what the number describes. The filing date determines when the application may use it. I keep both dates and the original filing identifier.

```mermaid
flowchart TD
  A["SEC Companyfacts"] --> B["Python importer"]
  B --> C["Review and freeze facts"]
  D["Training examples"] --> E["Linear SVM weights"]
  F["Analyst or MCP client"] --> G["Classify the metric"]
  E --> G
  G -->|Ambiguous| H["Explain the hold"]
  G -->|Resolved| I["Choose the latest eligible filing"]
  C --> I
  I --> J{"Dates, units and sources agree?"}
  K["Metric definitions"] --> J
  J -->|No| H
  J -->|Yes| L["Calculate and return citations"]
```

A read-only API returns the value and its filing, or explains why it has to wait. An MCP client can request the same definitions and facts.

[Importer](ingest.py) · [Training](train.py) · [Ontology](ontology.json) · [Lookup policy](engine.mjs) · [Tests](tests.mjs)

## Engineering decisions

### Give a metric a precise meaning

The ontology links issuers, filings, facts, units and formulas. For free cash flow I subtract capital expenditures from operating cash only when both inputs agree on issuer, period, filing and unit. If one is absent, the result is withheld.

### Use a small classifier for six questions

I trained a linear support vector machine with scikit-learn to rank six metric intents. JavaScript loads the weights and applies the rules. A vector database would add another service for 117 facts with exact identifiers. For long footnotes, I’d evaluate document retrieval separately.

### Refresh once and serve many reads

A Python importer stages a candidate snapshot. After review, the edge worker serves it without calling the SEC or a paid language model for every question. The tradeoff is a deliberate refresh delay. The current snapshot supports dates through November 30, 2026.

### Give the agent narrow tools

The Model Context Protocol server exposes a metric definition, an annual fact lookup and a separate payment example. An assistant receives evidence and a status. The service accepts read-only requests and never runs generated SQL.

## What I measured

The date switch reproduces both published values and the pre-filing hold. The regression suite includes 46 checks on three companies. It covers known inputs and refusal cases. It cannot predict accuracy on arbitrary research questions.

I validated 72 responses across the shared filings and settlement API. They contained 75,312 decoded JSON bytes and used zero paid model calls. At six concurrent clients, the 24-response sample had a 100.44 ms p95. That includes the network. It does not measure worker CPU time.

[Original 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm) · [Later 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581025000023/nvda-20250126.htm) · [API measurements](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/projects/filing-lens/probe.json) · [Metric ontology](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/projects/filing-lens/ontology.json)

## How does request volume affect hosting?

With 15 million requests at 7 CPU ms each, the assumed plan would cost $5 + $1.50 in requests + $1.50 in CPU, or $8 per month. I would profile CPU before budgeting. Client latency includes network time.

An illustrative Cloudflare Workers Standard account starts at $5 monthly. Add $0.30 per million requests above 10 million and $0.02 per million CPU ms above 30 million. This model assumes only dynamic requests on a dedicated plan. It excludes ingestion, maintenance and other services. I have no invoice or CPU trace for this host. These are example costs. I did not measure financial savings.

A reviewed snapshot makes repeated reads inexpensive. The work I’d budget for next is checking new filings. If analysts needed intraday updates, the review schedule would be the first thing I’d change.

## Reproduce the result

Use Node.js 22.13 or newer. The snapshot and trained weights are included. The test suite runs offline.

```sh
git clone https://github.com/narendranathe/portfolio-risk-analytics.git
cd portfolio-risk-analytics
cd projects/filing-lens
node --test tests.mjs
```

Check for 46 passing tests. Try the three dates in the app and open each SEC filing to check the values.

## What I would test before deployment

A date is too coarse to decide whether a filing was public at 9 a.m. Before using this intraday, I’d store the acceptance timestamp and trading calendar. I’d also expand the tests to cover amended filings and missing tags before adding issuers.

## Public reference points

QuantConnect describes how a backtest can use information released after the simulated decision. I used the SEC’s Companyfacts data to see whether a cutoff date would prevent that mistake.

[QuantConnect research guide](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/research-guide) · [SEC data APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [Cloudflare pricing and examples](https://developers.cloudflare.com/workers/platform/pricing/)
