from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import TypeAdapter, ValidationError

from backend.contracts import api, bronze, catalog, engineering, sql
from backend.contracts.common import AvailabilityStatus, DataScope, EngineeringOutcome, ErrorInfo, TableVersionRef

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def fixture(model, path):
    return TypeAdapter(model).validate_json((FIXTURES / path).read_bytes())


def test_downstream_retry_uses_pending_persisted_evidence_after_ingestion_no_op():
    published = fixture(catalog.AvailabilityResponse, "catalog/ready.json").manifest
    saved = fixture(list[bronze.IngestionCheckpoint], "bronze/checkpoints.json")
    assert published.source_checkpoint_refs == tuple(checkpoint.checkpoint_ref for checkpoint in saved)
    changed = fixture(bronze.FileCheckpoint, "bronze/changed_checkpoint.json")
    checkpoints = Mock(spec=bronze.CheckpointStore)
    checkpoints.list_for_season.return_value = (saved[0], changed)
    checkpoints.get_checkpoint_evidence.return_value = changed
    quality = Mock(spec=engineering.QualityPort)
    quality.list_pending_checkpoint_refs.return_value = (changed.checkpoint_ref,)
    jobs = Mock(spec=engineering.JobReader)

    status = fixture(engineering.JobStatus, "agents/job_running.json")
    job = engineering.JobRef(job_id=status.job_id, context=status.context, submitted_at_utc=status.submitted_at_utc)
    jobs.get_job_result.return_value = engineering.JobResult(
        job=job, completed_at_utc=status.updated_at_utc, outcome=EngineeringOutcome.FAILED, output=None,
        error=ErrorInfo(code="internal_error", message="Gold refresh failed", retryable=True),
    )
    no_op = fixture(bronze.IngestionResult, "agents/no_op.json")
    assert jobs.get_job_result(job.job_id).error.retryable and no_op.checkpoints == []

    scope = changed.scope
    season = (scope.competition_id, scope.season_id)
    pending_ref, = quality.list_pending_checkpoint_refs(*season)
    pending = checkpoints.get_checkpoint_evidence(pending_ref)
    assert pending.manifest_item_id == "syn-item-changed" and pending_ref not in published.source_checkpoint_refs
    current_refs = tuple(checkpoint.checkpoint_ref for checkpoint in checkpoints.list_for_season(*season))
    quality.prepare_candidate.return_value = engineering.CandidateInput(
        scope=scope, staging_ref="syn-bronze-candidate", source_checkpoint_refs=current_refs,
    )
    candidate = quality.prepare_candidate(scope, current_refs)
    restored = engineering.CandidateInput.model_validate_json(candidate.model_dump_json())
    report = fixture(catalog.QualityReport, "catalog/quality_report.json").model_copy(
        update={"scope": scope, "candidate_ref": restored.staging_ref},
    )
    merge = engineering.MergeRequest(candidate=restored, mapping_version="syn-mapping", validation=report,
                                     context=job.context)
    assert merge.candidate.source_checkpoint_refs == current_refs
    with pytest.raises(ValidationError, match="another candidate"):
        engineering.MergeRequest(candidate=restored.model_copy(update={"staging_ref": "different-input"}),
                                 mapping_version="syn-mapping", validation=report, context=job.context)


def test_no_op_source_check_does_not_replace_publication_evidence():
    ready = fixture(catalog.AvailabilityResponse, "catalog/ready.json")
    current = fixture(list[bronze.IngestionCheckpoint], "bronze/checkpoints.json")
    checked_at = ready.freshness.checked_at_utc + timedelta(days=1)
    checks = (bronze.SourceCheckpointCheck(key=current[0].key, checked_at_utc=checked_at,
                                          observed_version=current[0].change_token_raw),
              bronze.SourceCheckpointCheck(key=current[1].key, checked_at_utc=checked_at,
                                          observed_version=current[1].blob_sha))
    assert all(bronze.SourceCheckpointCheck.model_validate_json(check.model_dump_json()) == check for check in checks)
    data = ready.model_dump()
    data["freshness"]["checked_at_utc"] = checked_at
    rechecked = catalog.AvailabilityResponse.model_validate(data)
    assert rechecked.manifest == ready.manifest
    assert rechecked.freshness.published_at_utc == ready.freshness.published_at_utc
    assert rechecked.freshness.source_observed_at_utc == ready.freshness.source_observed_at_utc
    data["freshness"]["source_change_token"] = checks[0].observed_version
    with pytest.raises(ValidationError, match="no single source token"):
        catalog.AvailabilityResponse.model_validate(data)
    data["freshness"].update(source_change_token=None, state="stale")
    data.update(status=AvailabilityStatus.STALE, reasons=("A newer checkpoint is pending publication",))
    data["coverage"]["quality_report_id"] = "syn-unpublished-quality"
    with pytest.raises(ValidationError, match="not bound to the publication"):
        catalog.AvailabilityResponse.model_validate(data)


