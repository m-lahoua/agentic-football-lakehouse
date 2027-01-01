// Generated from Pydantic wire contracts. Use ISO strings for dates and UTC timestamps.

export type AgenticRequest = {
  schema_version?: "1.0.0";
  mode: "agentic";
  prompt: string;
  filters?: Filters | null;
  output_preference?: "auto" | "chart" | "dashboard";
  chart_type?: "bar" | "line" | "scatter" | "table" | "kpi" | null;
  idempotency_key: string;
};

export type AliasOperation = {
  schema_version?: "1.0.0";
  operation_id: "map_team_alias";
  reviewed_mapping_id: string;
};

export type AnalysisAccepted = {
  schema_version?: "1.0.0";
  request_id: string;
  state: "queued";
  status_url: string;
};

export type AnalysisState = "queued" | "resolving_intent" | "awaiting_clarification" | "checking_catalog" | "awaiting_data" | "querying" | "validating_results" | "generating_dashboard" | "awaiting_approval" | "completed" | "partial" | "unsupported" | "failed" | "cancelled" | "budget_exceeded";

export type AnalysisStatusResponse = {
  schema_version?: "1.0.0";
  request_id: string;
  state: AnalysisState;
  stage: string;
  summary: string;
  scopes: Array<DataScope>;
  clarification?: ClarificationRequest | null;
  approval_id?: string | null;
  dashboard_id?: string | null;
  warnings?: Array<string>;
  error?: ErrorInfo | null;
};

export type ApprovalDecision = {
  schema_version?: "1.0.0";
  approval_id: string;
  decision: "approved" | "rejected";
  actor_id: string;
  decided_at_utc: string;
};

export type ApprovalRequest = {
  schema_version?: "1.0.0";
  approval_id: string;
  request_id: string;
  scope: DataScope;
  operation: HeaderOperation | ScoreOperation | DateOperation | AliasOperation | DeduplicateOperation | ReconcileOperation | QuarantineOperation | SchemaOperation;
  reason: string;
  evidence: Array<string>;
  requested_at_utc: string;
};

export type AvailabilityRequest = {
  schema_version?: "1.0.0";
  scope: DataScope;
  required_data: Array<FieldRequirement>;
  required_metrics: Array<string>;
  freshness_policy: FreshnessPolicy;
  coverage_requirement: CoverageRequirement;
};

export type AvailabilityResponse = {
  schema_version?: "1.0.0";
  request: AvailabilityRequest;
  status: AvailabilityStatus;
  coverage: CoverageRecord;
  freshness: FreshnessRecord;
  available_fields: Array<FieldRequirement>;
  manifest: PublicationManifest | null;
  candidate_sources: Array<SourceID>;
  reasons: Array<string>;
  warnings?: Array<string>;
};

export type AvailabilityStatus = "ready" | "missing" | "partial" | "stale" | "unavailable" | "blocked";

export type Bar = {
  schema_version?: "1.0.0";
  component_id: string;
  dataset_id: string;
  title: string;
  subtitle?: string | null;
  column_span: number;
  order: number;
  empty_state: "available" | "partial" | "no_data" | "unavailable";
  x_field: string;
  y_field: string;
  series_field?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  type: "bar";
  variant?: "group" | "stack";
};

export type BaselineRequest = {
  schema_version?: "1.0.0";
  mode: "baseline";
  scopes: Array<DataScope>;
  analysis_template_id: string;
  parameters: TemplateParameters;
  idempotency_key: string;
};

export type BenchmarkRecord = LakehouseBenchmark | PipelineBenchmark | LLMBenchmark;

export type BenchmarkSummary = {
  schema_version?: "1.0.0";
  scenario_id: string;
  attempts: number;
  successes: number;
  total_cost: number | null;
  currency: string | null;
};

export type CancelRequest = {
  schema_version?: "1.0.0";
  reason?: string | null;
};

export type ClarificationRequest = {
  schema_version?: "1.0.0";
  request_id: string;
  question: string;
  missing_fields: Array<string>;
  candidate_ids: Array<string>;
};

