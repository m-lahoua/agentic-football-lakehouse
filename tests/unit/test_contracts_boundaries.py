from datetime import date
from hashlib import sha256
import csv
import io
import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from backend.contracts import agents, api, bronze, catalog, common, dashboards, engineering, gold, monitoring, silver, sql
from backend.contracts.tables import registry
from tools.generate_contract_types import TARGET, render

ROOT = Path(__file__).resolve().parents[1] / "fixtures"


def data(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def decode(model, value):
    return TypeAdapter(model).validate_json(json.dumps(value))


def fixture(model, path):
    return decode(model, data(path))


def rejected(model, value):
    with pytest.raises(ValidationError):
        decode(model, value)


def test_schema_registry():
    tables = registry()
    assert len(tables) == len(bronze.TABLES + silver.TABLES + gold.TABLES) == 22
    for t in tables.values():
        columns = {c.name:c for c in t.columns}
        assert len(columns) == len(t.columns) and set(t.key) <= columns.keys()
        assert all(not columns[k].nullable for k in t.key)
        assert not {"ft_home","ft_away","ht_home","season"} & columns.keys()
    cols = {c.name:(c.datatype,c.nullable) for c in tables["silver.matches"].columns}
    assert cols["home_goals"] == ("int",True)
    assert cols["kickoff_utc"] == ("timestamp",True)
    assert cols["match_id"] == ("string",False)
    assert set(silver.Match.model_fields) - {"schema_version"} == set(cols)
    for metric in gold.KPI_REGISTRY.values():
        assert set(metric.required_fields) <= {c.name for c in tables[metric.source_table].columns}


def test_scopes_identity_and_budget():
    s = decode(common.DataScope, {"competition_id":"syn", "season_id":"syn:a", "date_from":"2030-01-01"})
    rejected(common.DataScope, dict(s.model_dump(mode="json"),date_to="2029-12-31"))
    rejected(common.DataScope, dict(s.model_dump(mode="json"),team_ids=["a","a"]))
    def mid(scope, a="t1", b="t2"):
        return common.match_id(scope,a,b,double_round_robin=True)
    assert mid(s) == mid(s.model_copy(update={"date_from":date(2030,2,1)}))
    assert len({mid(s),mid(s,"t2","t1"),mid(s.model_copy(update={"season_id":"syn:b"}))}) == 3
    with pytest.raises(ValueError):
        common.match_id(s,"a","b",double_round_robin=False)
    slots = [common.match_id(s,"a","b",double_round_robin=False,fixture_discriminator=k) for k in ["leg1","leg2"]]
    assert slots[0] != slots[1]
    aliases = data("silver/source_entity_map.json")
    assert {r["canonical_id"] for r in aliases if r["original_name"] in ("Beacon","Beacon Athletic")} == {common.team_id("synthetic:club:0")}
    req = fixture(agents.EngineeringRequest,"agents/request.json")
    for unsafe in [True,-1,2**53,"1"]:
        rejected(common.Budget,dict(req.remaining_budget.model_dump(), max_tokens=unsafe))
    rejected(agents.EngineeringRequest,dict(data("agents/request.json"),created_at_utc="2030-04-01T12:00:00"))
    rejected(agents.EngineeringRequest,dict(data("agents/request.json"),raw_payload_json="{}"))


def test_raw_replay():
    observations = fixture(list[bronze.RawObservationEnvelope],"bronze/observations.json")
    manifests = fixture(list[bronze.IngestionManifestItem],"bronze/manifests.json")
    checkpoints = fixture(list[bronze.IngestionCheckpoint],"bronze/checkpoints.json")
    assert len({o.observation_id for o in observations}) == 6
    for m in manifests:
        raw=(ROOT/m.object_uri).read_bytes()
        assert m.byte_count == len(raw) and m.object_sha256 == sha256(raw).hexdigest()
    assert all(o.payload_hash not in {m.object_sha256 for m in manifests} for o in observations)
    assert {(l["observation_id"],l["manifest_item_id"]) for l in data("bronze/links.json")} == {
        (o.observation_id, "item-"+o.source_id) for o in observations}
    first=observations[0]
    replay=decode(bronze.APIObservation,dict(first.model_dump(mode="json"),run_id="retry"))
    assert replay.observation_id == first.observation_id and first.source_updated_at_utc is None
    changed=json.loads(first.raw_payload_json)
    changed["lastUpdateDateTime"]="2030-04-02T15:31:00"
    h=common.digest(changed)
    new=decode(bronze.APIObservation,dict(first.model_dump(mode="json"),raw_payload_json=json.dumps(changed),
               payload_hash=h,observation_id=common.stable_id(first.source_id,first.source_match_id,h)))
    assert first.observation_id != new.observation_id
    changed_cp=fixture(bronze.FileCheckpoint,"bronze/changed_checkpoint.json")
    changed_manifest=fixture(bronze.IngestionManifestItem,"bronze/changed_manifest.json")
    assert changed_cp.blob_sha != checkpoints[1].blob_sha and changed_cp.object_sha256 == changed_manifest.object_sha256
    assert changed_manifest.object_sha256 == sha256((ROOT/changed_manifest.object_uri).read_bytes()).hexdigest()
    row=observations[1]
    assert row.observation_id != common.stable_id(row.source_id,row.repository,row.file_path,changed_cp.blob_sha,str(row.row_number))
    assert fixture(bronze.IngestionResult,"agents/no_op.json").checkpoint == checkpoints[1]
    for path,key in [("raw/synthetic.csv","Round"),("raw/synthetic_matchday.csv","Matchday")]:
        rows=list(csv.DictReader((ROOT/path).read_text().splitlines()))
        assert rows[2]["FT"] == "" and rows[1]["FT"] == "0-0" and rows[0][key] == "1"


def test_silver_and_gold():
    matches=fixture(list[silver.Match],"silver/matches.json")
    assert [m.eligible for m in matches] == [True,True,False]
    row=data("silver/matches.json")[1]
    for values in [dict(home_goals=-1),dict(home_goals="0"),dict(home_goals=True),dict(away_goals=None),
                   dict(half_time_home_goals=1),dict(home_goals=None,away_goals=None)]:
        rejected(silver.Match,dict(row,**values))
    for values in [dict(status="unknown"),dict(result_quality_status="blocked"),dict(result_quality_status="not_evaluated")]:
        assert not decode(silver.Match,dict(row,**values)).eligible
    assert matches[1].eligible and matches[1].goal_event_quality_status == "warning"
    memberships={(r["season_id"],r["team_id"]) for r in data("silver/season_teams.json")}
    assert all((m.season_id,t) in memberships for m in matches for t in (m.home_team_id,m.away_team_id))
    facts=data("gold/team_match_facts.json")
    assert len(facts) == 2*sum(m.eligible for m in matches) == 4
    for m in matches:
        actual=[f for f in facts if f["match_id"]==m.match_id]
        if m.eligible:
            assert {f["team_id"] for f in actual} == {m.home_team_id,m.away_team_id}
            assert sum(f["goals_for"] for f in actual) == m.home_goals+m.away_goals
        else:
            assert not actual
    assert sum(f["outcome"]=="win" for f in facts) == sum(f["outcome"]=="loss" for f in facts)
    league,=data("gold/league_statistics.json")
    assert league["total_goals"] == sum(f["goals_for"] for f in facts) == 3
    for t in data("gold/team_performance.json"):
        team=[f for f in facts if f["team_id"]==t["team_id"]]
        assert sum(f["points_earned"] for f in team)==t["points"]
        for field, count in [("win_rate",sum(f["outcome"]=="win" for f in team)),
                             ("clean_sheet_rate",sum(f["clean_sheet"] for f in team))]:
            assert gold.ratio(count,len(team),percentage=True)==t[field]
    assert gold.ratio(None,2) is None and gold.ratio(0,0) is None
    assert {r["observation_id"] for r in data("silver/match_source_lineage.json")} == {r["observation_id"] for r in data("bronze/observations.json")}


def test_catalog_and_publication():
    states={p.stem:fixture(catalog.AvailabilityResponse,"catalog/"+p.name) for p in (ROOT/"catalog").glob("*.json") if p.stem in common.AvailabilityStatus._value2member_map_}
    assert {s.status.value for s in states.values()} == set(common.AvailabilityStatus)
    multi=catalog.ScopeReadiness(results=(states["ready"],states["missing"]))
    assert multi.status == "partial" and states["partial"].coverage.expected_results is None
    ready=data("catalog/ready.json")
    for field,value in [("expected_results",None),("eligible_results",1),("field_eligible_counts",{})]:
        rejected(catalog.AvailabilityResponse,dict(ready,coverage=dict(ready["coverage"],**{field:value})))
    rejected(catalog.PublicationManifest,dict(ready["manifest"],versions=ready["manifest"]["versions"][:1]))
    partial=decode(catalog.CoverageRecord,dict(ready["coverage"],expected_fixtures=306,observed_fixtures=306,
                   expected_results=306,eligible_results=63,expectation_evidence="Synthetic historical 2020/21 scenario"))
    assert partial.observed_fixtures-partial.eligible_results==243


def test_engineering_and_agents():
    for state in common.EngineeringOutcome:
        r=fixture(agents.EngineeringResponse,"agents/"+state.value+".json")
        assert r.scope_verified == (state=="success")
    valid=data("agents/success.json")
    for change in [dict(manifest=None),dict(verified_versions=[]),dict(scope_verified=False),dict(readiness="partial")]:
        rejected(agents.EngineeringResponse,dict(valid,**change))
    for s in ["queued","running","approval_required"]:
        job=fixture(engineering.JobStatus,"agents/job_"+s+".json")
        assert job.state==s
    rejected(engineering.JobStatus,dict(data("agents/job_approval_required.json"),approval_id=None))
    scope=valid["scope"]
    tr=dict(context=data("agents/job_running.json")["context"],candidate=dict(scope=scope,staging_ref="syn-stage"))
    for op in [dict(operation_id="run_shell"),dict(operation_id="map_team_alias",reviewed_mapping_id="syn-map")]:
        rejected(engineering.TransformRequest,dict(tr,operation=op))
    assert decode(engineering.TransformRequest,dict(tr,operation=dict(operation_id="parse_score",source_field="FT")))
    assert agents.valid_transition(common.AnalysisState.AWAITING_DATA,common.AnalysisState.CHECKING_CATALOG)
    assert not agents.valid_transition(common.AnalysisState.AWAITING_DATA,common.AnalysisState.QUERYING)
    req=fixture(agents.EngineeringRequest,"agents/request.json")
    intent=agents.ResolvedAnalysisIntent(request_id=req.parent_analytics_request_id,output_kind="chart",scopes=(req.scope,),
          metric_ids=req.required_metrics,dimensions=(),granularity="league",required_data=req.required_data,
          freshness_policy=req.freshness_policy,coverage_requirement=req.coverage_requirement,budget=req.remaining_budget)
    req.validate_parent(intent,intent.budget)
    with pytest.raises(ValueError):
        req.validate_parent(intent,intent.budget.model_copy(update={"max_retries":0}))


def test_typed_results_and_dashboard():
    r=data("dashboards/result.json")
    result=decode(sql.QueryResult,r)
    assert result.model_dump_json() == sql.QueryResult.model_validate_json(result.model_dump_json()).model_dump_json()
    for values in [dict(total_goals=True),dict(total_goals=2**53),dict(total_goals=None),dict(total_goals=float("nan")),
                   dict(extra=3),dict(as_of_date="2030-02-30")]:
        rejected(sql.QueryResult,dict(r,rows=[dict(r["rows"][0],**values)]))
    rejected(sql.QueryResult,dict(r,columns=r["columns"]*2))
    rejected(sql.QueryResult,dict(r,truncated=True))
    for name in ["dashboard","single","no_data"]:
        spec=fixture(dashboards.DashboardSpec,"dashboards/"+name+".json")
        if name!="no_data":
            spec.validate_dataset(result)
    d=data("dashboards/dashboard.json"); k,b,*_=d["components"]
    for c in [dict(k,metric_id="goals_per_match"),dict(k,unit="percent"),dict(k,column_span=0),
              dict(b,dataset_id="missing"),dict(b,type="javascript"),dict(b,type="scatter"),dict(b,y_field="as_of_date")]:
        rejected(dashboards.DashboardSpec,dict(d,components=[c]))
    rejected(dashboards.DashboardSpec,data("dashboards/invalid.json"))
    rejected(dashboards.DashboardSpec,dict(d,components=[k,k]))
    rejected(dashboards.DashboardSpec,dict(d,datasets=[dict(d["datasets"][0],row_count=2)]))
    request=dict(request_id="syn",query_id="syn-q",sql="SELECT total_goals FROM gold.league_statistics",
                 scopes=[d["provenance"][0]["scope"]],metric_ids=["total_goals"],grain="league",
                 snapshot=r["snapshot"],max_rows=10,timeout_seconds=5)
    rejected(sql.QueryRequest,dict(request,analysis_template_id="another"))
    rejected(sql.ValidatedQuery,request)
    ticket=dict(status="approved",ticket_id="ticket",request=request,normalized_sql=request["sql"],
                resolved_columns={"gold.league_statistics":["total_goals"]},expected_columns=r["columns"],resource_checks=["bounded"])
    assert decode(sql.ValidatedQuery,ticket)
    rejected(sql.ValidatedQuery,dict(ticket,resolved_columns={"bronze.secret":["body"]}))


def test_api_types_and_schema_roundtrip():
    for typ,name in [(api.CreateAnalysisRequest,"baseline"),(api.CreateAnalysisRequest,"agentic"),
                     (api.AnalysisAccepted,"accepted"),(api.ProgressEvent,"progress"),(api.AnalysisStatusResponse,"completed")]:
        value=fixture(typ,"api/"+name+".json")
        assert TypeAdapter(typ).validate_json(value.model_dump_json())==value
    rejected(api.CreateAnalysisRequest,dict(data("api/agentic.json"),prompt="   "))
    rejected(api.CreateAnalysisRequest,dict(data("api/baseline.json"),prompt="hello"))
    rejected(api.Filters,dict(date_from="2030-05-01",date_to="2030-01-20"))
    rejected(api.AnalysisStatusResponse,dict(data("api/completed.json"),state="querying"))
    assert TARGET.read_text(encoding="utf8")==render()


def test_monitoring():
    baseline,agent=fixture(list[monitoring.ModelUsageMetric],"monitoring/usage.json")
    assert baseline.calls==0 and baseline.cost is None and agent.total_tokens==25
    rejected(monitoring.ModelUsageMetric,dict(baseline.model_dump(mode="json"),calls=None))
    rejected(monitoring.ModelUsageMetric,dict(agent.model_dump(mode="json"),model_latency_ms=-1))
    for record in fixture(list[monitoring.BenchmarkRecord],"monitoring/benchmarks.json"):
        buf=io.StringIO()
        writer=csv.writer(buf); writer.writerow([record.benchmark_id,record.model_dump_json()]); buf.seek(0)
        assert TypeAdapter(monitoring.BenchmarkRecord).validate_json(next(csv.reader(buf))[1])==record
    base=dict(scenario_id="syn",attempts=3,total_cost=12.,currency="USD")
    assert monitoring.BenchmarkSummary(**base,successes=0).cost_per_success is None
    summary=monitoring.BenchmarkSummary(**base,successes=2)
    assert summary.cost_per_success == 6 and summary.success_rate == pytest.approx(200/3)


def test_fixture_table_shapes():
    tables=registry()
    for folder in ["silver","gold"]:
        for path in (ROOT/folder).glob("*.json"):
            name="quarantine.records" if path.stem=="quarantine" else f"{folder}.{path.stem}"
            t=tables[name]
            rows=data(f"{folder}/{path.name}")
            assert len({tuple(row[k] for k in t.key) for row in rows})==len(rows)
            for row in rows:
                assert row.keys()=={c.name for c in t.columns}
                assert all(row[c.name] is not None or c.nullable for c in t.columns)


def test_native_score_and_header_rules():
    assert bronze.round_column(("\ufeff Round ", "FT")) == bronze.round_column(("Matchday", "FT")) == 0
    with pytest.raises(ValueError):
        bronze.round_column(("Round", "Matchday"))
    assert bronze.csv_score(" 0-0 ") == (0, 0) and bronze.csv_score(" ") is None
    for value in ("1-", "-1-2", "1:2", "1.5-0", "١-٠"):
        with pytest.raises(ValueError):
            bronze.csv_score(value)
    api_rows = data("raw/synthetic.json")
    for raw, row in zip(api_rows, data("silver/matches.json")):
        full = bronze.result_pair(raw["matchResults"][::-1], "After90Minutes")
        assert full == ((row["home_goals"], row["away_goals"]) if raw["matchIsFinished"] else None)
    with pytest.raises(ValueError):
        bronze.result_pair(api_rows[0]["matchResults"] * 2, "After90Minutes")
    event, = fixture(list[silver.GoalEvent], "silver/goal_events.json")
    match = fixture(list[silver.Match], "silver/matches.json")[1]
    assert not event.agrees_with_result(match, (0, 0)) and match.eligible


def test_catalog_discovery_and_resume():
    registrations = catalog.source_registrations()
    assert {s.source_id for s in registrations} == set(common.SourceID)
    assert all(s.capabilities[0].scope.season_id == "de-bundesliga-1:2019" for s in registrations)
    for t in registry().values():
        d = catalog.table_descriptor(t.name)
        assert d.grain == t.grain and d.key == t.key and d.version is None
    multi = fixture(catalog.ScopeReadiness, "catalog/multi_scope.json")
    assert multi.status == "partial" and len(multi.results) == 2
    ongoing = fixture(catalog.CoverageRecord, "catalog/ongoing_coverage.json")
    assert ongoing.eligible_results == ongoing.expected_results < ongoing.observed_fixtures
    report = fixture(catalog.QualityReport, "catalog/quality_report.json")
    assert report.report_id in multi.results[0].manifest.quality_report_ids
    state = fixture(agents.WorkflowState, "agents/state.json")
    assert state == agents.WorkflowState.model_validate_json(state.model_dump_json())
    rejected(agents.WorkflowState, dict(data("agents/state.json"), attempted_gap_fingerprints=["same","same"]))
