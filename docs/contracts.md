# Shared contracts

The four module owners import the same Python definitions from `backend.contracts`. Version **1.0.0** covers the Lakehouse tables, control plane, query results and browser transport. The baseline and agentic paths share the same verified editions, KPI registry and result contracts. No service needs to start to import the models.

## Sources and verified scope

The local comparison covers DE, competition `de-bundesliga-1`, season `de-bundesliga-1:2019`. OpenLigaDB uses shortcut bl1, season 2019 and native edition ID 4362. The acquisition sources are the OpenLigaDB JSON REST API and FootballCSV exports of OpenFootball. Their upstream historical independence remains unverified. The study reports OpenLigaDB under ODbL 1.0 and FootballCSV/OpenFootball under CC0. Preserve attribution and verify redistribution terms before sharing real or derived records. Repository fixtures are independently created.

| Input | Bytes | SHA-256 |
|---|---:|---|
| bundesliga_sample.json | 599484 | 184aa074e73a36f01dc9506e8792412e85c82cf5a12ae299a4b0c2b5ac1c3f16 |
| bundesliga_sample.csv | 16667 | 405099f578a3c9c5966545eeba525d40574c225379e8453190f3159c160b8061 |

Each file contains 306 fixtures. Four reviewed aliases increase matched pairings from 182 to 306. All score pairs, matchdays and local dates agree. Each of 18 clubs played 34 times across 34 matchdays. The initial import represents 612 source observations and 306 canonical fixtures. The two perspectives per fixture yield 612 team facts. The 982 goals produce 123 home wins, 115 away wins and 68 draws. All 234 team KPI comparisons agree. Bayern recorded 26 wins, four draws, four losses, 100 goals for, 32 against and 82 sporting points. The JSON has 306 after-90-minute and 306 half-time results. Eleven unattributed 0–0 events and one event exceeding the final score account for the 994 raw event records.

| Scoped CSV alias | Registered API spelling | Native ID |
|---|---|---:|
| Bayern München | FC Bayern München | 40 |
| Bor. Mönchengladbach | Borussia Mönchengladbach | 87 |
| TSG 1899 Hoffenheim | TSG Hoffenheim | 175 |
| Werder Bremen | SV Werder Bremen | 134 |

The remaining 14 names agree exactly in this edition. The local verifier resolves all 18 against the local JSON and freezes seed slots using `de:registry:club-{native}`. Future native IDs and aliases attach to issued IDs. Synthetic club slots use a separate namespace. Discovery of another edition is an acquisition candidate. Publication requires fresh measured coverage and verified data.

The [project scope](project-scope.md) names OpenLigaDB and FootballCSV as the two sources and delegates detailed schemas and mappings to this reference. The source comparison verified coverage for match results. Player statistics, shots, possession, xG, assists and event-derived scoring rankings are outside that verified scope.

## Identity, time and compatibility

Keys and JSON use snake_case. Scope dates are inclusive local calendar dates. UTC timestamps require an explicit zero offset. Set the Spark session time zone to UTC. Keep unknown optional values null. Preserve original timestamps and source spellings in Bronze. Strict JSON validators reject extra wire fields, boolean counts, negative counts and nonfinite numbers. Wire integers are bounded to the JavaScript safe range. Serialize exact integers as integers, finite metrics as JSON numbers and dates as ISO strings. Convert Spark decimal metrics to finite numbers within declared precision before transport. Consumers apply schema and domain validation at trust boundaries.

`stable_id` uses UUIDv5 with NAMESPACE_URL over compact UTF-8 JSON arrays beginning with ["agentic-football-lakehouse", kind]. Club identity uses kind "team" and an immutable registry slot. Match identity uses kind "match", competition, season, ordered home and away team IDs, and a stable fixture discriminator. Verified double round robins use "regular". Other formats require a verified slot, phase or leg where a pairing can repeat. Rescheduling and corrections preserve identity. The registry checks season membership, entity aliases and format evidence. No identity decision depends on fuzzy similarity alone.

## Physical data dictionary

These declaration-derived tables construct PySpark StructType and StructField objects on access to `registry()[name].schema`. Each field has an explicit Spark type. A trailing question mark means nullable. Foreign keys, uniqueness and business rules require validation by the storage owner. Variable provider objects remain recoverable as original bytes. Layer owners register these schemas with their storage engine. Catalog and orchestration records use the versioned operational JSON models later in this document. Their storage engine is an implementation choice.

### bronze.api_match_observations

Native match content version. Logical key `observation_id`.

`observation_id: string` `source_id: string` `payload_hash: string` `first_observed_at_utc: timestamp` `object_uri: string` `run_id: string` `source_match_id: string` `league_shortcut: string` `league_season: string` `league_id: string` `raw_payload_json: string` `source_update_token_raw: string?` `source_updated_at_utc: timestamp?`

### bronze.csv_match_observations

Repository file version and one-based data row. Logical key `observation_id`.

`observation_id: string` `source_id: string` `payload_hash: string` `first_observed_at_utc: timestamp` `object_uri: string` `run_id: string` `repository: string` `file_path: string` `source_file_version: string` `row_number: bigint` `competition_id: string` `season_id: string` `raw_row_json: string`

### bronze.raw_reference_data

Provider entity content version. Logical key `observation_id`.

`observation_id: string` `source_id: string` `payload_hash: string` `first_observed_at_utc: timestamp` `object_uri: string` `run_id: string` `entity_type: string` `source_identity: string` `raw_payload_json: string` `source_update_token_raw: string?` `source_updated_at_utc: timestamp?`

### bronze.ingestion_manifest

Retrieved object per run. Logical key `manifest_item_id`.

`manifest_item_id: string` `run_id: string` `request_id: string` `source_id: string` `competition_id: string` `season_id: string` `mode: string` `locator: string` `object_uri: string` `source_version: string?` `object_sha256: string` `retrieved_at_utc: timestamp` `byte_count: bigint` `record_count: bigint` `schema_fingerprint: string` `status: string` `error_code: string?`

### bronze.observation_ingestions

Observation seen in one retrieval. Logical key `observation_id`, `manifest_item_id`.

`observation_id: string` `manifest_item_id: string` `run_id: string` `observed_at_utc: timestamp`

Relationships include `manifest_item_id -> bronze.ingestion_manifest`.

### silver.countries

Registered country or area. Logical key `country_id`.

`country_id: string` `name: string` `area_code: string?`

[Synthetic rows](../tests/fixtures/silver/countries.json)

### silver.competitions

Registered competition. Logical key `competition_id`.

`competition_id: string` `country_id: string?` `canonical_name: string` `competition_type: string` `format_key: string`

Relationships include `country_id -> silver.countries`.

[Synthetic rows](../tests/fixtures/silver/competitions.json)

### silver.seasons

Registered edition. Logical key `season_id`.

`season_id: string` `competition_id: string` `season_start_year: int` `season_label: string` `start_date: date?` `end_date: date?` `season_status: string` `format_key: string` `expected_team_count: bigint?` `expected_match_count: bigint?` `expected_matchday_count: bigint?` `expectation_evidence: string?` `win_points: int?` `draw_points: int?` `loss_points: int?` `ranking_rule_id: string?` `rules_evidence: string?`

Relationships include `competition_id -> silver.competitions`.

[Synthetic rows](../tests/fixtures/silver/seasons.json)

### silver.teams

Immutable club registry entry. Logical key `team_id`.

`team_id: string` `canonical_name: string` `country_id: string?` `entity_type: string` `wikidata_id: string?`

Relationships include `country_id -> silver.countries`.

[Synthetic rows](../tests/fixtures/silver/teams.json)

### silver.season_teams

Verified participant. Logical key `season_id`, `team_id`.

`season_id: string` `team_id: string` `evidence: string` `verified_at_utc: timestamp?`

Relationships include `team_id -> silver.teams`, `season_id -> silver.seasons`.

[Synthetic rows](../tests/fixtures/silver/season_teams.json)

### silver.matches

Canonical directed fixture. Logical key `match_id`.

`match_id: string` `competition_id: string` `season_id: string` `home_team_id: string` `away_team_id: string` `fixture_discriminator: string?` `matchday: int?` `match_date: date?` `kickoff_utc: timestamp?` `date_precision: string` `status: string` `score_type: string?` `home_goals: int?` `away_goals: int?` `half_time_home_goals: int?` `half_time_away_goals: int?` `record_quality_status: string` `result_quality_status: string` `goal_event_quality_status: string` `content_hash: string` `materialized_at_utc: timestamp`

Relationships include `season_id -> silver.seasons`, `both opponents -> silver.season_teams`.

[Synthetic rows](../tests/fixtures/silver/matches.json)

### silver.source_entity_map

Scoped provider identity. Logical key `source_id`, `entity_type`, `source_identity`, `alias_scope`.

`source_id: string` `entity_type: string` `source_identity: string` `alias_scope: string` `canonical_id: string` `native_id: string?` `original_name: string?` `mapping_status: string` `method: string` `evidence: string` `mapping_version: string` `reviewed_at_utc: timestamp?`

[Synthetic rows](../tests/fixtures/silver/source_entity_map.json)

### silver.match_source_lineage

Observation supporting fixture. Logical key `match_id`, `observation_id`.

`match_id: string` `observation_id: string` `source_id: string` `native_match_id: string?` `source_file_path: string?` `source_file_version: string?` `row_number: bigint?` `selected_fields: array<string>` `reconciliation_status: string` `conflict_ref: string?` `observed_at_utc: timestamp`

Relationships include `match_id -> silver.matches`, `observation_id -> bronze observations`.

[Synthetic rows](../tests/fixtures/silver/match_source_lineage.json)

### silver.goal_events

Source event in fixture. Logical key `match_id`, `source_id`, `source_goal_id`.

`match_id: string` `source_id: string` `source_goal_id: string` `scoring_team_id: string?` `minute: int?` `cumulative_home_goals: int?` `cumulative_away_goals: int?` `scorer_id: string?` `scorer_name: string?` `is_penalty: boolean?` `is_own_goal: boolean?` `is_overtime: boolean?` `event_quality_status: string` `finding_ids: array<string>` `observation_id: string`

Relationships include `match_id -> silver.matches`.

[Synthetic rows](../tests/fixtures/silver/goal_events.json)

### quarantine.records

Quality finding against retained evidence. Logical key `finding_id`.

`finding_id: string` `run_id: string` `competition_id: string` `season_id: string` `record_ref: string` `rule_id: string` `severity: string` `diagnostic: string` `expected: string?` `observed: string?` `action: string` `resolution_status: string` `detected_at_utc: timestamp` `resolved_at_utc: timestamp?`