export type ClarificationResponse = {
  schema_version?: "1.0.0";
  request_id: string;
  selection_ids?: Array<string>;
  clarification?: string | null;
};

export type ColumnDescriptor = {
  schema_version?: "1.0.0";
  name: string;
  datatype: "string" | "integer" | "number" | "boolean" | "date" | "datetime";
  nullable: boolean;
  metric_id?: string | null;
  unit?: string | null;
  description?: string | null;
};

export type CompetitionFilter = {
  schema_version?: "1.0.0";
  country_id?: string | null;
};

export type Country = {
  schema_version?: "1.0.0";
  country_id: string;
  name: string;
};

export type CoverageRecord = {
  schema_version?: "1.0.0";
  scope: DataScope;
  category: string;
  observed_fixtures: number;
  expected_fixtures: number | null;
  eligible_results: number;
  expected_results: number | null;
  expectation_evidence: string | null;
  as_of: string;
  matchdays_observed: number;
  matchdays_expected: number | null;
  field_eligible_counts: Record<string, number>;
  source_ids: Array<SourceID>;
  gaps: Array<string>;
  quality_report_id: string | null;
};

export type CoverageRequirement = {
  schema_version?: "1.0.0";
  mode: "full" | "allow_partial";
};

export type CreateAnalysisRequest = AgenticRequest | BaselineRequest;

export type DashboardComponent = KPI | Bar | Line | Scatter | TableComponent;

export type DashboardDatasetResponse = {
  schema_version?: "1.0.0";
  dataset_id: string;
  query_id: string;
  columns: Array<ColumnDescriptor>;
  grain: string;
  snapshot: Snapshot;
  row_count: number;
  coverage: AvailabilityStatus;
  warnings?: Array<string>;
  rows: Array<Record<string, string | boolean | number | null>>;
  returned_count: number;
  offset: number;
  truncated: boolean;
  elapsed_ms: number;
  validation_status: "verified";
  dashboard_id: string;
};

export type DashboardSpec = {
  schema_version?: "1.0.0";
  dashboard_id: string;
  request_id: string;
  title: string;
  description?: string | null;
  provenance: Array<Provenance>;
  excluded_scopes?: Array<DataScope>;
  warnings?: Array<string>;
  datasets: Array<DatasetDescriptor>;
  components: Array<KPI | Bar | Line | Scatter | TableComponent>;
};

export type DataScope = {
  schema_version?: "1.0.0";
  competition_id: string;
  season_id: string;
  date_from?: string | null;
  date_to?: string | null;
  team_ids?: Array<string>;
};

export type DatasetDescriptor = {
  schema_version?: "1.0.0";
  dataset_id: string;
  query_id: string;
  columns: Array<ColumnDescriptor>;
  grain: string;
  snapshot: Snapshot;
  row_count: number;
  coverage: AvailabilityStatus;
  warnings?: Array<string>;
};

export type DateOperation = {
  schema_version?: "1.0.0";
  operation_id: "normalize_date";
  source_field: "Date" | "matchDateTime" | "matchDateTimeUTC";
};

export type DeduplicateOperation = {
  schema_version?: "1.0.0";
  operation_id: "deduplicate_fixture";
  fixture_registry_version: string;
};

export type ErrorInfo = {
  schema_version?: "1.0.0";
  code: "unsupported_scope" | "source_unavailable" | "rate_limited" | "invalid_payload" | "schema_mismatch" | "ambiguous_entity" | "conflicting_result" | "failed_quality" | "insufficient_coverage" | "invalid_sql" | "query_failed" | "budget_exceeded" | "cancelled" | "approval_required" | "internal_error";
  message: string;
  retryable: boolean;
  scope?: DataScope | null;
  details?: Array<string>;
};

export type FieldRequirement = {
  schema_version?: "1.0.0";
  category: string;
  fields: Array<string>;
};

export type Filters = {
  schema_version?: "1.0.0";
  country_ids?: Array<string>;
  competition_ids?: Array<string>;
  season_ids?: Array<string>;
  team_ids?: Array<string>;
  date_from?: string | null;
  date_to?: string | null;
};

