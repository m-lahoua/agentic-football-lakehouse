# Project Scope

**Agentic Football Data Lakehouse | Master 2 — Big Data**

## 1. Project goal

football data platform that creates interactive dashboards and charts from user requests in natural language.

A user can ask to see league standings, compare teams, analyze scoring trends, or explore football results for a country, competition or season. If the required data is already available, the platform uses it. If not, it automatically collects and prepares the missing data from supported sources before completing the analysis.

The project includes a traditional pipeline without agents, an agentic pipeline, and an evaluation of their performance, quality and cost.

## 2. Data sources and boundaries

The two selected sources are:

- **OpenLigaDB:** REST API providing JSON football data.
- **FootballCSV / OpenFootball:** historical football data in CSV format.

The initial verified dataset is the 2019/2020 Bundesliga season. The platform must support other competitions and seasons where the registered sources and data mappings allow it.

The main analytical scope is countries, competitions, seasons, teams, matches and results. Statistics such as possession, shots, xG and detailed player performance are not part of the initial scope. The platform must report unavailable or incomplete data rather than invent it.

See [data_study.md](./data_study.md) for source coverage, data analysis and verified findings.

## 3. System architecture

The platform has two main parts: data engineering and data analytics. The Lakehouse connects them.

```mermaid
flowchart LR
    S["Football data sources"] --> I["Ingestion"]
    I --> B["Bronze: raw data"]
    B --> T["Quality and transformation"]
    T --> V["Silver: verified data"]
    V --> G["Gold: analytical data"]
    V --> C["Metadata catalog"]
    G --> C
    U["User / React dashboard"] <--> A["FastAPI / Analytics Agent"]
    A --> C
    A --> Q["Spark SQL"]
    Q --> V
    Q --> G
    A -- "Missing or stale data" --> E["Engineering Agent"]
    E --> I
    E --> T
    E --> G
    E -- "Data readiness" --> A
```

### Data engineering and Lakehouse

- **Ingestion:** collect from both sources using reusable connectors. Support full and incremental ingestion, scheduled and on-demand runs, checkpoints, retries and duplicate prevention.
- **Bronze:** preserve original data, source information, retrieval history and raw versions.
- **Quality and transformation:** inspect schemas, detect missing or invalid values, normalize records, resolve team and competition identities, remove duplicates and integrate sources. Quarantine unresolved problems instead of silently changing records.
- **Silver:** store the clean, integrated and verified football data.
- **Gold:** generate analysis-ready facts, aggregations and at least three football KPIs, such as win rates, points and scoring averages.
- **Metadata catalog:** track supported sources, available data, schemas, coverage, freshness, quality, lineage and published table versions. Only verified versions are ready for analytics.

The full table schemas, mappings, quality rules, KPI registry and publication rules are defined in [contracts.md](./contracts.md).

### Data analytics and application

- **Query service:** execute validated, read-only Spark SQL against the appropriate verified data versions.
- **Backend API:** accept analytical requests, expose catalog information, manage background execution, return progress and deliver verified results.
- **Frontend:** provide a natural-language input, optional football filters and an interactive React/Plotly dashboard. Render the charts, KPI cards and tables returned by the backend. Display progress, data sources, coverage, freshness and clear error or partial-result states.
- **Dynamic dashboards:** select metrics, aggregation and visualization according to the request. Use a structured dashboard specification, not generated frontend code. Users can request a single chart or a complete dashboard.

API endpoints, SQL/result rules and dashboard formats are defined in [contracts.md](./contracts.md).

## 4. The two agents

Both agents use real tools to interact with the platform. They observe data and metadata, plan actions, execute tools, verify results and stop when the objective is reached or their budget is exhausted.

### Data Engineering Agent

Its goal is to make the required data available and ready for analytics. It selects supported sources, checks existing coverage, determines whether full or incremental ingestion is needed, and invokes the appropriate ingestion, profiling, quality, transformation and refresh tools. It detects schema changes and proposes safe corrections. It verifies publication before reporting completion, or reports remaining gaps and failures.

### Data Analytics Agent

Its goal is to answer the user's request using verified data. It identifies the scope and KPIs, checks catalog availability, requests engineering work if needed, generates or selects SQL, verifies query results and builds the dashboard specification.

### Cooperation

1. The Analytics Agent resolves the user's request and checks the catalog.
2. If the data is ready, it runs the analysis directly.
3. If data is missing, stale or incomplete, it sends a request to the Engineering Agent.
4. The Engineering Agent collects, processes and validates the required data, then returns the outcome.
5. The Analytics Agent rechecks availability and completes the analysis, or explains the remaining limitation.

