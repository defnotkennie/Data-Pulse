"""Local Spark session and CSV ingestion."""

import os
import sys
from pathlib import Path

import pyspark
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import StringType, StructField, StructType

from datapulse.intake import CsvDataset


def local_spark() -> SparkSession:
    if os.name == "nt":
        # Spark's Windows batch launcher tests PYSPARK_PYTHON without quoting it.
        os.environ["PATH"] = f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '')}"
        os.environ.setdefault("PYSPARK_PYTHON", Path(sys.executable).name)
        os.environ.setdefault("SPARK_HOME", str(Path(pyspark.__file__).parent))
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    return (
        SparkSession.builder.master("local[2]")
        .appName("DataPulse")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )


def to_dataframe(spark: SparkSession, dataset: CsvDataset) -> DataFrame:
    schema = StructType(
        [StructField(f"c{index}", StringType(), False) for index in range(len(dataset.headers))]
    )
    return spark.createDataFrame(dataset.records, schema)