[Synthetic rows](../tests/fixtures/silver/quarantine.json)

### gold.team_match_facts

One team perspective per eligible match. Logical key `match_id`, `team_id`.

`competition_id: string` `season_id: string` `team_id: string` `match_id: string` `match_date: date` `matchday: int?` `opponent_team_id: string` `venue: string` `goals_for: int` `goals_against: int` `outcome: string` `clean_sheet: boolean` `points_earned: int?` `half_time_goals_for: int?` `half_time_goals_against: int?`

Relationships include `match_id -> silver.matches`, `team_id -> silver.teams`.

[Synthetic rows](../tests/fixtures/gold/team_match_facts.json)

### gold.team_performance

Team aggregate through inclusive cutoff. Logical key `competition_id`, `season_id`, `team_id`, `as_of_date`.

`competition_id: string` `season_id: string` `team_id: string` `as_of_date: date` `matches_played: bigint` `wins: bigint` `draws: bigint` `losses: bigint` `goals_for: bigint` `goals_against: bigint` `goal_difference: bigint` `clean_sheets: bigint` `points: bigint?` `win_rate: double?` `goals_per_match: double?` `points_per_match: double?` `clean_sheet_rate: double?`

Relationships include `team_id + season_id -> silver.season_teams`.

[Synthetic rows](../tests/fixtures/gold/team_performance.json)

### gold.league_statistics

Distinct eligible fixtures through cutoff. Logical key `competition_id`, `season_id`, `as_of_date`.

`competition_id: string` `season_id: string` `as_of_date: date` `matches_played: bigint` `total_goals: bigint` `home_wins: bigint` `away_wins: bigint` `draws: bigint` `home_win_rate: double?` `away_win_rate: double?` `draw_rate: double?` `league_scoring_average: double?`

Relationships include `season_id -> silver.seasons`.

[Synthetic rows](../tests/fixtures/gold/league_statistics.json)

### gold.league_standings

Sporting standings per team at cutoff. Logical key `competition_id`, `season_id`, `team_id`, `as_of_date`.

`competition_id: string` `season_id: string` `team_id: string` `as_of_date: date` `matches_played: bigint` `wins: bigint` `draws: bigint` `losses: bigint` `goals_for: bigint` `goals_against: bigint` `goal_difference: bigint` `points: bigint?` `rank: int?` `ranking_rule_id: string?` `ranking_basis: string`

Relationships include `team_id + season_id -> silver.season_teams`.

[Synthetic rows](../tests/fixtures/gold/league_standings.json)

### gold.home_away_performance

Team and venue at cutoff. Logical key `competition_id`, `season_id`, `team_id`, `venue`, `as_of_date`.

`competition_id: string` `season_id: string` `team_id: string` `venue: string` `as_of_date: date` `matches_played: bigint` `wins: bigint` `draws: bigint` `losses: bigint` `goals_for: bigint` `goals_against: bigint` `points: bigint?` `win_rate: double?` `goals_per_match: double?` `points_per_match: double?`

Relationships include `team_id + season_id -> silver.season_teams`.

[Synthetic rows](../tests/fixtures/gold/home_away_performance.json)

### gold.team_form

Last n eligible team matches at cutoff. Logical key `competition_id`, `season_id`, `team_id`, `as_of_date`, `window_n`.

`competition_id: string` `season_id: string` `team_id: string` `as_of_date: date` `window_n: int` `actual_n: int` `outcome_sequence: array<string>` `form_points: bigint?` `form_goals_for: bigint` `form_goals_against: bigint`

Relationships include `team_id + season_id -> silver.season_teams`.

[Synthetic rows](../tests/fixtures/gold/team_form.json)

### gold.scoring_statistics

League per local calendar day. Logical key `competition_id`, `season_id`, `bucket_start`.

`competition_id: string` `season_id: string` `bucket_start: date` `matches_played: bigint` `total_goals: bigint` `league_scoring_average: double?`

Relationships include `season_id -> silver.seasons`.

[Synthetic rows](../tests/fixtures/gold/scoring_statistics.json)

## Acquisition, reconciliation and publication

API observation IDs use source, native match ID and canonical payload SHA-256. CSV observation IDs use source, repository, path, opaque Git blob version and one-based data-row number. Canonical record hashing uses sorted compact JSON with Unicode preserved. Retain the last verified downstream publication separately.

**Bronze persistence.** Member 1 passes the exact response bytes and `BronzeWriteRequest` to Member 2's `BronzeWriter`. The request identifies the retrieval, its UTC window, and the native target. Member 2 checks the target against the existing source registry, decodes the bytes into the existing Bronze observation envelopes, and hashes the exact response bytes for the ingestion manifest.

The writer returns `BronzePersistenceReceipt` only after the raw object, observations, observation-to-manifest links, and persisted manifest are durable. The receipt exposes the manifest ID, raw URI, SHA-256, byte and record counts, and counts by matchday for OpenLigaDB. Matchday counts come from the persisted records' native round. An explicit zero requires evidence that the response covered an empty round. Publish the persisted manifest after the other writes. On failure, raise `BronzePersistenceError` with `ErrorInfo`. Partial writes or a failed audit manifest provide no checkpoint evidence.

**OpenLigaDB consistency.** For a full-season fetch at `/getmatchdata/{shortcut}/{season_start}`, read each expected matchday's opaque token at `/getlastchangedate/{shortcut}/{season_start}/{matchday}` before starting the request, then read the tokens again after receiving the payload. Apply the same check around an incremental matchday request. Advance only a complete retrieval unit with matching token reads for that round, competition and season. A token first seen after the payload cannot label it. If a token is unavailable, changes, or the response cannot be trusted to reflect the bracketed reads, leave that checkpoint unchanged. A targeted refetch with fresh before-and-after reads can establish new evidence. Use the provider token as an opaque value and record the observation times in UTC. Recheck historical corrections according to freshness policy.

**FootballCSV consistency.** Resolve the repository, path and Git blob version before fetching and tie the bytes to that version using an immutable reference or verification against the blob. The latest checkpoint value for a file carries its blob version. A removed file raises a reconciliation warning and retains published canonical evidence.

**Checkpoint advancement and retry.** OpenLigaDB keys use source, competition, season and matchday. FootballCSV keys use source, repository and path. Acquire complete retrieval units using a season scope without analytical date or team filters. Read the prior checkpoint before version discovery or payload retrieval and pass it with the receipt to `save_checkpoint` in a `CheckpointAdvance`. `expected=None` means the key was absent. In one PostgreSQL transaction, compare against the expected value, save immutable evidence at `checkpoint.checkpoint_ref`, and advance the current value. A retry of already recorded identical evidence succeeds without changing the current value, even after a newer version advances. Conflicting evidence or a failed comparison raises `CheckpointConflictError`. Reload and reassess source evidence after a conflict. A database failure raises `CheckpointStoreError` and can leave the commit outcome unknown.

When Bronze succeeds and PostgreSQL fails, retry with the same receipt, checkpoint and expected value. To recover a receipt, replay the same `manifest_item_id`, retrieval metadata and bytes. The writer resumes incomplete writes or recovers the original receipt using the persisted manifest's commit time. Reject a reused manifest ID with conflicting input. Enforce the existing observation and lineage keys across retries and concurrent writes. A distinct retrieval may record new lineage for known observations. Results include confirmed checkpoint saves only. One season ingestion manifest can support all 34 verified Bundesliga matchday checkpoints. A no-op reports empty checkpoint and manifest lists. An unconfirmed checkpoint save remains pending or failed until verified.

Read CSV as UTF-8-SIG with comma delimiter. Normalize whitespace and accept exactly one round header. Parse the English weekday/month date with a controlled English locale. A blank FT is unknown and malformed FT needs a finding. A valid score in the verified historical result format supports completed status. API false finished establishes not_finished. Preserve date-only precision. For JSON require a unique matching resultTypeKind and independent nonnegative home/away values. Never multiply goals by exploding results and events together. Nullable stadium, attendance and scorer information stays unknown. Normalize invalid scorer IDs and blank scorer names to null.

| Source | Native field | Meaning |
|---|---|---|
| openligadb | `matchID` | source_match_id |
| openligadb | `leagueShortcut/leagueSeason/leagueId` | season registry |
| openligadb | `team1/team2.teamId/teamName` | source_entity_map |
| openligadb | `group.groupOrderID` | matchday |
| openligadb | `matchDateTime` | match_date |
| openligadb | `matchDateTimeUTC` | kickoff_utc |
| openligadb | `timeZoneID` | raw timezone |
| openligadb | `matchIsFinished` | completed or not_finished |
| openligadb | `lastUpdateDateTime` | source_update_token_raw |
| openligadb | `matchResults[].resultTypeKind/pointsTeam1/pointsTeam2` | unique After90Minutes or HalfTime pair |
| openligadb | `goals[].goalID/scoreTeam1/scoreTeam2/matchMinute/scoringTeamId` | separate goal event grain |
| openligadb | `goals[].goalGetterID/goalGetterName/isPenalty/isOwnGoal/isOvertime` | nullable scorer and flags |
| openligadb | `numberOfViewers/location/wikidataId` | nullable enrichment |
| openfootball_csv | `Round or Matchday` | matchday |
| openfootball_csv | `Date` | local English %a %b %d %Y |
| openfootball_csv | `Team 1/Team 2` | verified aliases |
| openfootball_csv | `FT` | trimmed ASCII digits-digits or unknown/invalid |

One verified source may supply a result with explicit provenance and coverage. Agreement yields one fixture with both observation links. Enrichment uses noncontradictory fields. A missing CSV score can be filled from verified JSON. Revalidate a changed version or correction. Unresolved conflicts in scores, dates or aliases block affected results, preserve Bronze and quarantine evidence. Serve an earlier verified publication with explicit staleness where permitted. Invalid optional half-time evidence can be quarantined independently, leaving its Silver score pair null. Event sequence validation checks cumulative increments, scorer team membership and final-score bounds. Event completeness additionally requires unique event IDs and agreement with final totals.

| Rule ID | Acceptance condition |
|---|---|
| `unique_native` | Distinct native identity within content version |
| `unique_fixture` | One match per verified ordered pair and slot |
| `membership` | Distinct teams registered in the specified competition-season |
| `date_precision` | Local date preserved independently of exact UTC kickoff |
| `result_kind` | Exactly one valid appropriate final result |
| `score_pair` | Nonnegative integer pair, both known or both null |
| `half_time` | Optional verified pair bounded by full-time score |
| `alias_review` | Explicit scoped and reviewed identity evidence |
| `conflict` | Block unresolved conflicting scores or dates and retain lineage |
| `schema_drift` | Review missing fields, conflicting headers or unsafe casts |
| `event_sequence` | Unique event, participating scorer team, cumulative increment and final score agreement |