export type Finding = {
  schema_version?: "1.0.0";
  finding_id: string;
  rule_id: string;
  severity: "info" | "warning" | "error" | "critical";
  count: number;
  record_refs: Array<string>;
  observed: string;
  expected: string;
  recommendation?: string | null;
  resolution: "open" | "proposed" | "quarantined" | "verified_corrected" | "accepted";
  retryable: boolean;
};

export type FreshnessPolicy = {
  schema_version?: "1.0.0";
  mode: "latest_verified_historical" | "max_age";
  max_age_seconds?: number | null;
  as_of?: string | null;
};

export type FreshnessRecord = {
  schema_version?: "1.0.0";
  scope: DataScope;
  checked_at_utc: string;
  source_observed_at_utc: string | null;
  source_change_token: string | null;
  materialized_at_utc: string | null;
  published_at_utc: string | null;
  data_as_of: string | null;
  policy: FreshnessPolicy;
  state: "fresh" | "stale" | "unknown";
};

export type HeaderOperation = {
  schema_version?: "1.0.0";
  operation_id: "normalize_header";
  source_header: "Round" | "Matchday";
};

export type Health = {
  schema_version?: "1.0.0";
  ready: boolean;
  dependencies: Record<string, boolean>;
};

export type KPI = {
  schema_version?: "1.0.0";
  component_id: string;
  dataset_id: string;
  title: string;
  subtitle?: string | null;
  column_span: number;
  order: number;
  empty_state: "available" | "partial" | "no_data" | "unavailable";
  type: "kpi";
  value_field: string;
  metric_id: string;
  unit: string;
  decimals: number;
};

export type KPIDefinition = {
  schema_version?: "1.0.0";
  metric_id: string;
  name: string;
  description: string;
  formula: string;
  grain: "team" | "league" | "team_or_league";
  unit: string;
  source_table: string;
  required_fields: Array<string>;
  eligibility?: string;
  denominator: string;
  null_policy?: string;
  decimals: 0 | 2;
  prerequisite?: string | null;
  dimensions: Array<string>;
};

export type LLMBenchmark = {
  schema_version?: "1.0.0";
  benchmark_id: string;
  scenario_id: string;
  config_id: string;
  run_id: string;
  repeat_index: number;
  fixture_id: string;
  fixture_version: string;
  fixture_hash: string;
  provenance: "real" | "synthetic";
  rows: number;
  environment: string;
  timestamp_utc: string;
  expected_outcome: string;
  success: boolean;
  elapsed_ms: number;
  notes: string;
  kind: "llm_optimization";
  usage: ModelUsageMetric;
  retrieval_ms: number;
  sql_correct: boolean;
  quality_report_id: string;
};

export type LakehouseBenchmark = {
  schema_version?: "1.0.0";
  benchmark_id: string;
  scenario_id: string;
  config_id: string;
  run_id: string;
  repeat_index: number;
  fixture_id: string;
  fixture_version: string;
  fixture_hash: string;
  provenance: "real" | "synthetic";
  rows: number;
  environment: string;
  timestamp_utc: string;
  expected_outcome: string;
  success: boolean;
  elapsed_ms: number;
  notes: string;
  kind: "lakehouse";
  storage: "parquet" | "delta" | "delta_optimized";
  operation: "write" | "full_read" | "filtered_read" | "aggregation" | "incremental_insert";
  incremental_semantics: "append" | "upsert" | null;
  cache_policy: string;
  output_equal: boolean;
  storage_mb: number;
  file_count: number;
  cpu_seconds: number | null;
  peak_ram_mb: number | null;
  optimization_ms: number | null;
};

export type Line = {
  schema_version?: "1.0.0";
  component_id: string;
  dataset_id: string;
  title: string;
  subtitle?: string | null;
  column_span: number;
  order: number;
  empty_state: "available" | "partial" | "no_data" | "unavailable";
  x_field: string;
  y_field: string;
  series_field?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  type: "line";
};