def test_gold_refresh_pins_one_verified_version_per_silver_table():
    publication = fixture(catalog.AvailabilityResponse, "catalog/ready.json").manifest
    context = fixture(engineering.JobStatus, "agents/job_running.json").context
    silver, gold = publication.versions
    request = engineering.RefreshRequest(scope=publication.scope, metric_ids=publication.metric_ids,
                                         silver_versions=(silver,), silver_quality_report_id=publication.quality_report_ids[0],
                                         as_of=publication.as_of, context=context)
    restored = engineering.RefreshRequest.model_validate_json(request.model_dump_json())
    assert restored.silver_versions == (silver,) and restored.silver_quality_report_id == request.silver_quality_report_id
    for versions, message in [((silver, gold), "Silver inputs required"), ((silver, silver), "ambiguous Silver inputs")]:
        with pytest.raises(ValidationError, match=message):
            engineering.RefreshRequest.model_validate(dict(request.model_dump(), silver_versions=versions))


def test_multi_season_snapshot_resolves_distinct_versions_by_publication_scope():
    first = fixture(catalog.AvailabilityResponse, "catalog/ready.json").manifest
    second_data = first.model_dump()
    second_data.update(
        publication_manifest_id="syn-pub-previous-season",
        scope=DataScope(competition_id=first.scope.competition_id, season_id="syn-harbour:2029"),
        versions=tuple(TableVersionRef(table_name=version.table_name, delta_version=0) for version in first.versions),
        source_checkpoint_refs=("syn-previous-season-checkpoint",),
        quality_report_ids=("syn-previous-season-quality",),
    )
    second = catalog.PublicationManifest.model_validate(second_data)
    snapshot = sql.Snapshot(manifest_ids=(first.publication_manifest_id, second.publication_manifest_id),
                            versions=first.versions + second.versions)
    scopes = (first.scope, second.scope)
    query = sql.QueryRequest(request_id="comparison", query_id="syn-comparison", scopes=scopes,
                             analysis_template_id="comparison", metric_ids=first.metric_ids, grain="season",
                             snapshot=snapshot, max_rows=10, timeout_seconds=5)
    resolved = query.snapshot.resolve_publications(scopes, (second, first))
    assert resolved[first.scope].versions == first.versions and resolved[second.scope].versions == second.versions
    with pytest.raises(ValueError, match="scope mismatch"):
        snapshot.resolve_publications((first.scope,), (first, second))
    wrong = sql.Snapshot(manifest_ids=snapshot.manifest_ids, versions=first.versions)
    with pytest.raises(ValueError, match="version mismatch"):
        wrong.resolve_publications(scopes, (first, second))


def test_api_approval_details_bind_only_the_reviewed_operation_and_season_filters_have_team_options():
    endpoints = {(method, path): output for method, path, _, output, _ in api.ENDPOINTS}
    path = "/api/operations/approvals/{id}"
    assert endpoints["GET", path] is engineering.ApprovalRequest
    assert endpoints["POST", path] is engineering.ApprovalDecision
    approval = fixture(engineering.ApprovalRequest, "api/approval_request.json")
    context = fixture(engineering.JobStatus, "agents/job_running.json").context
    candidate = engineering.CandidateInput(scope=approval.scope, staging_ref="syn-candidate")
    decision = engineering.ApprovalDecision(approval_id=approval.approval_id, decision="approved", actor_id="reviewer",
                                             decided_at_utc=approval.requested_at_utc + timedelta(minutes=1))
    request = engineering.TransformRequest(operation=approval.operation, candidate=candidate, context=context,
                                           approval_request=approval, decision=decision)
    assert request.decision == decision
    with pytest.raises(ValidationError, match="bound approval required"):
        engineering.TransformRequest(operation=approval.operation, candidate=candidate, context=context,
                                     approval_request=approval, decision=decision.model_copy(update={"decision": "rejected"}))
    teams_path = "/api/catalog/competitions/{competition_id}/seasons/{season_id}/teams"
    assert endpoints["GET", teams_path] == list[catalog.SeasonTeamOption]