## KPI definitions

Use completed fixtures with a verified after-90-minute score pair and eligible record and result quality. Optional event quality has independent status. Two facts represent each eligible fixture. Each perspective supplies one outcome and goals for/against. Counts remain counts. Serialize rates as percentages, home advantage as percentage points, and goals/points per match as unrounded ratios. Return null for unknown prerequisites and zero denominators. Report denominators and gaps alongside partial results. Points require verified edition-specific scoring rules, with 3/1/0 verified for the reference season. Rank requires verified ranking rules. Deductions and official tiebreaks require additional evidence before labeling a ranking official.

Cutoff aggregates include local as_of_date in their key. Daily league scoring uses bucket_start. Team form is oldest to newest among the last N eligible fixtures. Use actual kickoff where available. Resolve same-day ambiguous ordering from verified sequence evidence or disclose the form gap. Do not invent a time. Facts support other date ranges without materializing every possible interval.

| Metric | Formula | Grain | Unit | Source and fields | Denominator | Prerequisite |
|---|---|---|---|---|---|---|
| `matches_played` | Count distinct match_id per league or one team fact per eligible match | team_or_league | count | `gold.team_match_facts` match_id, team_id | none | verified results |
| `wins` | Count team matches with outcome win | team | count | `gold.team_match_facts` outcome | none | verified results |
| `draws` | Count team matches with outcome draw | team | count | `gold.team_match_facts` outcome | none | verified results |
| `losses` | Count team matches with outcome loss | team | count | `gold.team_match_facts` outcome | none | verified results |
| `goals_for` | Sum goals_for across eligible team facts | team | goals | `gold.team_match_facts` goals_for | none | verified results |
| `goals_against` | Sum goals_against across eligible team facts | team | goals | `gold.team_match_facts` goals_against | none | verified results |
| `total_goals` | Sum home_goals + away_goals once per match | league | goals | `silver.matches` home_goals, away_goals | none | verified results |
| `goal_difference` | Sum goals_for minus sum goals_against | team | goals | `gold.team_match_facts` goals_for, goals_against | none | verified results |
| `clean_sheets` | Count team facts conceding zero | team | count | `gold.team_match_facts` clean_sheet | none | verified results |
| `win_rate` | 100 × wins / matches_played | team | percent | `gold.team_match_facts` outcome | eligible team matches | verified results |
| `goals_per_match` | Sum goals_for / matches_played | team | goals/match | `gold.team_match_facts` goals_for | eligible team matches | verified results |
| `clean_sheet_rate` | 100 × clean_sheets / matches_played | team | percent | `gold.team_match_facts` clean_sheet | eligible team matches | verified results |
| `points` | Sum sporting points earned | team | points | `gold.team_match_facts` points_earned | none | verified season scoring rule |
| `points_per_match` | Sum sporting points / matches_played | team | points/match | `gold.team_match_facts` points_earned | eligible team matches | verified season scoring rule |
| `league_scoring_average` | total_goals / matches_played | league | goals/match | `silver.matches` home_goals, away_goals | distinct eligible fixtures | verified results |
| `home_win_rate` | 100 × count(home_goals > away_goals) / matches_played | league | percent | `silver.matches` home_goals, away_goals | distinct eligible fixtures | verified results |
| `away_win_rate` | 100 × count(home_goals < away_goals) / matches_played | league | percent | `silver.matches` home_goals, away_goals | distinct eligible fixtures | verified results |
| `draw_rate` | 100 × count(home_goals = away_goals) / matches_played | league | percent | `silver.matches` home_goals, away_goals | distinct eligible fixtures | verified results |
| `home_advantage` | Home win rate minus away win rate | league | percentage points | `silver.matches` home_goals, away_goals | distinct eligible fixtures | verified results |
| `recent_form` | Last N eligible outcomes by verified chronology with actual_n and nullable form points | team | sequence | `gold.team_match_facts` match_date, outcome, points_earned | none | verified results |
| `league_standings` | Sporting rank under edition-specific scoring and tiebreak rules | team | rank | `gold.team_match_facts` points_earned, goals_for, goals_against | none | verified scoring and ranking rules |

## Readiness and stage boundaries

Evaluate the requested scope, columns, metric prerequisites and freshness against a committed manifest. Diagnose blocking quality first, unsupported capability second, absent materialization third, stale publication fourth, and incomplete or unknown coverage fifth. Only satisfying requirements yields ready. Preserve every applicable reason. A request permitting partial output may consume clearly labeled verified subsets. Mixed atomic statuses aggregate to partial and retain all per-scope responses. A stale or failed refresh can reference the last verified publication. Delta commits are table-scoped. The manifest coordinates exact Silver, Gold and reference versions and their evidence.

Fixture counts, due-result counts and per-field eligible counts have separate denominators. Verify the participants and competition format before using N × (N − 1). The study's 1963/64 example has 16 participants and 240 fixtures. The historical 2020/21 study reports 306 fixtures and 63 valid outcomes. Its 243 historical gaps are modeled synthetically. Future fixtures can correctly lack results at a cutoff. Unknown denominators leave completeness unknown. Missing HT or unreliable events limit those analytics independently.

Short discovery, profile, validation and catalog operations return typed observations. Long ingestion, transformation, merge and refresh calls return JobRef. Poll JobReader for status and terminal output. Check durable evidence and idempotency before retrying. Source handlers accept configured source and object keys. Transformations accept only the operation union. For reviewed alias/schema changes bind the exact operation, scope, parent request, approval ID and authorized actor. The service must authenticate the decision, enforce the review policy, and validate staging and registry references. Approval_required waits for a decision.

The parent allocates one budget across children and retries. Validate each child against the remaining budget and resolved scope, record gap fingerprints, and stop on unsupported coverage, cancellation, exhausted budget or a repeated gap without actionable work. Recheck the catalog after engineering completes and before running a query.

### Durable state and retries

| Store | Data and evidence |
|---|---|
| Persistent file storage | Original JSON and CSV response bytes, including the original encoding, BOM and line endings. |
| Delta Lake | Bronze, Silver, Gold, quarantine, observations, lineage and ingestion manifests. |
| PostgreSQL | Current checkpoints and immutable checkpoint evidence, latest source checks, candidate and job references, terminal job results, workflow state, approvals, publication manifests, coverage and freshness metadata. |

**Source ingestion.** Checkpoint advancement records acquisition. A `checkpoint_ref` identifies the retrieval unit, its upstream version and the durable ingestion manifest and byte hash. Resolve it through `CheckpointStore.get_checkpoint_evidence`. `PublicationManifest.source_checkpoint_refs` holds these evidence IDs. Multiple matchdays can point back to the same full-season ingestion manifest through different checkpoint references. Keep historical evidence resolvable for as long as retained publications use it.

**Downstream processing.** Member 1 calls `QualityPort.list_pending_checkpoint_refs` for the competition-season after each ingestion attempt, including a no-op. Member 2 compares the current checkpoint evidence with the evidence covered by the active season publication. With no publication, eligible current checkpoints are pending. A newer complete version supersedes an older pending version for the same unit. History remains in Bronze. When work is pending, Member 1 obtains the required current checkpoint references and calls `prepare_candidate`. Member 2 registers a durable `CandidateInput.staging_ref` for the season and exact input set. Resolve each checkpoint to its persisted ingestion manifest, join `bronze.observation_ingestions`, and select the addressed matchday for OpenLigaDB or the exact file version for FootballCSV. Include a round from a season payload only when its checkpoint is eligible. Member 1 passes the candidate into profiling and validation, then submits the reviewed candidate and its matching quality report for Silver merge. A transformation that changes the staged contents must return a new output reference and be revalidated before merge.

Prepare the same immutable candidate reference again for the same scope and pinned inputs. Resolve it in any worker using the durable evidence, including after a service restart. Keep candidate evidence available for pending jobs and retries. A failed merge or refresh leaves the candidate's evidence pending until a verified publication includes it. Resume from the last valid job output when its inputs still match. Reprocessing may reuse existing observations and candidate evidence without fetching source bytes again. Use the last verified Silver version as the baseline for incremental processing or rebuild from the pinned candidate. Keep unfinished Silver writes out of the published view.

**Verified publication.** Member 1 takes the exact Silver version set and quality report ID from Member 2's successful merge result and passes them to Member 4 in `RefreshRequest`. Member 4 resolves the report and verifies that it covers the request scope and pinned Silver versions with passed or warning status. The refresh returns `ProcessingResult` with committed Gold versions, quality and lineage. Preserve the input version evidence with the refresh job. Rebuild the affected competition-season and its materialized cutoffs when scores, dates or result eligibility change. Include cutoffs that lost a fixture as well as those that gained one. The existing KPI definitions still apply.

Member 2 verifies the Gold input lineage against the Silver versions being published. Invoke `CatalogPublisher.publish_verified_scope` with the manifest, its coverage and freshness, and the previously active manifest ID. Publish the exact versions, the matching quality reports and the complete set of source checkpoint evidence used by the season, including unchanged units. In one PostgreSQL transaction, verify the active manifest ID, store the immutable publication and its metadata, and activate it. A failed validation or competing publication leaves the previous verified version available. Retrying an identical publication ID is safe. Any response carrying a publication uses that publication's cutoff and quality reference, including when stale. A filtered availability response can expose a verified scope-specific manifest with the same pinned versions and matching coverage. Such a projection leaves the season's processing progress and active publication intact.

**Freshness.** Member 1 records a `SourceCheckpointCheck` for each checked unit. Record the observed opaque token or blob version, or null when the source did not provide usable evidence. Keep the latest check by unit and ignore older replayed checks. For a season, compare the latest relevant checks with all required units of the published evidence. Under a maximum-age policy each required check must pass the age limit. Missing evidence leaves freshness unknown. A confirmed newer version makes the covered publication stale. A no-op can update the latest check and the evaluated `FreshnessRecord.checked_at_utc` and state. The source observation, materialization and publication timestamps stay pinned to their evidence. `source_change_token` is for single-unit evidence and is null for a multi-unit publication.

