"""Run against Compose with RUN_INFRA_TESTS=1. Any failure then fails the test."""
import os
from uuid import uuid4

import pytest

from backend.config import get_settings
from backend.contracts.sql import TemplateParameters
from backend.contracts.tables import registry
from backend.lakehouse.spark import spark_session
from tools.load_test_data import CORE_TABLES, fixture_rows, fixture_uri, load_fixtures, register_fixtures, verify_fixtures
from tools.smoke_infrastructure import check_spark

pytestmark = pytest.mark.skipif(os.environ.get("RUN_INFRA_TESTS") != "1",
                                reason="Set RUN_INFRA_TESTS=1 with Compose healthy")


def test_spark_connect_delta_contracts():
    settings = get_settings()
    run_id = uuid4()
    with spark_session(settings) as spark:
        from pyspark.sql.types import StructType

        check_spark(spark)
        for table in registry().values():
            schema = table.schema
            assert isinstance(schema, StructType)
            assert [(f.name, f.dataType.simpleString(), f.nullable) for f in schema] == [
                (c.name, c.datatype, c.nullable) for c in table.columns]
            rows = fixture_rows(table)
            assert spark.createDataFrame(rows, schema).count() == len(rows)
        load_fixtures(spark, settings, run_id, CORE_TABLES)
    with spark_session(settings) as fresh:
        qualified = register_fixtures(fresh, settings, run_id, CORE_TABLES)
        verify_fixtures(fresh, qualified)

        # Bind inputs as data and use a separate view for the pinned snapshot.
        from pyarrow import ArrowInvalid
        from pyspark.errors import PySparkValueError

        schema = "cutoff DATE, expected_goals INT, label STRING, note STRING"
        parameters = TemplateParameters.model_validate_json('{"as_of":"2030-04-10"}')
        inputs = (parameters.as_of, 3, "O'Brien", None)
        fresh.createDataFrame([inputs], schema).createTempView("query_inputs")
        uri = fixture_uri(settings, run_id, "gold.league_statistics")
        fresh.read.format("delta").option("versionAsOf", 0).load(uri).createTempView("league_snapshot")
        rows = fresh.sql("""
            SELECT stats.as_of_date, stats.total_goals, inputs.label, inputs.note
            FROM league_snapshot AS stats
            CROSS JOIN query_inputs AS inputs
            WHERE stats.as_of_date = inputs.cutoff AND stats.total_goals = inputs.expected_goals
        """).collect()
        assert [tuple(row) for row in rows] == [inputs]
        with pytest.raises(PySparkValueError, match="AXIS_LENGTH_MISMATCH"):
            fresh.createDataFrame([inputs[:-1]], schema)
        with pytest.raises(ArrowInvalid):
            fresh.createDataFrame([(inputs[0], "invalid", *inputs[2:])], schema)
