from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import Mock, call

import pytest
from pydantic import TypeAdapter, ValidationError

from backend.contracts import bronze, engineering
from backend.contracts.common import DataScope, ErrorInfo, EngineeringOutcome, SourceID

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SCOPE = DataScope(competition_id="syn-harbour", season_id="syn-harbour:2030")
START = datetime(2030, 4, 10, 11, 59, tzinfo=UTC)
RETRIEVED = START + timedelta(minutes=1)
CHECKED = RETRIEVED + timedelta(seconds=1)
PERSISTED = CHECKED + timedelta(seconds=1)


def round_receipt(matchday=None):
    days = range(1, 35) if matchday is None else (matchday,)
    counts = dict.fromkeys(days, 9)
    raw = json.dumps([{"matchID": day * 10 + slot, "group": {"groupOrderID": day}}
                      for day in days for slot in range(9)]).encode()
    retrieval = bronze.RetrievedObject(
        manifest_item_id="season" if matchday is None else f"round-{matchday}", run_id="ingest",
        request_id="analysis", source_id=SourceID.OPENLIGADB, scope=SCOPE,
        mode="full" if matchday is None else "incremental", locator="syn1/2030", retrieved_at_utc=RETRIEVED,
    )
    request = bronze.BronzeWriteRequest(
        retrieval=retrieval, source=bronze.OpenLigaRetrieval(source_id="openligadb", league_shortcut="syn1", matchday=matchday),
        retrieval_started_at_utc=START,
    )
    manifest = bronze.IngestionManifestItem(
        **retrieval.model_dump(), object_uri=f"raw/{retrieval.manifest_item_id}.json", byte_count=len(raw),
        object_sha256=sha256(raw).hexdigest(), record_count=sum(counts.values()), status="persisted",
        schema_fingerprint="synthetic-schema",
    )
    return bronze.BronzePersistenceReceipt(request=request, manifest=manifest, persisted_at_utc=PERSISTED,
                                          matchday_counts=counts)


def round_advance(receipt, day):
    manifest = receipt.manifest
    checkpoint = bronze.RoundCheckpoint(
        scope=manifest.scope, source_id="openligadb", league_shortcut="syn1", matchday=day,
        change_token_raw=f"token-{day}", checked_at_utc=CHECKED, persisted_at_utc=receipt.persisted_at_utc,
        manifest_item_id=manifest.manifest_item_id, object_sha256=manifest.object_sha256,
        record_count=receipt.matchday_counts[day],
    )
    window = bronze.RoundTokenWindow(key=checkpoint.key, token_before=checkpoint.change_token_raw,
                                    token_after=checkpoint.change_token_raw,
                                    checked_before_utc=START - timedelta(seconds=1), checked_after_utc=CHECKED)
    return bronze.CheckpointAdvance(checkpoint=checkpoint, receipt=receipt, expected=None, token_window=window)


def test_full_season_result_supports_34_round_checkpoints():
    receipt = round_receipt()
    advances = [round_advance(receipt, day) for day in range(1, 35)]
    result = bronze.IngestionResult(
        scope=SCOPE, mode="full", manifest_item_ids=(receipt.manifest.manifest_item_id,),
        fetched=306, new=306, changed=0, skipped=0, checkpoints=[advance.checkpoint for advance in advances],
    )
    decoded = bronze.IngestionResult.model_validate_json(result.model_dump_json())
    assert decoded.schema_version == "2.0.0"
    assert [checkpoint.matchday for checkpoint in decoded.checkpoints] == list(range(1, 35))
    assert sum(checkpoint.record_count for checkpoint in decoded.checkpoints) == receipt.manifest.record_count
    assert len({checkpoint.checkpoint_ref for checkpoint in decoded.checkpoints}) == 34
    assert bronze.CheckpointAdvance.model_validate_json(advances[-1].model_dump_json()) == advances[-1]


def test_incremental_result_links_each_updated_round_to_its_manifest():
    advances = [round_advance(round_receipt(day), day) for day in (4, 18)]
    result = bronze.IngestionResult(
        scope=SCOPE, mode="incremental", manifest_item_ids=("round-4", "round-18"),
        fetched=18, new=0, changed=18, skipped=0, checkpoints=[advance.checkpoint for advance in advances],
    )
    assert [checkpoint.manifest_item_id for checkpoint in result.checkpoints] == ["round-4", "round-18"]
    with pytest.raises(ValidationError, match="missing persisted manifest"):
        bronze.IngestionResult.model_validate(dict(result.model_dump(), manifest_item_ids=("round-4",)))
    with pytest.raises(ValidationError, match="duplicate checkpoint"):
        bronze.IngestionResult.model_validate(dict(result.model_dump(), checkpoints=[result.checkpoints[0]] * 2))


@pytest.mark.parametrize("changes", [
    {"token_before": "older-token"},
    {"checked_before_utc": RETRIEVED},
    {"checked_after_utc": START},
    {"key": bronze.RoundCheckpointKey(source_id="openligadb", competition_id=SCOPE.competition_id,
                                      season_id="other", matchday=1)},
])
def test_round_checkpoint_rejects_invalid_retrieval_window(changes):
    advance = round_advance(round_receipt(), 1)
    values = advance.model_dump()
    values["token_window"].update(changes)
    with pytest.raises(ValidationError, match="round token must match before and after retrieval"):
        bronze.CheckpointAdvance.model_validate(values)