**Async jobs and approvals.** Member 1 owns engineering and ingestion submission, the shared PostgreSQL job registry exposed by `JobReader`, and engineering approval state through `ApprovalPort`. Member 2 submits and records transformation and Silver merge work. Member 4 submits and records Gold refresh work. Each worker writes its outcomes to the shared registry. Repeated equivalent submissions with the same idempotency key return the original job ID. `EngineeringService` returns the parent engineering outcome from the same durable job and workflow state. Member 3 owns analysis workflow and HTTP. The operations API reads approval details before submitting an authenticated decision to Member 1. Check the route ID and authenticated actor, enforce the exact reviewed operation and resume only authorized work.

### Service signatures

**CatalogPublisher**

```python
publish_verified_scope(self, manifest: PublicationManifest, coverage: tuple[CoverageRecord, ...],
                               freshness: FreshnessRecord, *, expected_manifest_id: Identifier | None) -> PublicationManifest
```

**CatalogReader**

```python
list_sources(self) -> tuple[SourceRegistration, ...]
list_supported_scopes(self, country_id: str | None) -> tuple[RegistryEntry, ...]
resolve_scope(self, competition_id: str, season_id: str) -> RegistryEntry | None
list_season_teams(self, competition_id: Identifier, season_id: Identifier) -> tuple[SeasonTeamOption, ...]
get_table_descriptor(self, table_name: str) -> TableDescriptor
check_availability(self, request: AvailabilityRequest) -> AvailabilityResponse
get_kpi_definitions(self) -> tuple[KPIDefinition, ...]
get_publication_manifest(self, manifest_id: str) -> PublicationManifest
get_quality_report(self, report_id: Identifier) -> QualityReport | None
```

**ApprovalPort**

```python
get_approval_request(self, approval_id: Identifier) -> ApprovalRequest | None
submit_approval_decision(self, decision: ApprovalDecision) -> ApprovalDecision
```

**JobReader**

```python
get_job_status(self, job_id: str) -> JobStatus
get_job_result(self, job_id: str) -> JobResult | None
```

**QualityPort**

```python
list_pending_checkpoint_refs(self, competition_id: Identifier, season_id: Identifier) -> tuple[Identifier, ...]
prepare_candidate(self, scope: DataScope, source_checkpoint_refs: tuple[Identifier, ...]) -> CandidateInput
profile_data(self, candidate: CandidateInput) -> Profile
detect_anomalies(self, request: RuleRequest) -> QualityReport
validate_data(self, request: RuleRequest) -> QualityReport
inspect_schema_diff(self, observed: SchemaObservation, mapping_version: str) -> SchemaDiff
resolve_entity_candidates(self, scope: DataScope, entity_type: str, source_ref: str) -> EntityCandidates
```

**BronzeWriter**

```python
persist(self, raw_bytes: bytes, request: BronzeWriteRequest) -> BronzePersistenceReceipt
```

**CheckpointStore**

```python
get_checkpoint(self, key: CheckpointKey) -> IngestionCheckpoint | None
get_checkpoint_evidence(self, checkpoint_ref: Identifier) -> IngestionCheckpoint | None
list_for_season(self, competition_id: Identifier, season_id: Identifier,
                        *, source_id: SourceID | None = None) -> tuple[IngestionCheckpoint, ...]
save_checkpoint(self, advance: CheckpointAdvance) -> None
record_source_checks(self, checks: tuple[SourceCheckpointCheck, ...]) -> None
```

**SourcePort**

```python
check_source_coverage(self, request: AvailabilityRequest) -> tuple[SourceCapability, ...]
inspect_source_schema(self, selection: SourceSelection, sample_limit: Positive) -> SchemaObservation
get_checkpoint(self, selection: SourceSelection) -> IngestionCheckpoint | None
submit_ingestion(self, request: IngestionRequest) -> JobRef
```

`SourcePort.get_checkpoint` remains a single-unit lookup. Resolve its selection to a `CheckpointKey` before calling the store.

**TransformationPort**

```python
apply_transformation(self, request: TransformRequest) -> JobRef
merge_silver(self, request: MergeRequest) -> JobRef
refresh_gold(self, request: RefreshRequest) -> JobRef
```

**EngineeringService**

```python
submit(self, request: EngineeringRequest) -> JobRef
status(self, job_id: str) -> JobStatus
result(self, job_id: str) -> EngineeringResponse | None
```

**QueryService**

```python
validate_sql(self, request: QueryRequest) -> ValidatedQuery | RejectedQuery
execute(self, ticket: ValidatedQuery) -> QueryResult
```

**AnalyticsService**

```python
submit(self, request: CreateAnalysisRequest) -> AnalysisAccepted
resume(self, response: ClarificationResponse) -> AnalysisStatusResponse
status(self, request_id: str) -> AnalysisStatusResponse
output(self, request_id: str) -> DashboardSpec | None
```

### Analysis lifecycle

The following edges permit ordinary progress. Every active state can also terminate partial, unsupported, failed, cancelled or budget_exceeded. Terminal states have no outgoing edge. Persist clarification, approval or child job references to resume.

- `queued` → `resolving_intent`
- `resolving_intent` → `awaiting_clarification`, `checking_catalog`
- `awaiting_clarification` → `resolving_intent`
- `checking_catalog` → `awaiting_data`, `querying`
- `awaiting_data` → `checking_catalog`, `awaiting_approval`
- `awaiting_approval` → `awaiting_data`
- `querying` → `validating_results`
- `validating_results` → `querying`, `generating_dashboard`
- `generating_dashboard` → `completed`, `partial`

<details><summary>Engineering request</summary>

```json
{
  "schema_version": "1.0.0",
  "scope": {
    "schema_version": "1.0.0",
    "competition_id": "syn-harbour",
    "season_id": "syn-harbour:2030",
    "date_from": null,
    "date_to": "2030-04-10",
    "team_ids": []
  },
  "required_data": [
    {
      "schema_version": "1.0.0",
      "category": "matches",
      "fields": [
        "match_id",
        "home_goals",
        "away_goals"
      ]
    }
  ],
  "required_metrics": [
    "total_goals"
  ],
  "freshness_policy": {
    "schema_version": "1.0.0",
    "mode": "latest_verified_historical",
    "max_age_seconds": null,
    "as_of": null
  },
  "coverage_requirement": {
    "schema_version": "1.0.0",
    "mode": "full"
  },
  "request_id": "syn-eng",
  "parent_analytics_request_id": "syn-analysis",
  "scope_id": "syn-scope",
  "remaining_budget": {
    "schema_version": "1.0.0",
    "max_tool_calls": 12,
    "max_model_calls": 2,
    "max_retries": 1,
    "max_tokens": 400,
    "max_elapsed_seconds": 60,
    "max_source_requests": null,
    "max_query_rows": null
  },
  "idempotency_key": "syn-gap-1",
  "created_at_utc": "2030-04-10T12:00:00Z"
}
```

</details>

<details><summary>Verified engineering response</summary>

```json
{
  "schema_version": "1.0.0",
  "request_id": "syn-eng",
  "parent_analytics_request_id": "syn-analysis",
  "scope_id": "syn-scope",
  "scope": {
    "schema_version": "1.0.0",
    "competition_id": "syn-harbour",
    "season_id": "syn-harbour:2030",
    "date_from": null,
    "date_to": "2030-04-10",
    "team_ids": []
  },
  "outcome": "success",
  "scope_verified": true,
  "result_quality": "passed",
  "readiness": "ready",
  "manifest": {
    "schema_version": "1.0.0",
    "publication_manifest_id": "syn-pub",
    "scope": {
      "schema_version": "1.0.0",
      "competition_id": "syn-harbour",
      "season_id": "syn-harbour:2030",
      "date_from": null,
      "date_to": "2030-04-10",
      "team_ids": []
    },
    "required_tables": [
      "silver.matches",
      "gold.league_statistics"
    ],
    "versions": [
      {
        "schema_version": "1.0.0",
        "table_name": "silver.matches",
        "delta_version": 1
      },
      {
        "schema_version": "1.0.0",
        "table_name": "gold.league_statistics",
        "delta_version": 1
      }
    ],
    "categories": [
      "matches"
    ],
    "metric_ids": [
      "total_goals"
    ],
    "quality_report_ids": [
      "syn-qc"
    ],
    "source_checkpoint_refs": [
      "5631ef5e-d38c-51e6-801f-3113c595a7cb",
      "3d985311-4fc3-53eb-add8-6ffd40550a4f"
    ],
    "validated_at_utc": "2030-04-10T12:00:00Z",
    "as_of": "2030-04-10",
    "status": "warning",
    "warnings": [
      "Optional scoreless event quarantined"
    ]
  },
  "verified_versions": [
    {
      "schema_version": "1.0.0",
      "table_name": "silver.matches",
      "delta_version": 1
    },
    {
      "schema_version": "1.0.0",
      "table_name": "gold.league_statistics",
      "delta_version": 1
    }
  ],
  "gaps": [],
  "run_ids": [
    "syn-ingest"
  ],
  "quality_report_ids": [
    "syn-qc"
  ],
  "warnings": [],
  "error": null,
  "budget_used": {
    "schema_version": "1.0.0",
    "tool_calls": 0,
    "model_calls": 0,
    "retries": 0,
    "tokens": 0,
    "elapsed_seconds": 0.0,
    "source_requests": null,
    "query_rows": null
  }
}
```

</details>

## Query, dashboard and HTTP contracts

QueryService validates a generated SQL request or approved template before execution. Bind the ticket to caller, scope, query text, allowed columns, exact versions and resource limits. The engine owner must authenticate tickets and inspect parsed Spark SQL and resolved plans. Allow a single read-only SELECT or approved CTE. Reject DDL, DML, unapproved tables/columns, direct file or network reads, unsafe functions, external commands and out-of-scope access. A caller-constructed Pydantic object cannot confer authorization.

Resolve each `Snapshot.manifest_ids` entry through `CatalogReader.get_publication_manifest`, then call `Snapshot.resolve_publications` to bind each query scope to its exact verified publication and verify the union in `Snapshot.versions`. Different scopes can reference different versions of the same logical table. Bind each scope's versions when authorizing and executing its reads. Filter each relation to its permitted scope before combining results. A missing, expired or mismatched version blocks that read. The current Delta head cannot replace the pinned version.

Results contain finite typed JSON cells keyed by unique column names. Validate result totals, returned page length and truncation. A dataset ID identifies an immutable verified query result. A saved dashboard reads the pinned dataset. Refresh creates a new result and ID. Use safe text rendering for labels and summaries. Components reference dataset columns and never carry independent invented metric values. Validate dashboard and returned dataset together with validate_dataset. A KPI uses a single matching scalar or a declared empty state. Use gaps for missing observations and preserve line ordering. The renderer maps allowlisted axes, variants and layout fields to its chart library.