export type ModelUsageMetric = {
  schema_version?: "1.0.0";
  run_id: string;
  mode: "baseline" | "agentic";
  provider: string | null;
  model: string | null;
  calls: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  context_scope: "full" | "relevant" | null;
  model_latency_ms: number | null;
  tool_calls: number;
  retries: number;
  token_budget: number | null;
  cost: number | null;
  currency: string | null;
  pricing_basis: string | null;
};

export type Page = {
  schema_version?: "1.0.0";
  offset?: number;
  limit?: number;
};

export type PipelineBenchmark = {
  schema_version?: "1.0.0";
  benchmark_id: string;
  scenario_id: string;
  config_id: string;
  run_id: string;
  repeat_index: number;
  fixture_id: string;
  fixture_version: string;
  fixture_hash: string;
  provenance: "real" | "synthetic";
  rows: number;
  environment: string;
  timestamp_utc: string;
  expected_outcome: string;
  success: boolean;
  elapsed_ms: number;
  notes: string;
  kind: "pipeline";
  mode: "baseline" | "agentic";
  task: "duplication" | "missing_score" | "invalid_score" | "schema_change" | "sql" | "missing_scope";
  quality: QualityMetric;
  resources: StageMetric;
  model_usage: ModelUsageMetric;
  total_cost: number | null;
  currency: string | null;
  cost_basis: string | null;
};

export type ProgressEvent = {
  schema_version?: "1.0.0";
  event_id: string;
  sequence: number;
  request_id: string;
  timestamp_utc: string;
  state: AnalysisState;
  stage: string;
  message: string;
};

export type Provenance = {
  schema_version?: "1.0.0";
  scope: DataScope;
  source_ids: Array<SourceID>;
  snapshot: Snapshot | null;
  as_of: string | null;
  verified_at_utc: string | null;
  coverage: AvailabilityStatus;
  quality: QualityStatus;
  gaps: Array<string>;
};

export type PublicationManifest = {
  schema_version?: "1.0.0";
  publication_manifest_id: string;
  scope: DataScope;
  required_tables: Array<string>;
  versions: Array<TableVersionRef>;
  categories: Array<string>;
  metric_ids: Array<string>;
  quality_report_ids: Array<string>;
  source_checkpoint_refs: Array<string>;
  validated_at_utc: string;
  as_of: string;
  status: QualityStatus;
  warnings?: Array<string>;
};

export type QualityMetric = {
  schema_version?: "1.0.0";
  run_id: string;
  scenario_id: string;
  rule_id: string;
  known_errors: number | null;
  detected: number;
  proposed_corrections: number;
  verified_corrections: number;
  quarantined: number;
  false_positives: number | null;
  verified_count: number;
  interventions: number;
  status: QualityStatus;
  quality_report_id: string;
};

export type QualityReport = {
  schema_version?: "1.0.0";
  report_id: string;
  scope: DataScope;
  stage: string;
  findings: Array<Finding>;
  detected: number;
  corrected: number;
  rejected: number;
  status: QualityStatus;
  versions: Array<TableVersionRef>;
  candidate_ref?: string | null;
};

export type QualityStatus = "passed" | "warning" | "blocked" | "not_evaluated" | "not_available";

export type QuarantineOperation = {
  schema_version?: "1.0.0";
  operation_id: "quarantine_invalid";
  finding_id: string;
};

export type QueryRequest = {
  schema_version?: "1.0.0";
  request_id: string;
  query_id: string;
  sql?: string | null;
  analysis_template_id?: string | null;
  parameters?: TemplateParameters | null;
  scopes: Array<DataScope>;
  metric_ids: Array<string>;
  grain: string;
  snapshot: Snapshot;
  max_rows: number;
  timeout_seconds: number;
};

export type QueryResult = {
  schema_version?: "1.0.0";
  dataset_id: string;
  query_id: string;
  columns: Array<ColumnDescriptor>;
  grain: string;
  snapshot: Snapshot;
  row_count: number;
  coverage: AvailabilityStatus;
  warnings?: Array<string>;
  rows: Array<Record<string, string | boolean | number | null>>;
  returned_count: number;
  offset: number;
  truncated: boolean;
  elapsed_ms: number;
  validation_status: "verified";
};

