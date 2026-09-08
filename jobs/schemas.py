"""Explicit Spark StructTypes for each CDC source table's before/after payload.

Debezium's PostgreSQL connector encodes typed values using its own semantic
types. Two matter here:
  - Postgres DATE            -> io.debezium.time.Date       -> int32 (days since epoch)
  - Postgres TIMESTAMPTZ      -> io.debezium.time.ZonedTimestamp -> string (ISO-8601 w/ offset)
Everything else (ids, names, free text) comes through as plain JSON strings.
This is a well-known Debezium gotcha -- DATE columns silently show up as
small integers, not "2026-01-16" strings -- so DATE_FIELDS below tells
archive_start.py which columns need the epoch-days conversion.
"""
from __future__ import annotations

from pyspark.sql.types import IntegerType, StringType, StructField, StructType

BRANCHES = StructType(
    [
        StructField("branch_id", StringType()),
        StructField("branch_name", StringType()),
        StructField("country", StringType()),
        StructField("region", StringType()),
        StructField("created_at", StringType()),
    ]
)

ADVISORS = StructType(
    [
        StructField("advisor_id", StringType()),
        StructField("advisor_name", StringType()),
        StructField("branch_id", StringType()),
        StructField("hire_date", IntegerType()),
        StructField("created_at", StringType()),
        StructField("updated_at", StringType()),
    ]
)

CUSTOMERS = StructType(
    [
        StructField("customer_id", StringType()),
        StructField("first_name", StringType()),
        StructField("last_name", StringType()),
        StructField("national_id", StringType()),
        StructField("email", StringType()),
        StructField("phone", StringType()),
        StructField("birth_date", IntegerType()),
        StructField("branch_id", StringType()),
        StructField("advisor_id", StringType()),
        StructField("customer_type", StringType()),
        StructField("created_at", StringType()),
        StructField("updated_at", StringType()),
    ]
)

ACCOUNTS = StructType(
    [
        StructField("account_id", StringType()),
        StructField("customer_id", StringType()),
        StructField("account_type", StringType()),
        StructField("currency", StringType()),
        StructField("opened_date", IntegerType()),
        StructField("status", StringType()),
        StructField("created_at", StringType()),
        StructField("updated_at", StringType()),
    ]
)

COMMERCIAL_NOTES = StructType(
    [
        StructField("note_id", StringType()),
        StructField("customer_id", StringType()),
        StructField("advisor_id", StringType()),
        StructField("note_type", StringType()),
        StructField("note_text", StringType()),
        StructField("note_date", IntegerType()),
        StructField("created_at", StringType()),
    ]
)

TABLE_SCHEMAS = {
    "branches": BRANCHES,
    "advisors": ADVISORS,
    "customers": CUSTOMERS,
    "accounts": ACCOUNTS,
    "commercial_notes": COMMERCIAL_NOTES,
}

PRIMARY_KEYS = {
    "branches": "branch_id",
    "advisors": "advisor_id",
    "customers": "customer_id",
    "accounts": "account_id",
    "commercial_notes": "note_id",
}

DATE_FIELDS = {
    "branches": [],
    "advisors": ["hire_date"],
    "customers": ["birth_date"],
    "accounts": ["opened_date"],
    "commercial_notes": ["note_date"],
}