CreateAnalysisRequest is discriminated by mode. Agentic accepts bounded text and optional canonical filters. Baseline requires explicit scopes, a registered analysis_template_id and typed parameters. The service resolves all filters jointly and seeks clarification on incompatible selections. Accepted HTTP 202 means queued. Use polling or optional SSE progress. Result references belong to completed or verified partial responses. Cancellation is best-effort and preserves committed versions.

| Method and path | Input body or query | Success payload | HTTP |
|---|---|---|---|
| `POST /api/analytics/requests` | CreateAnalysisRequest | AnalysisAccepted | 202 |
| `GET /api/analytics/requests/{id}` | — | AnalysisStatusResponse | 200 |
| `GET /api/analytics/requests/{id}/events` | — | ProgressEvent | 200 |
| `POST /api/analytics/requests/{id}/clarification` | ClarificationResponse | AnalysisStatusResponse | 200 |
| `POST /api/analytics/requests/{id}/cancel` | CancelRequest | AnalysisStatusResponse | 200 |
| `GET /api/dashboards/{id}` | — | DashboardSpec | 200 |
| `GET /api/dashboards/{id}/datasets/{dataset_id}` | Page | DashboardDatasetResponse | 200 |
| `GET /api/catalog/countries` | — | list[Country] | 200 |
| `GET /api/catalog/competitions` | CompetitionFilter | list[RegistryEntry] | 200 |
| `GET /api/catalog/competitions/{competition_id}/seasons/{season_id}/teams` | — | list[SeasonTeamOption] | 200 |
| `GET /api/catalog/coverage` | AvailabilityRequest | AvailabilityResponse | 200 |
| `GET /api/catalog/kpis` | — | list[KPIDefinition] | 200 |
| `GET /api/operations/runs` | Page | list[RunMetric] | 200 |
| `GET /api/operations/runs/{id}` | — | RunDetail | 200 |
| `GET /api/operations/approvals/{id}` | — | ApprovalRequest | 200 |
| `POST /api/operations/approvals/{id}` | ApprovalDecision | ApprovalDecision | 200 |
| `GET /api/operations/benchmarks` | Page | list[BenchmarkSummary] | 200 |
| `GET /health` | — | Health | 200 |

Path placeholders are opaque IDs. Encode nested coverage filters as a JSON query parameter. Collection endpoints return arrays. Page limits apply to dataset and run/benchmark lists. Errors use ErrorInfo with safe messages. Use 422 for invalid input, 403 for unauthorized operations, 404 for unknown IDs and 409 for invalid state transitions. Subsequent workflow failure is represented in the accepted request’s status. The operations endpoints require authorization.

The competitions endpoint already returns season IDs and labels in `RegistryEntry`. The season teams endpoint returns canonical IDs and names from verified membership. The approval detail endpoint returns the review scope, operation, reason and evidence for authorized reviewers. Member 3 resolves quality and publication references through `CatalogReader`. Coverage and run detail already expose publication and quality information to the frontend.

<details><summary>Synthetic dashboard with KPI, bar, line and table</summary>

```json
{
  "schema_version": "1.0.0",
  "dashboard_id": "syn-board",
  "request_id": "syn-analysis",
  "title": "Harbour League results",
  "description": null,
  "provenance": [
    {
      "schema_version": "1.0.0",
      "scope": {
        "schema_version": "1.0.0",
        "competition_id": "syn-harbour",
        "season_id": "syn-harbour:2030",
        "date_from": null,
        "date_to": "2030-04-10",
        "team_ids": []
      },
      "source_ids": [
        "openligadb",
        "openfootball_csv"
      ],
      "snapshot": {
        "schema_version": "1.0.0",
        "manifest_ids": [
          "syn-pub"
        ],
        "versions": [
          {
            "schema_version": "1.0.0",
            "table_name": "silver.matches",
            "delta_version": 1
          },
          {
            "schema_version": "1.0.0",
            "table_name": "gold.league_statistics",
            "delta_version": 1
          }
        ]
      },
      "as_of": "2030-04-10",
      "verified_at_utc": "2030-04-10T12:00:00Z",
      "coverage": "ready",
      "quality": "warning",
      "gaps": []
    }
  ],
  "excluded_scopes": [],
  "warnings": [],
  "datasets": [
    {
      "schema_version": "1.0.0",
      "dataset_id": "syn-data",
      "query_id": "syn-query",
      "columns": [
        {
          "schema_version": "1.0.0",
          "name": "as_of_date",
          "datatype": "date",
          "nullable": false,
          "metric_id": null,
          "unit": null,
          "description": null
        },
        {
          "schema_version": "1.0.0",
          "name": "total_goals",
          "datatype": "integer",
          "nullable": false,
          "metric_id": "total_goals",
          "unit": "goals",
          "description": null
        }
      ],
      "grain": "league cutoff",
      "snapshot": {
        "schema_version": "1.0.0",
        "manifest_ids": [
          "syn-pub"
        ],
        "versions": [
          {
            "schema_version": "1.0.0",
            "table_name": "silver.matches",
            "delta_version": 1
          },
          {
            "schema_version": "1.0.0",
            "table_name": "gold.league_statistics",
            "delta_version": 1
          }
        ]
      },
      "row_count": 1,
      "coverage": "ready",
      "warnings": []
    }
  ],
  "components": [
    {
      "schema_version": "1.0.0",
      "component_id": "syn-kpi",
      "dataset_id": "syn-data",
      "title": "Goals through cutoff",
      "subtitle": null,
      "column_span": 6,
      "order": 0,
      "empty_state": "available",
      "type": "kpi",
      "value_field": "total_goals",
      "metric_id": "total_goals",
      "unit": "goals",
      "decimals": 0
    },
    {
      "schema_version": "1.0.0",
      "component_id": "syn-bar",
      "dataset_id": "syn-data",
      "title": "Goals through cutoff",
      "subtitle": null,
      "column_span": 6,
      "order": 1,
      "empty_state": "available",
      "x_field": "as_of_date",
      "y_field": "total_goals",
      "series_field": null,
      "x_label": null,
      "y_label": null,
      "type": "bar",
      "variant": "group"
    },
    {
      "schema_version": "1.0.0",
      "component_id": "syn-line",
      "dataset_id": "syn-data",
      "title": "Goals through cutoff",
      "subtitle": null,
      "column_span": 6,
      "order": 2,
      "empty_state": "available",
      "x_field": "as_of_date",
      "y_field": "total_goals",
      "series_field": null,
      "x_label": null,
      "y_label": null,
      "type": "line"
    },
    {
      "schema_version": "1.0.0",
      "component_id": "syn-table",
      "dataset_id": "syn-data",
      "title": "Goals through cutoff",
      "subtitle": null,
      "column_span": 6,
      "order": 3,
      "empty_state": "available",
      "type": "table",
      "fields": [
        "as_of_date",
        "total_goals"
      ],
      "page_size": 25
    }
  ]
}
```

</details>

<details><summary>Progress event</summary>

```json
{
  "schema_version": "1.0.0",
  "event_id": "syn-event",
  "sequence": 1,
  "request_id": "syn-analysis",
  "timestamp_utc": "2030-04-10T12:00:00Z",
  "state": "checking_catalog",
  "stage": "availability",
  "message": "Checking the published edition"
}
```

</details>

## Measurements and comparisons

Durations use milliseconds except budget elapsed seconds. CPU is consumed CPU seconds within the declared measurement scope, and peak RAM and storage are decimal MB. Record process/executor coverage, sampling interval and measurement source. Missing measurements remain null. Baseline LLM calls and tokens are known zero. Monetary values require currency, pricing assumptions and time basis. Local inference may incur compute cost. Preserve corrections proposed, confirmed corrections, quarantines and human interventions separately.

- Lakehouse compares Parquet, Delta and optimized Delta on equivalent write/read/filter/aggregate/incremental workloads. Record cache policy, repeat, output equality and separate optimization cost. Compare like incremental semantics.
- Pipeline compares baseline and agentic runs on the same versioned dataset and injected scenario. Include failed attempts, retries and human interventions in total cost. Success rate is 100 × successes / attempts. Cost per success is total cost / successes and is undefined with no successes.
- LLM optimization compares full versus relevant metadata for the same task/model and records retrieval, model and end-to-end latency, token counts, correctness, retries and cost. Synthetic example values are placeholders. No benchmark was run.

Serialize the discriminated record as JSON. For a lossless CSV transport store benchmark_id and the complete JSON record in one properly quoted CSV field.

## Wire model directory

Fields below come from Pydantic validation schemas. A question mark after a field name means it may be omitted. A null union means explicit null is accepted. The inherited `schema_version` defaults to `1.0.0`. `IngestionResult` uses `2.0.0` and replaces `checkpoint` with the required `checkpoints` array. Update ingestion producers and `JobResult.output` readers together. For a historical changed result, wrap its checkpoint in an array only when the save was verified. Convert a historical no-op to an empty array. The individual checkpoint models keep their existing versions and identities. Use `Model.model_json_schema()` for patterns, bounds and discriminator details, and `Model.model_validate_json(payload)` for strict decoding. Public API TypeScript definitions are generated from the same schemas. Validate inputs at runtime before relying on TypeScript types.

### backend.contracts.common

- **AnalysisState** — queued, resolving_intent, awaiting_clarification, checking_catalog, awaiting_data, querying, validating_results, generating_dashboard, awaiting_approval, completed, partial, unsupported, failed, cancelled, budget_exceeded
- **AvailabilityStatus** — ready, missing, partial, stale, unavailable, blocked
- **Budget** — `max_tool_calls: integer`, `max_model_calls: integer`, `max_retries: integer`, `max_tokens: integer`, `max_elapsed_seconds: integer`, `max_source_requests?: integer or null`, `max_query_rows?: integer or null`
- **BudgetUsage** — `tool_calls: integer`, `model_calls: integer`, `retries: integer`, `tokens: integer`, `elapsed_seconds: number`, `source_requests?: integer or null`, `query_rows?: integer or null`
- **Contract** — versioned base model
- **CoverageRequirement** — `mode: full / allow_partial`
- **DataScope** — `competition_id: string`, `season_id: string`, `date_from?: date or null`, `date_to?: date or null`, `team_ids?: list[string]`
- **EngineeringOutcome** — success, partial, unsupported, failed, cancelled, budget_exceeded
- **ErrorInfo** — `code: unsupported_scope / source_unavailable / rate_limited / invalid_payload / schema_mismatch / ambiguous_entity / conflicting_result / failed_quality / insufficient_coverage / invalid_sql / query_failed / budget_exceeded / cancelled / approval_required / internal_error`, `message: string`, `retryable: boolean`, `scope?: DataScope or null`, `details?: list[string]`
- **FieldRequirement** — `category: string`, `fields: list[string]`
- **FreshnessPolicy** — `mode: latest_verified_historical / max_age`, `max_age_seconds?: integer or null`, `as_of?: date or null`
- **MatchStatus** — completed, scheduled, not_finished, postponed, cancelled, unknown
- **QualityStatus** — passed, warning, blocked, not_evaluated, not_available
- **RunContext** — `run_id: string`, `request_id: string`, `correlation_id: string`, `mode: baseline / agentic`, `started_at_utc: date-time`, `idempotency_key: string`
- **ScoreType** — after_90_minutes
- **SourceFormat** — json, csv
- **SourceID** — openligadb, openfootball_csv
- **TableVersionRef** — `table_name: string`, `delta_version: integer`