Agents make decisions; deterministic Python, Airflow, PySpark and SQL tools perform the actual operations. Restrict agents to approved tools, enforce time/token/retry budgets, require human approval for risky changes, and never execute unrestricted generated code.

Agent communication, state, tools, verification and failure handling are defined in [contracts.md](./contracts.md).

## 5. Technology stack

| Component | Technology |
|---|---|
| Data ingestion | Python, REST API and CSV |
| Processing and analytics | Apache Spark, PySpark, Spark SQL |
| Storage | MinIO or persistent local storage |
| Open Table Format | Delta Lake |
| Pipeline orchestration | Apache Airflow |
| Agent orchestration | LangGraph |
| LLM | Configurable local or API-based model |
| Metadata and operational state | Persistent catalog and job/request state |
| Backend | FastAPI, Pydantic |
| Frontend | React, TypeScript, Plotly |
| Monitoring | Structured logs, Python/Spark metrics, resource statistics |
| Testing and deployment | Pytest, Docker Compose |

Use compatible dependency versions, shared environment configuration and persistent storage. Installation and execution instructions belong in the [repository README](../README.md). No paid service is required.

## 6. Traditional baseline

Build a working non-agentic version using the same connectors, tables, transformations, quality rules and query engine.

The baseline uses predefined rules, parameterized workflows and SQL templates. The agentic version chooses actions and analytical queries dynamically. Both must produce correct results and collect comparable metrics. The baseline makes no LLM calls.

## 7. Lakehouse capabilities and optimization

Compare the main Open Table Formats (Delta Lake, Iceberg, Hudi and Paimon) and justify the choice of Delta Lake. Demonstrate table creation, inserts, updates/upserts, schema evolution, partitioning, version history, time travel and compaction (where supported).

Implement and evaluate two optimization strategies:

1. **Storage optimization:** compact small Delta files and measure the impact on processing time, storage and resources. If the runtime cannot compact files, use and evaluate partitioning instead.
2. **LLM optimization:** give agents only the metadata relevant to the current task instead of the full catalog. Measure token usage, cost, speed and result quality.

## 8. Monitoring and benchmarks

Track ingestion, processing, data quality, storage, SQL, agent actions, human interventions, resource usage and LLM costs. Keep recorded measurements linked to requests, runs and data versions.

Perform three benchmarks:

| Benchmark | Comparison | Evaluation |
|---|---|---|
| Lakehouse performance | Parquet vs Delta Lake vs optimized Delta Lake | Write, full/filtered read, aggregation and incremental insertion time; file count, storage, CPU and peak memory |
| Traditional vs agentic | Rule-based pipeline vs agent-controlled pipeline | Processing time, success rate, errors detected/corrected, human interventions, resources and cost per successful task |
| LLM optimization | Full metadata vs relevant metadata | Tokens, latency, model/tool calls, correctness, success rate and cost |

For the second benchmark, use at least three scenarios, including duplicates, missing or invalid scores, schema changes, SQL generation or missing competition data. Both approaches must use the same data and tasks. Define success criteria in advance, repeat measurements, verify equivalent results and record failures and optimization overhead. Use labeled synthetic data for controlled tests if needed.

Benchmark schemas, measurement units and cost definitions are in [contracts.md](./contracts.md).

## 9. Functional validation

At minimum, demonstrate these three end-to-end tests:

1. **Existing data:** a user request generates a correct chart or dashboard without triggering ingestion.
2. **Missing data:** the two agents cooperate to ingest, validate and publish the required data, then complete the dashboard.
3. **Incremental update:** an updated match changes the expected KPIs without creating duplicates; replaying the update preserves the correct result.

Also validate source integration, quality failures, unsupported requests, unsafe SQL, agent limits and the traditional baseline. Shared examples and expected results are in [tests/fixtures/README.md](../tests/fixtures/README.md).

## 10. Final deliverables

- Functional platform with both agents, traditional baseline, three Lakehouse layers, dynamic dashboards and monitoring.
- Git repository with source code, configuration, deployment instructions, automated tests, benchmark scripts and CSV/JSON benchmark results.
- A 12–20 page technical and scientific report covering the problem, football data, related work, architecture, technology choices, Lakehouse, agents, optimizations, experimental protocol, all three benchmark results, comparison, limitations and references. Related work must include at least five relevant scientific references, supported by official technical documentation.
- A presentation of 10–15 slides and a working demonstration (20-minute defense, including discussion).

These requirements follow the academic brief, `projet_m2_bigdata.pdf`. The project is complete when the platform works end to end, the required tests and benchmarks are reproducible, and the results and costs are documented honestly.
