# Copyright (c) 2026 Ben Tagger
# SPDX-License-Identifier: Apache-2.0
"""Dialect-aware SQL helpers for code that reads a source database.

ForgeMesh reads bronze tables through SQLAlchemy, so the same query code must
run against MySQL, PostgreSQL and the in-memory SQLite used by tests. The
helpers here cover the small set of differences that matter for read-only
source access: identifier quoting and connection isolation options.
"""
from __future__ import annotations


def backend_name(url: str) -> str:
    """Return the SQLAlchemy backend name for *url* (e.g. ``postgresql``)."""
    from sqlalchemy.engine import make_url

    try:
        return make_url(url).get_backend_name()
    except Exception:
        return ""


def display_name(dialect_name: str) -> str:
    """Human-readable SQL dialect name for prompts and docs."""
    return {
        "mysql": "MySQL",
        "mariadb": "MariaDB",
        "postgresql": "PostgreSQL",
        "sqlite": "SQLite",
    }.get(dialect_name, dialect_name or "SQL")


def identifier_quoting_rule(dialect_name: str) -> str:
    """One-line identifier-quoting instruction for an NL→SQL prompt."""
    if dialect_name in ("mysql", "mariadb"):
        return "Use backtick-quoted identifiers."
    return "Use double-quoted identifiers."


def quote_identifier(dialect_name: str, name: str) -> str:
    """Quote an SQL identifier for *dialect_name*.

    MySQL/MariaDB delimit identifiers with backticks; PostgreSQL and SQLite use
    double quotes (the SQL standard). Embedded delimiter characters are doubled.
    """
    if dialect_name in ("mysql", "mariadb"):
        return "`" + name.replace("`", "``") + "`"
    return '"' + name.replace('"', '""') + '"'


def cast_as_text(dialect_name: str, expr: str) -> str:
    """Return an SQL expression casting *expr* to text.

    PostgreSQL and SQLite use ``CAST(x AS TEXT)``; MySQL has no TEXT cast target
    and uses ``CAST(x AS CHAR)``.
    """
    if dialect_name in ("mysql", "mariadb"):
        return f"CAST({expr} AS CHAR)"
    return f"CAST({expr} AS TEXT)"


def read_execution_options(dialect_name: str) -> dict:
    """Return SQLAlchemy execution options for read-only source connections.

    MySQL's default REPEATABLE READ can block on concurrent writers, so profiling
    and batch reads use READ UNCOMMITTED (SQLite accepts the same option).
    PostgreSQL's default READ COMMITTED already provides non-blocking MVCC
    snapshot reads and its READ UNCOMMITTED level is only an alias, so no option
    is needed there.
    """
    if dialect_name in ("mysql", "mariadb", "sqlite"):
        return {"isolation_level": "READ UNCOMMITTED"}
    return {}