### backend.contracts.bronze

- **APIObservation** — `observation_id: string`, `payload_hash: string`, `first_observed_at_utc: date-time`, `object_uri: string`, `run_id: string`, `source_id: "openligadb"`, `source_match_id: string`, `league_shortcut: string`, `league_season: string`, `league_id: string`, `raw_payload_json: string`, `source_update_token_raw?: string or null`, `source_updated_at_utc?: date-time or null`
- **BronzePersistenceReceipt** — `request: BronzeWriteRequest`, `manifest: IngestionManifestItem`, `persisted_at_utc: date-time`, `matchday_counts?: map[string, integer]`
- **BronzeWriteRequest** — `retrieval: RetrievedObject`, `source: OpenLigaRetrieval or FileCheckpointKey`, `retrieval_started_at_utc: date-time`
- **CSVObservation** — `observation_id: string`, `payload_hash: string`, `first_observed_at_utc: date-time`, `object_uri: string`, `run_id: string`, `source_id: "openfootball_csv"`, `repository: string`, `file_path: string`, `source_file_version: string`, `row_number: integer`, `scope: DataScope`, `raw_row_json: string`
- **Checkpoint** — `scope: DataScope`, `checked_at_utc: date-time`, `persisted_at_utc: date-time`, `manifest_item_id: string`, `record_count: integer`, `object_sha256: string`, `status?: "persisted"`
- **CheckpointAdvance** — `checkpoint: RoundCheckpoint or FileCheckpoint`, `receipt: BronzePersistenceReceipt`, `expected: RoundCheckpoint or FileCheckpoint or null`, `token_window?: RoundTokenWindow or null`
- **FileCheckpoint** — `scope: DataScope`, `checked_at_utc: date-time`, `persisted_at_utc: date-time`, `manifest_item_id: string`, `record_count: integer`, `object_sha256: string`, `status?: "persisted"`, `source_id: "openfootball_csv"`, `repository: string`, `file_path: string`, `blob_sha: string`
- **FileCheckpointKey** — `source_id: "openfootball_csv"`, `repository: string`, `file_path: string`
- **IngestionManifestItem** — `manifest_item_id: string`, `run_id: string`, `request_id: string`, `source_id: SourceID`, `scope: DataScope`, `mode: full / incremental / no_op`, `locator: string`, `source_version?: string or null`, `retrieved_at_utc: date-time`, `object_uri: string`, `object_sha256: string`, `byte_count: integer`, `record_count: integer`, `schema_fingerprint: string`, `status: persisted / failed`, `error?: ErrorInfo or null`
- **IngestionResult** — `scope: DataScope`, `mode: full / incremental / no_op`, `manifest_item_ids: list[string]`, `fetched: integer`, `new: integer`, `changed: integer`, `skipped: integer`, `checkpoints: list[RoundCheckpoint or FileCheckpoint]`, `warnings?: list[string]`
- **Observation** — `observation_id: string`, `payload_hash: string`, `first_observed_at_utc: date-time`, `object_uri: string`, `run_id: string`
- **OpenLigaRetrieval** — `source_id: "openligadb"`, `league_shortcut: string`, `matchday?: integer or null`
- **RetrievedObject** — `manifest_item_id: string`, `run_id: string`, `request_id: string`, `source_id: SourceID`, `scope: DataScope`, `mode: full / incremental / no_op`, `locator: string`, `source_version?: string or null`, `retrieved_at_utc: date-time`
- **RoundCheckpoint** — `scope: DataScope`, `checked_at_utc: date-time`, `persisted_at_utc: date-time`, `manifest_item_id: string`, `record_count: integer`, `object_sha256: string`, `status?: "persisted"`, `source_id: "openligadb"`, `league_shortcut: string`, `matchday: integer`, `change_token_raw: string`, `source_updated_at_utc?: date-time or null`
- **RoundCheckpointKey** — `source_id: "openligadb"`, `competition_id: string`, `season_id: string`, `matchday: integer`
- **RoundTokenWindow** — `key: RoundCheckpointKey`, `token_before: string`, `checked_before_utc: date-time`, `token_after: string`, `checked_after_utc: date-time`
- **SourceCheckpointCheck** — `key: RoundCheckpointKey or FileCheckpointKey`, `checked_at_utc: date-time`, `observed_version: string or null`

### backend.contracts.silver

- **GoalEvent** — `match_id: string`, `source_id: SourceID`, `source_goal_id: string`, `scoring_team_id: string or null`, `minute: integer or null`, `cumulative_home_goals: integer or null`, `cumulative_away_goals: integer or null`, `scorer_id: string or null`, `scorer_name: string or null`, `is_penalty: boolean or null`, `is_own_goal: boolean or null`, `is_overtime: boolean or null`, `event_quality_status: QualityStatus`, `finding_ids: list[string]`, `observation_id: string`
- **Match** — `match_id: string`, `competition_id: string`, `season_id: string`, `home_team_id: string`, `away_team_id: string`, `fixture_discriminator?: string or null`, `matchday?: integer or null`, `match_date?: date or null`, `kickoff_utc?: date-time or null`, `date_precision: unknown / date / timestamp`, `status: MatchStatus`, `score_type?: ScoreType or null`, `home_goals?: integer or null`, `away_goals?: integer or null`, `half_time_home_goals?: integer or null`, `half_time_away_goals?: integer or null`, `record_quality_status: QualityStatus`, `result_quality_status: QualityStatus`, `goal_event_quality_status: QualityStatus`, `content_hash: string`, `materialized_at_utc: date-time`

### backend.contracts.gold

- **KPIDefinition** — `metric_id: string`, `name: string`, `description: string`, `formula: string`, `grain: team / league / team_or_league`, `unit: string`, `source_table: string`, `required_fields: list[string]`, `eligibility?: string`, `denominator: string`, `null_policy?: string`, `decimals: 0 / 2`, `prerequisite?: string or null`, `dimensions: list[string]`

### backend.contracts.catalog

- **AvailabilityRequest** — `scope: DataScope`, `required_data: list[FieldRequirement]`, `required_metrics: list[string]`, `freshness_policy: FreshnessPolicy`, `coverage_requirement: CoverageRequirement`
- **AvailabilityResponse** — `request: AvailabilityRequest`, `status: AvailabilityStatus`, `coverage: CoverageRecord`, `freshness: FreshnessRecord`, `available_fields: list[FieldRequirement]`, `manifest: PublicationManifest or null`, `candidate_sources: list[SourceID]`, `reasons: list[string]`, `warnings?: list[string]`
- **CoverageRecord** — `scope: DataScope`, `category: string`, `observed_fixtures: integer`, `expected_fixtures: integer or null`, `eligible_results: integer`, `expected_results: integer or null`, `expectation_evidence: string or null`, `as_of: date`, `matchdays_observed: integer`, `matchdays_expected: integer or null`, `field_eligible_counts: map[string, integer]`, `source_ids: list[SourceID]`, `gaps: list[string]`, `quality_report_id: string or null`
- **Finding** — `finding_id: string`, `rule_id: string`, `severity: info / warning / error / critical`, `count: integer`, `record_refs: list[string]`, `observed: string`, `expected: string`, `recommendation?: string or null`, `resolution: open / proposed / quarantined / verified_corrected / accepted`, `retryable: boolean`
- **FreshnessRecord** — `scope: DataScope`, `checked_at_utc: date-time`, `source_observed_at_utc: date-time or null`, `source_change_token: string or null`, `materialized_at_utc: date-time or null`, `published_at_utc: date-time or null`, `data_as_of: date or null`, `policy: FreshnessPolicy`, `state: fresh / stale / unknown`
- **PublicationManifest** — `publication_manifest_id: string`, `scope: DataScope`, `required_tables: list[string]`, `versions: list[TableVersionRef]`, `categories: list[string]`, `metric_ids: list[string]`, `quality_report_ids: list[string]`, `source_checkpoint_refs: list[string]`, `validated_at_utc: date-time`, `as_of: date`, `status: QualityStatus`, `warnings?: list[string]`
- **QualityReport** — `report_id: string`, `scope: DataScope`, `stage: string`, `findings: list[Finding]`, `detected: integer`, `corrected: integer`, `rejected: integer`, `status: QualityStatus`, `versions: list[TableVersionRef]`, `candidate_ref?: string or null`
- **RegistryEntry** — `scope: DataScope`, `country_id: string or null`, `competition_name: string`, `season_label: string`, `format_key: string`, `participant_count: integer or null`, `rules_evidence: string or null`, `source_references: list[string]`
- **SchemaColumn** — `name: string`, `spark_type: string`, `nullable: boolean`, `description: string`
- **ScopeReadiness** — `results: list[AvailabilityResponse]`
- **SeasonTeamOption** — `team_id: string`, `name: string`
- **SourceCapability** — `scope: DataScope`, `fields: list[FieldRequirement]`, `evidence: string`, `basis: discovered / verified`
- **SourceRegistration** — `source_id: SourceID`, `format: SourceFormat`, `connector_id: string`, `connector_version: string`, `configured_origin: string`, `capabilities: list[SourceCapability]`, `license: string`, `attribution: string`, `provider_lineage: string`, `checkpoint_strategy: string`, `limitations: list[string]`
- **TableDescriptor** — `table_name: string`, `layer: bronze / silver / gold / quarantine / catalog`, `columns: list[SchemaColumn]`, `key: list[string]`, `relationships: list[string]`, `grain: string`, `queryable: boolean`, `fingerprint: string`, `partitions?: list[string]`, `version?: TableVersionRef or null`

### backend.contracts.engineering

