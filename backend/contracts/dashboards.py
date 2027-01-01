from datetime import date
from typing import Annotated, Literal, Self
from pydantic import Field, model_validator
from .agents import verify_scopes
from .common import (AvailabilityStatus, Contract, Count, DataScope, Identifier, QualityStatus, SourceID, UTC, check)
from .sql import ColumnName, DatasetDescriptor, QueryResult, Snapshot


class Provenance(Contract):
    scope: DataScope
    source_ids: tuple[SourceID, ...]
    snapshot: Snapshot | None
    as_of: date | None
    verified_at_utc: UTC | None
    coverage: AvailabilityStatus
    quality: QualityStatus
    gaps: tuple[Identifier, ...]


class Component(Contract):
    component_id: Identifier
    dataset_id: Identifier
    title: Identifier
    subtitle: Identifier | None = None
    column_span: Annotated[int, Field(ge=1, le=12)]
    order: Count
    empty_state: Literal["available", "partial", "no_data", "unavailable"]


class KPI(Component):
    type: Literal["kpi"]
    value_field: ColumnName
    metric_id: Identifier
    unit: Identifier
    decimals: Annotated[int, Field(ge=0, le=8)]


class Axes(Component):
    x_field: ColumnName
    y_field: ColumnName
    series_field: ColumnName | None = None
    x_label: Identifier | None = None
    y_label: Identifier | None = None


class Bar(Axes):
    type: Literal["bar"]
    variant: Literal["group", "stack"] = "group"


class Line(Axes):
    type: Literal["line"]


class Scatter(Axes):
    type: Literal["scatter"]


class TableComponent(Component):
    type: Literal["table"]
    fields: Annotated[tuple[ColumnName, ...], Field(min_length=1)]
    page_size: Annotated[int, Field(ge=1, le=200)] = 25


DashboardComponent = Annotated[KPI | Bar | Line | Scatter | TableComponent, Field(discriminator="type")]


class DashboardSpec(Contract):
    dashboard_id: Identifier
    request_id: Identifier
    title: Identifier
    description: str | None = None
    provenance: Annotated[tuple[Provenance, ...], Field(min_length=1)]
    excluded_scopes: tuple[DataScope, ...] = ()
    warnings: tuple[Identifier, ...] = ()
    datasets: tuple[DatasetDescriptor, ...]
    components: Annotated[tuple[DashboardComponent, ...], Field(min_length=1, max_length=48)]

    @model_validator(mode="after")
    def validate_components(self) -> Self:
        verify_scopes(tuple(p.scope for p in self.provenance))
        datasets = {d.dataset_id: d for d in self.datasets}
        check(len(datasets) == len(self.datasets), "duplicate dataset")
        snapshots = [p.snapshot for p in self.provenance if p.snapshot]
        for d in datasets.values():
            check(all(any(v in s.versions for s in snapshots) for v in d.snapshot.versions)
                  and all(any(m in s.manifest_ids for s in snapshots) for m in d.snapshot.manifest_ids), "unbound dataset")
        check(len({c.component_id for c in self.components}) == len(self.components), "duplicate component")
        for c in self.components:
            check(c.dataset_id in datasets, "unknown dataset")
            d = datasets[c.dataset_id]
            fields = {f.name: f for f in d.columns}
            numeric = {f.name for f in d.columns if f.datatype in ("integer", "number")}
            if c.empty_state == "available":
                check(d.row_count > 0 and d.coverage == AvailabilityStatus.READY, "incomplete dataset")
            if isinstance(c, KPI):
                check(c.value_field in numeric and fields[c.value_field].metric_id == c.metric_id
                      and fields[c.value_field].unit == c.unit, "incompatible KPI")
                check(d.row_count == 1 or (d.row_count == 0 and c.empty_state in ("unavailable", "no_data")), "scalar dataset required")
            elif isinstance(c, TableComponent):
                check(set(c.fields) <= fields.keys() and len(set(c.fields)) == len(c.fields), "invalid table columns")
            else:
                check(c.x_field in fields and fields[c.x_field].datatype != "boolean" and c.y_field in numeric, "invalid chart axes")
                check(not c.series_field or c.series_field in fields, "unknown series")
                check(not isinstance(c, Scatter) or c.x_field in numeric, "scatter requires numeric x")
        return self

    def validate_dataset(self, result: QueryResult) -> None:
        descriptor = DatasetDescriptor.model_validate_json(result.model_dump_json(include=set(DatasetDescriptor.model_fields)))
        check(descriptor in self.datasets, "result metadata differs from dashboard")
        for c in self.components:
            if isinstance(c, KPI) and c.dataset_id == result.dataset_id and c.empty_state in ("available", "partial"):
                check(len(result.rows) == 1 and result.rows[0][c.value_field] is not None, "missing scalar")


class DashboardDatasetResponse(QueryResult):
    dashboard_id: Identifier
