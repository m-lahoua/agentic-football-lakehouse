# Data Source Feasibility Study

**Project:** Agentic Football Data Lakehouse  
**Responsible:** Member 1 — Data Ingestion & Engineering

## 1. OpenLigaDB

### 1.1 Overview

OpenLigaDB is a free, community-maintained REST API providing football
data in JSON format. No registration or API key is required.
Access is subject to a fair-use policy.

- [API Documentation](https://api.openligadb.de/index.html)
- [Terms of Use](https://openligadb.de/en/terms-of-use)
- [License — ODbL 1.0](https://openligadb.de/en/license)
- [Exploratory Notebook](./01_openligadb.ipynb)
- [JSON Sample](./openligadb_samples/bundesliga_sample.json)

### 1.2 Data Coverage

The API returned 672 football competition-season records.
The Bundesliga (`bl1`) has the most extensive identified coverage,
with 26 seasons from 2001/2002 to 2026/2027.

We selected the 2019/2020 Bundesliga season for detailed analysis.

| Metric | Result |
|---|---:|
| Matches | 306/306 |
| Teams | 18/18 |
| Matchdays | 34/34 |
| Duplicate matches | 0 |
| Missing final scores | 0 |
| Missing half-time scores | 0 |
| Top-level JSON attributes | 17 |
| Columns after flattening | 34 |
| File size | 585.43 KB |

### 1.3 Data Structure

Each JSON record represents one match containing the following
important nested structures.

| Attribute | Content |
|---|---|
| `team1` | Home team |
| `team2` | Away team |
| `group` | Matchday information |
| `matchResults[]` | Half-time and final scores |
| `goals[]` | Individual goal events |
| `location` | Stadium information |

### 1.4 Data Quality Issues and Recommendations

**For Member 2 — Silver Layer**

| Issue | Finding | Recommended handling |
|---|---|---|
| Missing attendance | 77.45% | Keep null, never replace with zero |
| Missing stadium names | 75.82% | Keep optional |
| Missing Wikidata IDs | 22.22% per team side | Use alternative team mappings |
| Empty team abbreviations and group names | 100% | Exclude from current analytical model |
| Blank player names | 6 events | Convert empty strings to null |
| Invalid player IDs | 6 IDs equal to zero | Convert to null |
| Inconsistent season type | String or integer depending on endpoint | Standardize to integer |
| Inconsistent competition names | Multiple spellings and shortcuts | Maintain canonical mappings |
| Inconsistent goal events | 12 matches (3.92%) | Flag suspicious events separately |

#### Important: Goal inconsistencies

We found 994 individual goal events, while final scores indicate
only 982 goals.

The 12 additional events consist of:

- 11 events recording a 0–0 score with no scoring team.
- 1 event exceeding the final match score.

Temporarily excluding these events reconciled the goal counts
of all 306 matches.

**Use `matchResults` for calculating team-level goals and results.
Never rely directly on the length of the `goals` array.**

Extract results using `resultTypeKind`:

- `HalfTime` for half-time scores.
- `After90Minutes` for final scores in this competition.

Preserve suspicious events in Bronze and flag them during Silver
processing. Their underlying cause remains unknown.

#### Additional transformation recommendations

- Preserve original JSON records in Bronze.
- Use `matchDateTimeUTC` as the primary kickoff timestamp.
- Normalize `matchResults` and `goals` separately to avoid
  multiplying rows when exploding arrays.
- Keep matches with missing optional information.
- Maintain separate quality statuses for matches and goal events.
- Use canonical team identifiers when integrating multiple sources.

### 1.5 Incremental Ingestion

OpenLigaDB supports retrieval at different levels.

| Endpoint | Purpose | Payload |
|---|---|---:|
| `/getmatchdata/bl1/2019` | Full season | 585.43 KB |
| `/getmatchdata/bl1/2019/1` | Single matchday | 17.28 KB |
| `/getlastchangedate/bl1/2019/1` | Check for modifications | 25 bytes |

The change-detection timestamp matched the latest modification
recorded in our sampled matchday.

Retrieving one matchday reduced the response payload by 97.05%
compared with retrieving the full season.

One historical match was updated 43 days after the season ended.
Incremental ingestion must therefore account for historical
corrections.

**Proposed strategy:** Store modification checkpoints per matchday,
check for changes, retrieve modified matchdays and update checkpoints
after successful ingestion.

### 1.6 Analytics Feasibility

| Analytics | Availability |
|---|---|
| Wins, draws, losses and standings | Supported |
| Goals, goal difference and clean sheets | Supported |
| Win rate and points per match | Supported |
| Home and away performance | Supported |
| Half-time performance | Supported |
| Top goalscorers and penalties | Requires event validation |
| Goals by minute | Requires event validation |
| Attendance and stadium analytics | Unreliable |
| Possession, xG, shots, assists and passes | Unavailable in sample |

All 10 KPI consistency checks passed.

| Example KPI | Result |
|---|---:|
| Total goals | 982 |
| Average goals per match | 3.21 |
| Home win rate | 40.20% |
| Away win rate | 37.58% |
| Draw rate | 22.22% |

### 1.7 Conclusion

**OpenLigaDB is recommended as our REST API and JSON source.**

It provides sufficient information for result-based football analytics
and supports incremental retrieval.

Its main limitations are incomplete optional attributes and unreliable
individual goal events. These anomalies also provide useful real-world
scenarios for evaluating our Data Engineering Agent.

The findings apply to the studied 2019/2020 Bundesliga season.
Additional seasons and competitions require their own validation.

---

## 2. OpenFootball

### 2.1 Overview

OpenFootball provides historical football datasets under the CC0 license.
We use its FootballCSV exports because the original German repository
primarily distributes TXT files.

- [Original repository](https://github.com/openfootball/deutschland)
- [CSV repository](https://github.com/footballcsv/deutschland)
- [Exploratory Notebook](./02_openfootball.ipynb)
- [CSV Sample](./openfootball_samples/bundesliga_sample.csv)

| Property | Result |
|---|---|
| Format | CSV |
| Encoding | UTF-8 |
| Delimiter | Comma |
| Authentication | None required for public CSV downloads |
| Bundesliga seasons | 58 (1963/64–2020/21) |
| Total Bundesliga CSV size | 0.92 MB |
| Last repository update | December 2020 |

### 2.2 Data Structure

Each row represents one fixture containing five attributes.

| Source column | Meaning | Recommended Silver column |
|---|---|---|
| `Round` or `Matchday` | Matchday number | `matchday` |
| `Date` | Match date | `match_date` |
| `Team 1` | Home team | `home_team` |
| `FT` | Final score (e.g. 2-1) | `ft_home`, `ft_away` |
| `Team 2` | Away team | `away_team` |

The CSV does not provide match IDs, team IDs, competition IDs,
kickoff times or modification timestamps.

Competition and season information must be extracted from the file
path or supplied during ingestion.

### 2.3 Historical Data Quality

Five representative seasons were investigated.

| Season | Teams | Fixtures | Valid results | Coverage |
|---|---:|---:|---:|---:|
| 1963/64 | 16 | 240 | 240 | 100% |
| 1985/86 | 18 | 306 | 306 | 100% |
| 2005/06 | 18 | 306 | 306 | 100% |
| 2019/20 | 18 | 306 | 306 | 100% |
| 2020/21 | 18 | 306 | 63 | 20.59% |

No duplicate fixtures or invalid dates were detected in the five samples.

**Important:** The 2020/21 season contains all 306 fixtures but only
63 results. Matchdays 8–34 have missing scores.

### 2.4 Recommendations for Member 2 — Silver Layer

| Issue | Recommended handling |
|---|---|
| Different column names (`Round`, `Matchday`) | Normalize both to `matchday` |
| Scores stored as strings (`2-1`) | Split into two integer columns |
| Dates stored as strings | Parse using `%a %b %d %Y` |
| Missing match identifiers | Create canonical match identifiers |
| Missing team identifiers | Maintain a team mapping table |
| Missing competition and season fields | Extract from source file paths |
| Missing final scores | Preserve null values and exclude from result-based KPIs |
| Different historical league sizes | Validate completeness using season-specific expectations |
| Inconsistent team names across providers | Map aliases to canonical team IDs |

For double round-robin competitions, expected matches can be calculated
using `N × (N - 1)`, where N is the verified number of participating teams.

Do not hardcode 306 matches for every historical season.

After resolving team identities, a candidate fixture key for these
Bundesliga seasons is:

`competition_id + season + home_team_id + away_team_id`

Never interpret missing scores as 0–0 draws.

### 2.5 Incremental Ingestion

All 58 Bundesliga CSV files have Git blob SHA identifiers.

Since individual records contain no modification timestamps, file-level
change detection is recommended.

- Store each file path and SHA during ingestion.
- Compare identifiers against the latest repository metadata.
- Skip unchanged files.
- Retrieve and reprocess new or modified files.

The repository is primarily suitable for historical backfill.
OpenLigaDB should handle recent data and regular updates.

### 2.6 Analytics Feasibility

The 2019/20 sample contained 306 valid matches, 18 teams and 982 goals.
All 11 calculated competition-level KPIs matched OpenLigaDB's aggregate
results.

| Analytics | Availability |
|---|---|
| Wins, draws, losses and calculated standings | Supported |
| Goals, goal difference and clean sheets | Supported |
| Home and away performance | Supported |
| Historical team performance | Supported for validated seasons |
| Half-time statistics | Unavailable |
| Players and individual goal events | Unavailable |
| Attendance and stadium information | Unavailable |
| Advanced statistics (xG, possession, shots) | Unavailable |

### 2.7 Conclusion

**OpenFootball CSV exports are recommended for historical ingestion.**

Use validated historical seasons through 2019/20 and prefer OpenLigaDB
for subsequent seasons, subject to coverage verification.

FootballCSV is an export of OpenFootball. Some datasets in the original
OpenFootball repository are derived from OpenLigaDB, although the upstream
origin of our historical CSV sample remains unconfirmed.

Individual fixture consistency and team-name reconciliation will be
examined in the cross-source comparison.

---

## 3. Cross-Source Comparison

[Comparison Notebook](./03_data_comparison.ipynb)

Both datasets were compared using the 2019/2020 Bundesliga season
to evaluate their compatibility and establish integration rules.

### 3.1 Team Entity Resolution

Four teams have different names across the two providers.

| OpenFootball | OpenLigaDB | OpenLigaDB ID |
|---|---|---:|
| Bayern München | FC Bayern München | 40 |
| Bor. Mönchengladbach | Borussia Mönchengladbach | 87 |
| TSG 1899 Hoffenheim | TSG Hoffenheim | 175 |
| Werder Bremen | SV Werder Bremen | 134 |

| Matching method | Matched | Matching rate |
|---|---:|---:|
| Exact team names | 14/18 | 77.78% |
| Basic text normalization | 14/18 | 77.78% |
| Explicit team mapping | 18/18 | 100% |
| Fixtures before mapping | 182/306 | 59.48% |
| Fixtures after mapping | 306/306 | 100% |

Four inconsistent team names prevented 124 fixtures from matching.
Explicit mappings resolved all of them.

**Member 2 should maintain a team mapping table with canonical team
identifiers and provider-specific aliases.** Basic string normalization
alone is insufficient.

### 3.2 Cross-Source Consistency

After applying the team mappings, both providers agreed on every
compared fixture.

| Validation | Agreement |
|---|---:|
| Fixtures | 306/306 |
| Final scores | 306/306 |
| Match dates | 306/306 |
| Matchdays | 306/306 |
| Team-level KPI values | 234/234 |
| Integration validation checks | 12/12 |

These results apply to the selected season. Other seasons require
independent validation.

### 3.3 Deduplication

Simply combining both datasets produces duplicated observations.

| Indicator | Naive integration | After deduplication |
|---|---:|---:|
| Matches | 612 | 306 |
| Total goals | 1964 | 982 |
| Home wins | 246 | 123 |
| Away wins | 230 | 115 |
| Draws | 136 | 68 |
| Average goals | 3.21 | 3.21 |

**Preserve all 612 source observations in Bronze and publish 306
canonical matches in Silver.**

For the studied competition, the following composite key successfully
identified corresponding fixtures after team resolution:

`competition_id + season + home_team_id + away_team_id`

Dates and scores should be compared after matching to detect conflicts.

### 3.4 Integration Recommendations for Member 2

| Situation | Recommended handling |
|---|---|
| Both sources agree | Create one canonical match |
| Only one source provides a match | Use the validated available record |
| Team names differ | Apply verified alias mappings |
| Unknown team encountered | Flag for entity resolution |
| CSV score missing | Use validated OpenLigaDB result if available |
| Conflicting scores or dates | Flag for investigation before merging |
| Additional JSON attributes | Enrich the canonical record |
| Historical match updated | Preserve history and refresh affected records |

Keep source references for each canonical match to ensure traceability.

### 3.5 Proposed Common Silver Schema

| Attribute | Type | Description |
|---|---|---|
| `match_id` | String | Canonical match identifier |
| `competition_id` | String | Canonical competition identifier |
| `season` | Integer | Season starting year |
| `matchday` | Integer | Competition round |
| `match_date` | Date | Local match date |
| `kickoff_utc` | Timestamp | Nullable, provided by OpenLigaDB |
| `home_team_id` | String | Canonical home team identifier |
| `away_team_id` | String | Canonical away team identifier |
| `ft_home` | Integer | Nullable home goals |
| `ft_away` | Integer | Nullable away goals |
| `ht_home` | Integer | Nullable half-time home goals |
| `ht_away` | Integer | Nullable half-time away goals |
| `quality_status` | String | Validation status |

Store individual goal events separately and maintain source-to-canonical
mappings for data lineage.

This schema is a preliminary recommendation to be finalized with
the team.

---

## 4. Final Feasibility Conclusion

**Both sources are suitable for the proposed football Lakehouse.**

| Source | Primary responsibility |
|---|---|
| OpenFootball via FootballCSV | Historical CSV ingestion |
| OpenLigaDB | REST API, JSON ingestion, incremental updates and enrichment |

### Recommended coverage strategy

| Period | Source |
|---|---|
| 1963/64–2000/01 | OpenFootball |
| 2001/02–2019/20 | Both sources, with reconciliation |
| 2020/21 onward | OpenLigaDB |

Coverage must be validated before publishing each season.
The independence of the underlying historical observations remains
unconfirmed.

### Opportunities for Agentic Data Engineering

The study identified several real scenarios suitable for evaluating
traditional and agentic approaches:

- Schema evolution (`Matchday` versus `Round`).
- Inconsistent team names and entity resolution.
- Missing results in historical datasets.
- Inconsistent individual goal events.
- Cross-source duplication and conflict detection.

The available data supports result-based football analytics and
provides realistic data engineering challenges.

Additional synthetic datasets may be generated separately for
large-scale performance and storage benchmarks.