- **AliasOperation** — `operation_id: "map_team_alias"`, `reviewed_mapping_id: string`
- **ApprovalDecision** — `approval_id: string`, `decision: approved / rejected`, `actor_id: string`, `decided_at_utc: date-time`
- **ApprovalRequest** — `approval_id: string`, `request_id: string`, `scope: DataScope`, `operation: HeaderOperation or ScoreOperation or DateOperation or AliasOperation or DeduplicateOperation or ReconcileOperation or QuarantineOperation or SchemaOperation`, `reason: string`, `evidence: list[string]`, `requested_at_utc: date-time`
- **CandidateInput** — `scope: DataScope`, `staging_ref: string`, `fields?: list[string]`, `source_checkpoint_refs?: list[string]`
- **DateOperation** — `operation_id: "normalize_date"`, `source_field: Date / matchDateTime / matchDateTimeUTC`
- **DeduplicateOperation** — `operation_id: "deduplicate_fixture"`, `fixture_registry_version: string`
- **EntityCandidates** — `state: verified / ambiguous / unresolved`, `candidate_ids: list[string]`, `evidence_refs: list[string]`
- **HeaderOperation** — `operation_id: "normalize_header"`, `source_header: Round / Matchday`
- **IngestionRequest** — `source: SourceSelection`, `context: RunContext`, `mode: full / incremental / no_op`, `budget: Budget`
- **JobRef** — `job_id: string`, `context: RunContext`, `submitted_at_utc: date-time`
- **JobResult** — `job: JobRef`, `completed_at_utc: date-time`, `outcome: EngineeringOutcome`, `output: IngestionResult or ProcessingResult or null`, `error: ErrorInfo or null`
- **JobStatus** — `job_id: string`, `context: RunContext`, `submitted_at_utc: date-time`, `state: queued / running / approval_required or EngineeringOutcome`, `stage: string`, `updated_at_utc: date-time`, `approval_id?: string or null`, `retryable: boolean`
- **MergeRequest** — `candidate: CandidateInput`, `mapping_version: string`, `validation: QualityReport`, `context: RunContext`
- **ProcessingResult** — `scope: DataScope`, `output_ref: string`, `versions: list[TableVersionRef]`, `quality_report_id: string`, `inserted: integer`, `updated: integer`, `deduplicated: integer`, `quarantined: integer`, `lineage_refs: list[string]`
- **Profile** — `profile_id: string`, `candidate: CandidateInput`, `rows: integer`, `duplicates: integer`, `null_counts: map[string, integer]`, `schema_observation: SchemaObservation`, `ranges: map[string, [string, string]]`
- **QuarantineOperation** — `operation_id: "quarantine_invalid"`, `finding_id: string`
- **ReconcileOperation** — `operation_id: "reconcile_sources"`, `reconciliation_policy_id: string`
- **RefreshRequest** — `scope: DataScope`, `metric_ids: list[string]`, `silver_versions: list[TableVersionRef]`, `silver_quality_report_id: string`, `as_of: date`, `context: RunContext`
- **RuleRequest** — `candidate: CandidateInput`, `rule_ids: list[string]`, `profile_id: string`
- **SchemaDiff** — `added: list[string]`, `removed: list[string]`, `changed_types: list[string]`, `compatibility: compatible / approval_required / blocked`
- **SchemaObservation** — `fingerprint: string`, `mapping_version: string or null`, `field_types: map[string, string]`, `warnings: list[string]`
- **SchemaOperation** — `operation_id: "map_compatible_schema"`, `reviewed_mapping_id: string`
- **ScoreOperation** — `operation_id: "parse_score"`, `source_field: "FT"`
- **SourceSelection** — `source_id: SourceID`, `scope: DataScope`, `object_key: string`, `matchday?: integer or null`
- **TransformRequest** — `operation: HeaderOperation or ScoreOperation or DateOperation or AliasOperation or DeduplicateOperation or ReconcileOperation or QuarantineOperation or SchemaOperation`, `candidate: CandidateInput`, `context: RunContext`, `approval_request?: ApprovalRequest or null`, `decision?: ApprovalDecision or null`

### backend.contracts.agents

- **ActionSummary** — `stage: AnalysisState`, `at_utc: date-time`, `message: string`, `evidence_ref?: string or null`
- **ClarificationRequest** — `request_id: string`, `question: string`, `missing_fields: list[string]`, `candidate_ids: list[string]`
- **ClarificationResponse** — `request_id: string`, `selection_ids?: list[string]`, `clarification?: string or null`
- **EngineeringRequest** — `scope: DataScope`, `required_data: list[FieldRequirement]`, `required_metrics: list[string]`, `freshness_policy: FreshnessPolicy`, `coverage_requirement: CoverageRequirement`, `request_id: string`, `parent_analytics_request_id: string`, `scope_id: string`, `remaining_budget: Budget`, `idempotency_key: string`, `created_at_utc: date-time`
- **EngineeringResponse** — `request_id: string`, `parent_analytics_request_id: string`, `scope_id: string`, `scope: DataScope`, `outcome: EngineeringOutcome`, `scope_verified: boolean`, `result_quality: QualityStatus`, `readiness: AvailabilityStatus`, `manifest: PublicationManifest or null`, `verified_versions: list[TableVersionRef]`, `gaps: list[string]`, `run_ids: list[string]`, `quality_report_ids: list[string]`, `warnings: list[string]`, `error: ErrorInfo or null`, `budget_used: BudgetUsage`
- **ResolvedAnalysisIntent** — `request_id: string`, `output_kind: dashboard / chart / comparison / trend / standings / summary`, `scopes: list[DataScope]`, `metric_ids: list[string]`, `dimensions: list[string]`, `granularity: string`, `chart_preference?: bar / line / scatter / table / kpi or null`, `as_of?: date or null`, `required_data: list[FieldRequirement]`, `freshness_policy: FreshnessPolicy`, `coverage_requirement: CoverageRequirement`, `budget: Budget`, `exclusions?: list[string]`
- **WorkflowState** — `request_id: string`, `state: AnalysisState`, `scopes: list[DataScope]`, `history: list[ActionSummary]`, `iterations: integer`, `used: BudgetUsage`, `remaining: Budget`, `child_job_ids: list[string]`, `attempted_gap_fingerprints: list[string]`, `approval_id?: string or null`, `result_ref?: string or null`

### backend.contracts.sql

- **ColumnDescriptor** — `name: string`, `datatype: string / integer / number / boolean / date / datetime`, `nullable: boolean`, `metric_id?: string or null`, `unit?: string or null`, `description?: string or null`
- **DatasetDescriptor** — `dataset_id: string`, `query_id: string`, `columns: list[ColumnDescriptor]`, `grain: string`, `snapshot: Snapshot`, `row_count: integer`, `coverage: AvailabilityStatus`, `warnings?: list[string]`
- **QueryRequest** — `request_id: string`, `query_id: string`, `sql?: string or null`, `analysis_template_id?: string or null`, `parameters?: TemplateParameters or null`, `scopes: list[DataScope]`, `metric_ids: list[string]`, `grain: string`, `snapshot: Snapshot`, `max_rows: integer`, `timeout_seconds: integer`
- **QueryResult** — `dataset_id: string`, `query_id: string`, `columns: list[ColumnDescriptor]`, `grain: string`, `snapshot: Snapshot`, `row_count: integer`, `coverage: AvailabilityStatus`, `warnings?: list[string]`, `rows: list[map[string, string or boolean or integer or number or null]]`, `returned_count: integer`, `offset: integer`, `truncated: boolean`, `elapsed_ms: number`, `validation_status: "verified"`
- **RejectedQuery** — `status: "rejected"`, `query_id: string`, `issues: list[string]`
- **Snapshot** — `manifest_ids: list[string]`, `versions: list[TableVersionRef]`
- **TemplateParameters** — `window_n?: integer or null`, `venue?: home / away or null`, `as_of?: date or null`
- **ValidatedQuery** — `status: "approved"`, `ticket_id: string`, `request: QueryRequest`, `normalized_sql: string`, `resolved_columns: map[string, list[string]]`, `expected_columns: list[ColumnDescriptor]`, `resource_checks: list[string]`

### backend.contracts.dashboards

