"""Physical dictionaries shared by Spark, catalog discovery and reference documentation."""
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyspark.sql.types import StructType


@dataclass(frozen=True)
class Column:
    name: str
    datatype: str
    nullable: bool


@dataclass(frozen=True)
class Table:
    name: str
    grain: str
    key: tuple[str, ...]
    columns: tuple[Column, ...]
    relationships: tuple[str, ...]

    @property
    def schema(self) -> "StructType":
        from pyspark.sql.types import (ArrayType, BooleanType, DateType, DoubleType, IntegerType,
                                       LongType, StringType, StructField, StructType, TimestampType)
        types = {"string": StringType(), "int": IntegerType(), "bigint": LongType(),
                 "double": DoubleType(), "date": DateType(), "timestamp": TimestampType(),
                 "boolean": BooleanType(), "array<string>": ArrayType(StringType(), False)}
        return StructType([StructField(c.name, types[c.datatype], c.nullable) for c in self.columns])


def table(name: str, grain: str, key: str, fields: str, *relationships: str) -> Table:
    """Fields use name[:Spark simple type][?]. The default type is string."""
    columns = []
    for token in fields.split():
        field, _, dtype = token.rstrip("?").partition(":")
        columns.append(Column(field, dtype or "string", token.endswith("?")))
    return Table(name, grain, tuple(key.split()), tuple(columns), relationships)


def registry() -> dict[str, Table]:
    from . import bronze, silver, gold
    return {t.name: t for t in (*bronze.TABLES, *silver.TABLES, *gold.TABLES)}
