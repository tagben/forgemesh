# Copyright (c) 2026 Ben Tagger
# SPDX-License-Identifier: Apache-2.0
"""Source-database tests for the PostgreSQL code paths.

No PostgreSQL server is needed: SQLite accepts the same double-quoted
identifiers and CAST(x AS TEXT) expression, so after loading a SQLite fixture
we switch the engine's dialect name to ``postgresql`` and exercise the exact
SQL the inspector emits for a PostgreSQL source. Generic table/column names
only (see CONTRIBUTING.md).
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import create_engine, text

from semantic_mapper.config.settings import Settings
from semantic_mapper.db.inspector import MySQLInspector


def _postgres_dialect_inspector(tmp_path, statements):
    """MySQLInspector over a SQLite file whose engine reports dialect 'postgresql'."""
    db = tmp_path / "source.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    settings = Settings(
        DATABASE_URL=f"sqlite:///{db}",
        OPENAI_API_KEY="x",
        LOW_CARDINALITY_THRESHOLD=20,
        LOW_CARDINALITY_RATIO=0.5,
    )
    inspector = MySQLInspector(settings)
    # Exercise the PostgreSQL SQL path against SQLite's compatible syntax.
    inspector.engine.dialect.name = "postgresql"
    return inspector


class TestPostgresInspectorSql:
    def test_profiles_reserved_identifiers_and_json_columns(self, tmp_path):
        rows = [
            f"INSERT INTO \"order\" VALUES ({i}, 'group{i % 3}', '{{\"k\": {i % 2}}}')"
            for i in range(30)
        ]
        inspector = _postgres_dialect_inspector(tmp_path, [
            'CREATE TABLE "order" ('
            '  "id" INTEGER PRIMARY KEY,'
            '  "select" TEXT,'
            '  "payload" JSON'
            ')',
            *rows,
        ])

        profiles = inspector.profile_all()
        order = next(p for p in profiles if p.table_name == "order")
        assert order.row_count == 30
        assert order.columns["id"].is_primary_key is True
        assert order.columns["select"].distinct_count == 3
        # JSON is profiled through its text form (PostgreSQL json has no equality).
        payload = order.columns["payload"]
        assert payload.distinct_count == 2
        assert sum(int(v["count"]) for v in payload.top_values) == 30
        assert all(isinstance(v["value"], str) for v in payload.top_values)

    def test_value_overlap_fk_inference_uses_postgres_quoting(self, tmp_path):
        inspector = _postgres_dialect_inspector(tmp_path, [
            'CREATE TABLE "dimension" ("code" TEXT PRIMARY KEY, "label" TEXT)',
            'CREATE TABLE "fact" ("row_id" INTEGER PRIMARY KEY, "category" TEXT, "qty" INTEGER)',
            *[f"INSERT INTO \"dimension\" VALUES ('K{i}', 'Label {i}')" for i in range(6)],
            *[
                f"INSERT INTO \"fact\" (\"category\", \"qty\") VALUES ('K{i % 6}', {i})"
                for i in range(30)
            ],
        ])

        profiles = inspector.profile_all()
        fact = next(p for p in profiles if p.table_name == "fact")
        fks = {(fk["column"], fk["ref_table"]) for fk in fact.foreign_keys}
        assert ("category", "dimension") in fks


class TestDetectFormatsNativeTypes:
    def _inspector(self):
        settings = Settings(DATABASE_URL="sqlite:///:memory:", OPENAI_API_KEY="x")
        return MySQLInspector(settings)

    def test_native_date_and_datetime_objects(self):
        ins = self._inspector()
        formats = ins._detect_formats([
            dt.date(2024, 1, 2),
            dt.datetime(2024, 1, 2, 10, 30, 0),
            dt.datetime(2024, 1, 2, 10, 30, 0, tzinfo=dt.timezone.utc),
        ])
        assert set(formats) == {"YYYY-MM-DD", "YYYY-MM-DD HH:MM:SS", "ISO8601-TZ"}

    def test_string_formats_still_detected(self):
        ins = self._inspector()
        formats = ins._detect_formats(["2024-01-02", "2024-01-02T10:30:00Z"])
        assert set(formats) == {"YYYY-MM-DD", "ISO8601-UTC"}
