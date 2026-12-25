# Copyright (c) 2026 Ben Tagger
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for dialect-aware source SQL helpers."""
from __future__ import annotations

import pytest

from semantic_mapper.db.dialect import (
    backend_name,
    cast_as_text,
    display_name,
    identifier_quoting_rule,
    quote_identifier,
    read_execution_options,
)


class TestBackendName:
    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            ("mysql+pymysql://root:password@localhost:3307/bronze_db", "mysql"),
            ("postgresql+psycopg2://root:password@localhost:5432/bronze_db", "postgresql"),
            ("postgresql://user:pass@db.example/bronze", "postgresql"),
            ("sqlite:///:memory:", "sqlite"),
        ],
    )
    def test_known_urls(self, url, expected):
        assert backend_name(url) == expected

    def test_unparseable_url_returns_empty(self):
        assert backend_name("not a sqlalchemy url") == ""


class TestQuoteIdentifier:
    @pytest.mark.parametrize("dialect", ["mysql", "mariadb"])
    def test_mysql_family_uses_backticks(self, dialect):
        assert quote_identifier(dialect, "raw_events") == "`raw_events`"

    @pytest.mark.parametrize("dialect", ["postgresql", "sqlite"])
    def test_standard_dialects_use_double_quotes(self, dialect):
        assert quote_identifier(dialect, "raw_events") == '"raw_events"'

    def test_embedded_delimiter_is_doubled(self):
        assert quote_identifier("mysql", "weird`name") == "`weird``name`"
        assert quote_identifier("postgresql", 'weird"name') == '"weird""name"'

    def test_reserved_word_is_always_quoted(self):
        assert quote_identifier("postgresql", "order") == '"order"'
        assert quote_identifier("mysql", "order") == "`order`"


class TestCastAsText:
    def test_mysql_uses_char(self):
        assert cast_as_text("mysql", "`payload`") == "CAST(`payload` AS CHAR)"

    @pytest.mark.parametrize("dialect", ["postgresql", "sqlite"])
    def test_postgres_and_sqlite_use_text(self, dialect):
        assert cast_as_text(dialect, '"payload"') == 'CAST("payload" AS TEXT)'


class TestReadExecutionOptions:
    @pytest.mark.parametrize("dialect", ["mysql", "mariadb", "sqlite"])
    def test_read_uncommitted_for_mysql_and_sqlite(self, dialect):
        assert read_execution_options(dialect) == {"isolation_level": "READ UNCOMMITTED"}

    @pytest.mark.parametrize("dialect", ["postgresql", "postgres", "oracle"])
    def test_no_explicit_isolation_for_other_dialects(self, dialect):
        assert read_execution_options(dialect) == {}


class TestDisplayHelpers:
    def test_display_name(self):
        assert display_name("postgresql") == "PostgreSQL"
        assert display_name("mysql") == "MySQL"

    def test_identifier_quoting_rule(self):
        assert "backtick" in identifier_quoting_rule("mysql")
        assert "double-quoted" in identifier_quoting_rule("postgresql")