def csv_advance():
    checkpoints = TypeAdapter(list[bronze.IngestionCheckpoint]).validate_json(
        (FIXTURES / "bronze/checkpoints.json").read_bytes())
    previous = checkpoints[1]
    checkpoint = bronze.FileCheckpoint.model_validate_json((FIXTURES / "bronze/changed_checkpoint.json").read_bytes())
    manifest = bronze.IngestionManifestItem.model_validate_json(
        (FIXTURES / "bronze/changed_manifest.json").read_bytes())
    request = bronze.BronzeWriteRequest(
        retrieval=bronze.RetrievedObject.model_validate(manifest.model_dump(include=set(bronze.RetrievedObject.model_fields))),
        source=checkpoint.key, retrieval_started_at_utc=START,
    )
    receipt = bronze.BronzePersistenceReceipt(request=request, manifest=manifest, persisted_at_utc=checkpoint.persisted_at_utc)
    return bronze.CheckpointAdvance(checkpoint=checkpoint, receipt=receipt, expected=previous)


def test_csv_checkpoint_updates_one_file_key_with_its_new_blob_version():
    advance = csv_advance()
    checkpoint, previous, manifest = advance.checkpoint, advance.expected, advance.receipt.manifest
    raw = (FIXTURES / manifest.object_uri).read_bytes()
    assert len(raw) == manifest.byte_count and sha256(raw).hexdigest() == manifest.object_sha256
    assert checkpoint.key == previous.key
    assert checkpoint.checkpoint_ref != previous.checkpoint_ref
    assert checkpoint.blob_sha == manifest.source_version != previous.blob_sha
    result = bronze.IngestionResult(scope=manifest.scope, mode=manifest.mode, manifest_item_ids=(manifest.manifest_item_id,),
                                   fetched=3, new=0, changed=1, skipped=2, checkpoints=[checkpoint])
    assert bronze.IngestionResult.model_validate_json(result.model_dump_json()).checkpoints == [checkpoint]
    values = advance.model_dump()
    values["checkpoint"]["blob_sha"] = previous.blob_sha
    with pytest.raises(ValidationError, match="file not covered by receipt"):
        bronze.CheckpointAdvance.model_validate(values)


def test_no_op_uses_an_empty_list_and_rejects_the_legacy_shape():
    result = bronze.IngestionResult.model_validate_json((FIXTURES / "agents/no_op.json").read_bytes())
    assert result.checkpoints == [] and result.manifest_item_ids == ()
    advance = csv_advance()
    values = result.model_dump()
    values["checkpoints"] = [advance.expected]
    with pytest.raises(ValidationError, match="no-op contains checkpoints"):
        bronze.IngestionResult.model_validate(values)
    del values["checkpoints"]
    with pytest.raises(ValidationError):
        bronze.IngestionResult.model_validate(dict(values, schema_version="1.0.0", checkpoint=advance.expected))
    job = engineering.JobStatus.model_validate_json((FIXTURES / "agents/job_running.json").read_bytes())
    job_result = engineering.JobResult(
        job=engineering.JobRef(job_id=job.job_id, context=job.context, submitted_at_utc=job.submitted_at_utc),
        completed_at_utc=job.updated_at_utc, outcome=EngineeringOutcome.SUCCESS, output=result, error=None,
    )
    assert engineering.JobResult.model_validate_json(job_result.model_dump_json()).output == result


def test_failed_or_unrelated_persistence_cannot_authorize_a_checkpoint():
    advance = round_advance(round_receipt(4), 4)
    diagnostic = ErrorInfo(code="internal_error", message="Bronze commit failed", retryable=True)
    failure = bronze.BronzePersistenceError(diagnostic)
    values = advance.model_dump()
    values["receipt"]["manifest"].update(status="failed", error=failure.error)
    with pytest.raises(ValidationError, match="successful manifest required"):
        bronze.CheckpointAdvance.model_validate(values)
    values = advance.model_dump()
    values["receipt"]["manifest"]["object_sha256"] = "0" * 64
    with pytest.raises(ValidationError, match="checkpoint does not match receipt"):
        bronze.CheckpointAdvance.model_validate(values)


def test_retry_after_checkpoint_failure_reuses_successful_bronze_receipt():
    advance = csv_advance()
    writer = Mock(spec=bronze.BronzeWriter)
    writer.persist.return_value = advance.receipt
    store = Mock(spec=bronze.CheckpointStore)
    store.save_checkpoint.side_effect = [bronze.CheckpointStoreError("commit acknowledgement lost"), None]
    raw = (FIXTURES / advance.receipt.manifest.object_uri).read_bytes()
    receipt = writer.persist(raw, advance.receipt.request)
    pending = bronze.CheckpointAdvance(checkpoint=advance.checkpoint, receipt=receipt, expected=advance.expected)
    with pytest.raises(bronze.CheckpointStoreError):
        store.save_checkpoint(pending)
    store.save_checkpoint(bronze.CheckpointAdvance.model_validate_json(pending.model_dump_json()))
    writer.persist.assert_called_once_with(raw, advance.receipt.request)
    assert store.save_checkpoint.call_args_list == [call(pending), call(pending)]


def test_acquisition_identity_ignores_analytical_filters():
    advance = round_advance(round_receipt(4), 4)
    checkpoint = advance.checkpoint
    filtered = SCOPE.model_copy(update={"team_ids": ("team-1",)})
    assert checkpoint.model_copy(update={"scope": filtered}).key == checkpoint.key
    assert checkpoint.model_copy(update={"scope": filtered}).checkpoint_ref == checkpoint.checkpoint_ref
    result = bronze.IngestionResult(scope=filtered, mode="incremental", manifest_item_ids=(checkpoint.manifest_item_id,),
                                   fetched=9, new=0, changed=1, skipped=8, checkpoints=[checkpoint])
    assert result.checkpoints[0].scope == SCOPE
    request = advance.receipt.request.model_dump()
    request["retrieval"]["scope"] = filtered
    with pytest.raises(ValidationError, match="acquisition requires a season scope"):
        bronze.BronzeWriteRequest.model_validate(request)
