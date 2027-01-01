from typing import Annotated, Literal, Self
from pydantic import Field, model_validator
from .common import (Contract, Count, DataScope, Digest, ErrorInfo, ExecutionMode, Identifier, Measure,
                     QualityStatus, UTC, check)


class StageMetric(Contract):
    request_id: Identifier
    run_id: Identifier
    job_id: Identifier | None = None
    tool_id: Identifier | None = None
    query_id: Identifier | None = None
    scope: DataScope
    mode: ExecutionMode
    stage: Identifier
    started_at_utc: UTC
    ended_at_utc: UTC
    elapsed_ms: Measure
    status: Literal["success", "partial", "failed", "cancelled", "budget_exceeded"]
    error: ErrorInfo | None = None
    attempt: Count
    retries: Count
    records_in: Count | None = None
    records_out: Count | None = None
    records_changed: Count | None = None
    records_skipped: Count | None = None
    bytes_read: Count | None = None
    bytes_written: Count | None = None
    bytes_downloaded: Count | None = None
    file_count: Count | None = None
    cpu_seconds: Measure | None = None
    peak_ram_mb: Measure | None = None
    measurement_scope: Identifier | None = None

    @model_validator(mode="after")
    def verify_timing(self) -> Self:
        check(self.ended_at_utc >= self.started_at_utc, "negative run interval")
        check(all(x is None for x in (self.cpu_seconds, self.peak_ram_mb)) or self.measurement_scope is not None,
              "resource sample requires measurement scope")
        return self


class RunMetric(StageMetric):
    stage_metric_ids: tuple[Identifier, ...]


class QualityMetric(Contract):
    run_id: Identifier
    scenario_id: Identifier
    rule_id: Identifier
    known_errors: Count | None
    detected: Count
    proposed_corrections: Count
    verified_corrections: Count
    quarantined: Count
    false_positives: Count | None
    verified_count: Count
    interventions: Count
    status: QualityStatus
    quality_report_id: Identifier

    @model_validator(mode="after")
    def verified_counts(self) -> Self:
        check(self.verified_corrections <= self.detected and self.verified_corrections <= self.verified_count,
              "corrections require verified detections")
        return self


class ModelUsageMetric(Contract):
    run_id: Identifier
    mode: ExecutionMode
    provider: Identifier | None
    model: Identifier | None
    calls: Count | None
    input_tokens: Count | None
    output_tokens: Count | None
    total_tokens: Count | None
    context_scope: Literal["full", "relevant"] | None
    model_latency_ms: Measure | None
    tool_calls: Count
    retries: Count
    token_budget: Count | None
    cost: Measure | None
    currency: Identifier | None
    pricing_basis: Identifier | None

    @model_validator(mode="after")
    def verify_usage(self) -> Self:
        tokens = (self.input_tokens, self.output_tokens, self.total_tokens)
        if self.mode == "baseline":
            check((self.calls, *tokens) == (0, 0, 0, 0), "baseline usage must be known zero")
        if None not in tokens:
            check(self.input_tokens + self.output_tokens == self.total_tokens, "inconsistent total tokens")
        check(self.cost is None or bool(self.currency and self.pricing_basis), "cost requires basis and currency")
        return self


class Benchmark(Contract):
    benchmark_id: Identifier
    scenario_id: Identifier
    config_id: Identifier
    run_id: Identifier
    repeat_index: Count
    fixture_id: Identifier
    fixture_version: Identifier
    fixture_hash: Digest
    provenance: Literal["real", "synthetic"]
    rows: Count
    environment: Identifier
    timestamp_utc: UTC
    expected_outcome: Identifier
    success: bool
    elapsed_ms: Measure
    notes: str


class LakehouseBenchmark(Benchmark):
    kind: Literal["lakehouse"]
    storage: Literal["parquet", "delta", "delta_optimized"]
    operation: Literal["write", "full_read", "filtered_read", "aggregation", "incremental_insert"]
    incremental_semantics: Literal["append", "upsert"] | None
    cache_policy: Identifier
    output_equal: bool
    storage_mb: Measure
    file_count: Count
    cpu_seconds: Measure | None
    peak_ram_mb: Measure | None
    optimization_ms: Measure | None


class PipelineBenchmark(Benchmark):
    kind: Literal["pipeline"]
    mode: ExecutionMode
    task: Literal["duplication", "missing_score", "invalid_score", "schema_change", "sql", "missing_scope"]
    quality: QualityMetric
    resources: StageMetric
    model_usage: ModelUsageMetric
    total_cost: Measure | None
    currency: Identifier | None
    cost_basis: Identifier | None

    @model_validator(mode="after")
    def verify_experiment(self) -> Self:
        check(self.resources.mode == self.model_usage.mode == self.mode, "mode mismatch")
        check(self.resources.run_id == self.quality.run_id == self.model_usage.run_id == self.run_id, "run mismatch")
        check(self.total_cost is None or bool(self.currency and self.cost_basis), "cost requires basis")
        return self


class LLMBenchmark(Benchmark):
    kind: Literal["llm_optimization"]
    usage: ModelUsageMetric
    retrieval_ms: Measure
    sql_correct: bool
    quality_report_id: Identifier

    @model_validator(mode="after")
    def verify_context(self) -> Self:
        check(self.usage.mode == "agentic" and self.usage.context_scope is not None and self.usage.run_id == self.run_id,
              "model experiment requires correlated context measurement")
        return self


BenchmarkRecord = Annotated[LakehouseBenchmark | PipelineBenchmark | LLMBenchmark, Field(discriminator="kind")]


class BenchmarkSummary(Contract):
    scenario_id: Identifier
    attempts: Count
    successes: Count
    total_cost: Measure | None
    currency: Identifier | None

    @model_validator(mode="after")
    def verify_totals(self) -> Self:
        check(self.successes <= self.attempts and (self.total_cost is None or self.currency is not None), "invalid totals")
        return self

    @property
    def success_rate(self) -> float | None:
        return 100 * self.successes / self.attempts if self.attempts else None

    @property
    def cost_per_success(self) -> float | None:
        return self.total_cost / self.successes if self.successes and self.total_cost is not None else None
