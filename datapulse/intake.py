"""Validate the CSV structure before handing the file to Spark."""

import csv
import io
from dataclasses import dataclass


class CsvInputError(ValueError):
    """An upload that the CSV pipeline cannot read."""


@dataclass(frozen=True)
class CsvDataset:
    headers: tuple[str, ...]
    records: tuple[tuple[str, ...], ...]


def read_csv(content: bytes) -> CsvDataset:
    """Decode a header-based CSV and preserve field values as text."""
    if b"\x00" in content:
        raise CsvInputError("CSV files cannot contain null bytes.")

    with io.TextIOWrapper(io.BytesIO(content), encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        try:
            headers = next(reader, None)
            if not headers or any(not header.strip() for header in headers):
                raise CsvInputError("The CSV needs a header with a name for every column.")
            names = {header.strip().casefold() for header in headers}
            if len(names) != len(headers):
                raise CsvInputError("Column names must be unique, ignoring case and padding.")

            records = []
            for record_number, fields in enumerate(reader, start=2):
                if not fields:
                    continue
                if len(fields) != len(headers):
                    raise CsvInputError(
                        f"Record {record_number} has {len(fields)} "
                        f"{'field' if len(fields) == 1 else 'fields'}. Expected {len(headers)}."
                    )
                records.append(tuple(fields))
        except UnicodeDecodeError as exc:
            raise CsvInputError("Save the CSV as UTF-8 and upload it again.") from exc
        except csv.Error as exc:
            raise CsvInputError(f"Invalid CSV quoting near line {reader.line_num}.") from exc

    return CsvDataset(tuple(headers), tuple(records))
