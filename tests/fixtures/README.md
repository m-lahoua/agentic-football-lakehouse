# Synthetic Harbour League

Every file here is independently created test data. The three published fixtures describe Beacon Athletic (CSV alias Beacon), Quay Town and Ferry Club. The two played matches finished 2–1 and 0–0. The April 15 fixture has a blank CSV score and the API finished flag is false. The April 10 cutoff has two eligible matches, three goals, one home win and one draw. Beacon has four sporting points, one clean sheet and a 50% win rate. Quay has one point. The scoreless event in match two is quarantined. The future match contributes no team facts.

| Directory | How to use it |
|---|---|
| raw | JSON, CSV, alternate Matchday header and a changed CSV version. The changed version is a separate replay scenario in which a score conflicts. |
| bronze | Validate observation envelopes, exact stored byte hashes, retrieval links and source-specific checkpoints. Replaying the unchanged blob preserves observation IDs. |
| silver | JSON row arrays named after physical tables. quarantine.json belongs to quarantine.records. The event sample contains the flagged event. |
| gold | Hand-checked facts and cutoff aggregates. Beacon and Quay have two played matches each through April 10. Ferry has no eligible matches. League goals count each match once. |
| catalog | Per-scope availability and quality responses. Published checkpoint references resolve to the immutable evidence in `bronze/checkpoints.json`. Combine ready and missing for a multi-edition request. |
| agents | Engineering request, terminal outcomes, jobs awaiting execution or approval, and an unchanged-file ingestion result with an empty checkpoint list. |
| dashboards | Verified result and descriptor-based dashboard, single chart, empty scalar and intentionally invalid chart. |
| api | Request branches, accepted, progress and completed responses, and an approval request for a reviewed alias. |
| monitoring | Baseline/agentic usage and illustrative records for each benchmark. All measurements in these files are synthetic placeholders. |

Members 1 and 2 can use the original and changed CSV manifests and checkpoints to exercise the Bronze receipt and checkpoint update for the same file key. The ingestion contract tests also cover a 34-matchday season and targeted round updates. Member 2 uses raw bytes and observation links to test Silver and catalog publication. Member 3 can serve the query and dashboard examples from memory. Member 4 can use the Silver rows immediately and the API and dashboard JSON for renderer development.

Use the [local verification workflow](../../README.md#verify-locally-after-pulling-or-before-merging) to run the suite and load the synthetic Delta tables. The loader uses a unique scratch namespace by default. Add `--contract-names` to register the exact qualified names, such as `silver.matches`, when those names are free. The loader refuses to replace existing tables. The printed run ID can be passed to `--existing-run` to register the same files again after Spark restarts.

The local-source test reads `openligadb_samples/bundesliga_sample.json` and `openfootball_samples/bundesliga_sample.csv` relative to the repository root. It also recognizes those paths under `initial data study/`, where the ingestion branch keeps the samples. The test skips if the files are absent. To verify local copies, set `BUNDESLIGA_JSON_PATH` and `BUNDESLIGA_CSV_PATH` explicitly. Use an English time locale for the verifier. The fixtures in this directory are synthetic.

Delta 4.5.0’s parser drops native named and positional SQL markers on Spark 4.3.0. For approved fixed templates, validate `TemplateParameters`, expose the values as a typed one-row temporary view, and reference it from static SQL in the same session as the verified table versions. Keep the values out of the SQL text and use the underlying data tables for authorization and version references. See [the Delta parser issue](https://github.com/delta-io/delta/issues/7640).