- **Axes** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `x_field: string`, `y_field: string`, `series_field?: string or null`, `x_label?: string or null`, `y_label?: string or null`
- **Bar** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `x_field: string`, `y_field: string`, `series_field?: string or null`, `x_label?: string or null`, `y_label?: string or null`, `type: "bar"`, `variant?: group / stack`
- **Component** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`
- **DashboardDatasetResponse** — `dataset_id: string`, `query_id: string`, `columns: list[ColumnDescriptor]`, `grain: string`, `snapshot: Snapshot`, `row_count: integer`, `coverage: AvailabilityStatus`, `warnings?: list[string]`, `rows: list[map[string, string or boolean or integer or number or null]]`, `returned_count: integer`, `offset: integer`, `truncated: boolean`, `elapsed_ms: number`, `validation_status: "verified"`, `dashboard_id: string`
- **DashboardSpec** — `dashboard_id: string`, `request_id: string`, `title: string`, `description?: string or null`, `provenance: list[Provenance]`, `excluded_scopes?: list[DataScope]`, `warnings?: list[string]`, `datasets: list[DatasetDescriptor]`, `components: list[KPI or Bar or Line or Scatter or TableComponent]`
- **KPI** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `type: "kpi"`, `value_field: string`, `metric_id: string`, `unit: string`, `decimals: integer`
- **Line** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `x_field: string`, `y_field: string`, `series_field?: string or null`, `x_label?: string or null`, `y_label?: string or null`, `type: "line"`
- **Provenance** — `scope: DataScope`, `source_ids: list[SourceID]`, `snapshot: Snapshot or null`, `as_of: date or null`, `verified_at_utc: date-time or null`, `coverage: AvailabilityStatus`, `quality: QualityStatus`, `gaps: list[string]`
- **Scatter** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `x_field: string`, `y_field: string`, `series_field?: string or null`, `x_label?: string or null`, `y_label?: string or null`, `type: "scatter"`
- **TableComponent** — `component_id: string`, `dataset_id: string`, `title: string`, `subtitle?: string or null`, `column_span: integer`, `order: integer`, `empty_state: available / partial / no_data / unavailable`, `type: "table"`, `fields: list[string]`, `page_size?: integer`

### backend.contracts.api

- **AgenticRequest** — `mode: "agentic"`, `prompt: string`, `filters?: Filters or null`, `output_preference?: auto / chart / dashboard`, `chart_type?: bar / line / scatter / table / kpi or null`, `idempotency_key: string`
- **AnalysisAccepted** — `request_id: string`, `state: "queued"`, `status_url: string`
- **AnalysisStatusResponse** — `request_id: string`, `state: AnalysisState`, `stage: string`, `summary: string`, `scopes: list[DataScope]`, `clarification?: ClarificationRequest or null`, `approval_id?: string or null`, `dashboard_id?: string or null`, `warnings?: list[string]`, `error?: ErrorInfo or null`
- **BaselineRequest** — `mode: "baseline"`, `scopes: list[DataScope]`, `analysis_template_id: string`, `parameters: TemplateParameters`, `idempotency_key: string`
- **CancelRequest** — `reason?: string or null`
- **CompetitionFilter** — `country_id?: string or null`
- **Country** — `country_id: string`, `name: string`
- **Filters** — `country_ids?: list[string]`, `competition_ids?: list[string]`, `season_ids?: list[string]`, `team_ids?: list[string]`, `date_from?: date or null`, `date_to?: date or null`
- **Health** — `ready: boolean`, `dependencies: map[string, boolean]`
- **Page** — `offset?: integer`, `limit?: integer`
- **ProgressEvent** — `event_id: string`, `sequence: integer`, `request_id: string`, `timestamp_utc: date-time`, `state: AnalysisState`, `stage: string`, `message: string`
- **RunDetail** — `metric: RunMetric`, `quality_reports: list[QualityReport]`

### backend.contracts.monitoring

- **Benchmark** — `benchmark_id: string`, `scenario_id: string`, `config_id: string`, `run_id: string`, `repeat_index: integer`, `fixture_id: string`, `fixture_version: string`, `fixture_hash: string`, `provenance: real / synthetic`, `rows: integer`, `environment: string`, `timestamp_utc: date-time`, `expected_outcome: string`, `success: boolean`, `elapsed_ms: number`, `notes: string`
- **BenchmarkSummary** — `scenario_id: string`, `attempts: integer`, `successes: integer`, `total_cost: number or null`, `currency: string or null`
- **LLMBenchmark** — `benchmark_id: string`, `scenario_id: string`, `config_id: string`, `run_id: string`, `repeat_index: integer`, `fixture_id: string`, `fixture_version: string`, `fixture_hash: string`, `provenance: real / synthetic`, `rows: integer`, `environment: string`, `timestamp_utc: date-time`, `expected_outcome: string`, `success: boolean`, `elapsed_ms: number`, `notes: string`, `kind: "llm_optimization"`, `usage: ModelUsageMetric`, `retrieval_ms: number`, `sql_correct: boolean`, `quality_report_id: string`
- **LakehouseBenchmark** — `benchmark_id: string`, `scenario_id: string`, `config_id: string`, `run_id: string`, `repeat_index: integer`, `fixture_id: string`, `fixture_version: string`, `fixture_hash: string`, `provenance: real / synthetic`, `rows: integer`, `environment: string`, `timestamp_utc: date-time`, `expected_outcome: string`, `success: boolean`, `elapsed_ms: number`, `notes: string`, `kind: "lakehouse"`, `storage: parquet / delta / delta_optimized`, `operation: write / full_read / filtered_read / aggregation / incremental_insert`, `incremental_semantics: append / upsert or null`, `cache_policy: string`, `output_equal: boolean`, `storage_mb: number`, `file_count: integer`, `cpu_seconds: number or null`, `peak_ram_mb: number or null`, `optimization_ms: number or null`
- **ModelUsageMetric** — `run_id: string`, `mode: baseline / agentic`, `provider: string or null`, `model: string or null`, `calls: integer or null`, `input_tokens: integer or null`, `output_tokens: integer or null`, `total_tokens: integer or null`, `context_scope: full / relevant or null`, `model_latency_ms: number or null`, `tool_calls: integer`, `retries: integer`, `token_budget: integer or null`, `cost: number or null`, `currency: string or null`, `pricing_basis: string or null`
- **PipelineBenchmark** — `benchmark_id: string`, `scenario_id: string`, `config_id: string`, `run_id: string`, `repeat_index: integer`, `fixture_id: string`, `fixture_version: string`, `fixture_hash: string`, `provenance: real / synthetic`, `rows: integer`, `environment: string`, `timestamp_utc: date-time`, `expected_outcome: string`, `success: boolean`, `elapsed_ms: number`, `notes: string`, `kind: "pipeline"`, `mode: baseline / agentic`, `task: duplication / missing_score / invalid_score / schema_change / sql / missing_scope`, `quality: QualityMetric`, `resources: StageMetric`, `model_usage: ModelUsageMetric`, `total_cost: number or null`, `currency: string or null`, `cost_basis: string or null`
- **QualityMetric** — `run_id: string`, `scenario_id: string`, `rule_id: string`, `known_errors: integer or null`, `detected: integer`, `proposed_corrections: integer`, `verified_corrections: integer`, `quarantined: integer`, `false_positives: integer or null`, `verified_count: integer`, `interventions: integer`, `status: QualityStatus`, `quality_report_id: string`
- **RunMetric** — `request_id: string`, `run_id: string`, `job_id?: string or null`, `tool_id?: string or null`, `query_id?: string or null`, `scope: DataScope`, `mode: baseline / agentic`, `stage: string`, `started_at_utc: date-time`, `ended_at_utc: date-time`, `elapsed_ms: number`, `status: success / partial / failed / cancelled / budget_exceeded`, `error?: ErrorInfo or null`, `attempt: integer`, `retries: integer`, `records_in?: integer or null`, `records_out?: integer or null`, `records_changed?: integer or null`, `records_skipped?: integer or null`, `bytes_read?: integer or null`, `bytes_written?: integer or null`, `bytes_downloaded?: integer or null`, `file_count?: integer or null`, `cpu_seconds?: number or null`, `peak_ram_mb?: number or null`, `measurement_scope?: string or null`, `stage_metric_ids: list[string]`
- **StageMetric** — `request_id: string`, `run_id: string`, `job_id?: string or null`, `tool_id?: string or null`, `query_id?: string or null`, `scope: DataScope`, `mode: baseline / agentic`, `stage: string`, `started_at_utc: date-time`, `ended_at_utc: date-time`, `elapsed_ms: number`, `status: success / partial / failed / cancelled / budget_exceeded`, `error?: ErrorInfo or null`, `attempt: integer`, `retries: integer`, `records_in?: integer or null`, `records_out?: integer or null`, `records_changed?: integer or null`, `records_skipped?: integer or null`, `bytes_read?: integer or null`, `bytes_written?: integer or null`, `bytes_downloaded?: integer or null`, `file_count?: integer or null`, `cpu_seconds?: number or null`, `peak_ram_mb?: number or null`, `measurement_scope?: string or null`

## Verification and module handoff

Run from the repository root with Python 3.14 and the packages in requirements.txt. Import `DataScope` from backend.contracts and import domain models from their named submodules. For example, `from backend.contracts.tables import registry` and `registry()["silver.matches"].schema` give the physical match schema.

```sh
python -m pip install -r requirements.txt
python -m pytest -p no:cacheprovider tests -q -rs
python -m tools.generate_contract_types
node tools/check_contract_examples.cjs
```

The verifier looks for these files relative to the repository root.

- `openligadb_samples/bundesliga_sample.json`
- `openfootball_samples/bundesliga_sample.csv`

It also checks those paths under `initial data study/`, matching the ingestion branch. The verifier skips if the samples are absent. To test local copies, set `BUNDESLIGA_JSON_PATH` and `BUNDESLIGA_CSV_PATH`. Use an English time locale. Set `TYPESCRIPT_PACKAGE_PATH` to an installed TypeScript package directory if Node cannot resolve it locally.

Contract tests run without Docker. Follow the [fixture guide](../tests/fixtures/README.md) to run the separate Spark Connect and Airflow checks. Delta publication, production SQL authorization, storage FK enforcement and end-to-end application services require owner integration tests.

| Owner | Input and immediate boundary |
|---|---|
| 1, ingestion and Engineering Agent | Retrieve bytes and source versions, record checks and advance checkpoints through Member 2. Own the job registry, engineering approvals and orchestration through candidate, Silver, Gold and publication. |
| 2, storage and quality | Own Bronze persistence, checkpoint storage, candidate preparation, quality, Silver, catalog reads and atomic publication. Provide persisted evidence and versioned outputs to Members 1, 3 and 4. |
| 3, analytics and API | Own the analysis workflow, approved query execution against the scope-specific publications, and the HTTP routes for results, catalog and approvals. |
| 4, Gold and renderer | Own the Gold refresh from pinned verified Silver. Return Gold versions to Member 1 for Member 2 to publish. Render Member 3's verified dashboard and dataset responses. |

| Scenario | Shared handoff and recovery |
|---|---|
| First full season | Member 1 acquires the season and passes bytes to Member 2, then saves the verified round evidence. Member 2 prepares and merges the candidate. Member 4 refreshes pinned Silver. Member 3 reads the successful publication. Failed round verification leaves that round pending acquisition. |
| Incremental matchday | Member 1 saves changed units with receipts. Member 2 prepares the season candidate from changed and still-current evidence. Failed saves leave their old checkpoints in place. |
| Unchanged source | Member 1 records the source checks and receives an empty ingestion result. Member 2 evaluates freshness against the prior publication and checks for pending processing. |
| Failed downstream work | The shared job result records the failure. Member 1 resumes from pending checkpoint references or valid pinned job outputs. Member 3 can reference the last verified publication subject to readiness policy. |
| Historical correction | Member 2 commits corrected Silver. Member 4 rebuilds affected Gold cutoffs. Member 2 activates both pinned layers together after validation. |
| Multi-season comparison | Member 3 resolves each scope's publication and executes against its pinned versions. Member 4 renders the verified comparison result. Unavailable scopes follow the request's coverage policy. |
| Human approval | Member 3 exposes Member 1's durable approval request and submits the authenticated decision. Member 2 applies the reviewed transformation only with matching approval. A rejection leaves the operation unapplied. |

The synthetic Harbour fixtures have two eligible matches through April 10, three goals, one home win, one draw and four team facts. Beacon has four sporting points and a 50% clean-sheet rate. One later fixture lacks an outcome. The changed CSV version is a separate conflict scenario. See the [fixture inventory and temporary-table instructions](../tests/fixtures/README.md).

Producer and consumer owners review changes together. Preserve wire keys, identity and table grain. Add optional fields for compatible evolution. Breaking changes require a reviewed version change, migration plan, synchronized fixtures, TypeScript regeneration, validation and a contract reference update. The supplied academic brief and external project scope retain the architecture, two agents, traditional baseline, optimization studies and functional validation responsibilities.
