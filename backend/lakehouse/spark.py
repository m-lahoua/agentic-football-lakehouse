"""Spark Connect client. The JVM and Delta configuration live on the server."""
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from backend.config import Settings, get_settings

if TYPE_CHECKING:
    from pyspark.sql import SparkSession


@contextmanager
def spark_session(settings: Settings | None = None) -> Iterator["SparkSession"]:
    import grpc
    from pyspark.sql import SparkSession

    settings = settings or get_settings()
    endpoint = urlsplit(settings.spark_remote)
    with grpc.insecure_channel(endpoint.netloc) as channel:
        grpc.channel_ready_future(channel).result(timeout=settings.spark_connect_timeout_seconds)
    spark = SparkSession.builder.remote(settings.spark_remote).create()
    try:
        spark.conf.set("spark.sql.session.timeZone", settings.spark_timezone)
        yield spark
    finally:
        spark.stop()