export type ReconcileOperation = {
  schema_version?: "1.0.0";
  operation_id: "reconcile_sources";
  reconciliation_policy_id: string;
};

export type RegistryEntry = {
  schema_version?: "1.0.0";
  scope: DataScope;
  country_id: string | null;
  competition_name: string;
  season_label: string;
  format_key: string;
  participant_count: number | null;
  rules_evidence: string | null;
  source_references: Array<string>;
};

export type RunDetail = {
  schema_version?: "1.0.0";
  metric: RunMetric;
  quality_reports: Array<QualityReport>;
};

export type RunMetric = {
  schema_version?: "1.0.0";
  request_id: string;
  run_id: string;
  job_id?: string | null;
  tool_id?: string | null;
  query_id?: string | null;
  scope: DataScope;
  mode: "baseline" | "agentic";
  stage: string;
  started_at_utc: string;
  ended_at_utc: string;
  elapsed_ms: number;
  status: "success" | "partial" | "failed" | "cancelled" | "budget_exceeded";
  error?: ErrorInfo | null;
  attempt: number;
  retries: number;
  records_in?: number | null;
  records_out?: number | null;
  records_changed?: number | null;
  records_skipped?: number | null;
  bytes_read?: number | null;
  bytes_written?: number | null;
  bytes_downloaded?: number | null;
  file_count?: number | null;
  cpu_seconds?: number | null;
  peak_ram_mb?: number | null;
  measurement_scope?: string | null;
  stage_metric_ids: Array<string>;
};

export type Scatter = {
  schema_version?: "1.0.0";
  component_id: string;
  dataset_id: string;
  title: string;
  subtitle?: string | null;
  column_span: number;
  order: number;
  empty_state: "available" | "partial" | "no_data" | "unavailable";
  x_field: string;
  y_field: string;
  series_field?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  type: "scatter";
};

export type SchemaOperation = {
  schema_version?: "1.0.0";
  operation_id: "map_compatible_schema";
  reviewed_mapping_id: string;
};

export type ScoreOperation = {
  schema_version?: "1.0.0";
  operation_id: "parse_score";
  source_field: "FT";
};

export type SeasonTeamOption = {
  schema_version?: "1.0.0";
  team_id: string;
  name: string;
};

export type Snapshot = {
  schema_version?: "1.0.0";
  manifest_ids: Array<string>;
  versions: Array<TableVersionRef>;
};

export type SourceID = "openligadb" | "openfootball_csv";

export type StageMetric = {
  schema_version?: "1.0.0";
  request_id: string;
  run_id: string;
  job_id?: string | null;
  tool_id?: string | null;
  query_id?: string | null;
  scope: DataScope;
  mode: "baseline" | "agentic";
  stage: string;
  started_at_utc: string;
  ended_at_utc: string;
  elapsed_ms: number;
  status: "success" | "partial" | "failed" | "cancelled" | "budget_exceeded";
  error?: ErrorInfo | null;
  attempt: number;
  retries: number;
  records_in?: number | null;
  records_out?: number | null;
  records_changed?: number | null;
  records_skipped?: number | null;
  bytes_read?: number | null;
  bytes_written?: number | null;
  bytes_downloaded?: number | null;
  file_count?: number | null;
  cpu_seconds?: number | null;
  peak_ram_mb?: number | null;
  measurement_scope?: string | null;
};

export type TableComponent = {
  schema_version?: "1.0.0";
  component_id: string;
  dataset_id: string;
  title: string;
  subtitle?: string | null;
  column_span: number;
  order: number;
  empty_state: "available" | "partial" | "no_data" | "unavailable";
  type: "table";
  fields: Array<string>;
  page_size?: number;
};

export type TableVersionRef = {
  schema_version?: "1.0.0";
  table_name: string;
  delta_version: number;
};

export type TemplateParameters = {
  schema_version?: "1.0.0";
  window_n?: number | null;
  venue?: "home" | "away" | null;
  as_of?: string | null;
};

export function assertWireInteger(value: number): void {
  if (!Number.isSafeInteger(value)) throw new RangeError('Unsafe wire integer');
}
