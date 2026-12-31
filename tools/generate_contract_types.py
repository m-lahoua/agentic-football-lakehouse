"""Run from the repository root with python -m tools.generate_contract_types."""
import json
from pathlib import Path
from typing import get_args, get_origin
from pydantic import TypeAdapter
from backend.contracts.api import ENDPOINTS, CreateAnalysisRequest
from backend.contracts.common import ErrorInfo
from backend.contracts.dashboards import DashboardComponent
from backend.contracts.monitoring import BenchmarkRecord
from backend.contracts.sql import QueryRequest, QueryResult

TARGET = Path(__file__).resolve().parents[1] / "frontend/src/types/contracts.ts"


def ts_type(schema):
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[1]
    if "const" in schema:
        return json.dumps(schema["const"])
    if "enum" in schema:
        return " | ".join(map(json.dumps, schema["enum"]))
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return " | ".join(dict.fromkeys(ts_type(s) for s in schema[key]))
    kind = schema["type"]
    if kind == "array":
        if "prefixItems" in schema:
            return "[" + ", ".join(map(ts_type, schema["prefixItems"])) + "]"
        return f"Array<{ts_type(schema['items'])}>"
    if kind == "object":
        if "properties" not in schema:
            return f"Record<string, {ts_type(schema['additionalProperties'])}>"
        required = schema.get("required", [])
        fields = [f"  {n}{'' if n in required else '?'}: {ts_type(v)};" for n,v in schema["properties"].items()]
        return "{\n" + "\n".join(fields) + "\n}"
    return {"string":"string", "integer":"number", "number":"number", "boolean":"boolean", "null":"null"}[kind]


def render():
    definitions = {}
    aliases = {"CreateAnalysisRequest": CreateAnalysisRequest, "DashboardComponent": DashboardComponent,
               "BenchmarkRecord": BenchmarkRecord}
    roots = [ErrorInfo, QueryResult, QueryRequest]
    for _, _, request, response, _ in ENDPOINTS:
        roots.extend([request, response])
    for typ in roots:
        if typ is None or typ is CreateAnalysisRequest:
            continue
        if get_origin(typ) is list:
            typ, = get_args(typ)
        aliases[typ.__name__] = typ
    for name, typ in aliases.items():
        schema = TypeAdapter(typ).json_schema()
        for key, value in schema.pop("$defs", {}).items():
            if key in definitions and definitions[key] != value:
                raise ValueError(f"Schema name collision: {key}")
            definitions[key] = value
        definitions[name] = schema
    header = "// Generated from Pydantic wire contracts. Use ISO strings for dates and UTC timestamps.\n"
    types = [f"export type {name} = {ts_type(schema)};" for name,schema in sorted(definitions.items())]
    return header + "\n" + "\n\n".join(types) + "\n\n" + (
        "export function assertWireInteger(value: number): void {\n"
        "  if (!Number.isSafeInteger(value)) throw new RangeError('Unsafe wire integer');\n}\n")


if __name__ == "__main__":
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render(), encoding="utf-8", newline="\n")
