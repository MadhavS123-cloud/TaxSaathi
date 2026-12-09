"""Copy TaxSaathi rows from Neon into PostgreSQL on this server.

The API does not read NEON_DATABASE_URL. This script is the only thing that
connects to Neon.

    export NEON_DATABASE_URL='postgresql://USER:PASSWORD@HOST.neon.tech/neondb?sslmode=require'
    export DATABASE_URL='postgresql://taxsaathi:PASSWORD@127.0.0.1:5432/taxsaathi'
    python scripts/migrate_neon_to_postgres.py --dry-run
    python scripts/migrate_neon_to_postgres.py

Re-running is safe. Each table is upserted on its primary key inside one
transaction, then committed. Rows that exist only in the destination are
left in place. Primary keys and foreign keys are preserved. Stop the API
before copying so Neon is not changing during the read.

SOURCE_DATABASE_URL is accepted as an alias of NEON_DATABASE_URL.
A host on neon.tech gets sslmode=require when the URL does not already
set sslmode. The destination URL is used as written.
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import sys

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from sqlalchemy import MetaData, Table, bindparam, create_engine, select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.pool import NullPool

logger = logging.getLogger("migrate_neon")
_URL_IN_TEXT = re.compile(r"postgres(?:ql)?(?:\+\w+)?://\S+")


def _redact(message: str) -> str:
    return _URL_IN_TEXT.sub("postgresql://***", message)

# alembic_version is rewritten by `alembic upgrade head` on the destination.
SKIP_TABLES = {"alembic_version"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def prepare_source_url(url: str) -> str:
    """Normalize a source URL and require SSL for Neon hosts."""
    from db.session import normalize_database_url

    normalized = normalize_database_url(url)
    try:
        host = (make_url(normalized).host or "").lower()
    except ArgumentError as exc:
        raise RuntimeError(
            "Could not parse NEON_DATABASE_URL. "
            "URL-encode special characters in the password."
        ) from exc
    if host.endswith("neon.tech") and "sslmode=" not in normalized.lower():
        sep = "&" if "?" in normalized else "?"
        normalized = f"{normalized}{sep}sslmode=require"
    return normalized


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _host_key(host: str | None) -> str:
    value = (host or "").lower()
    if value in _LOCAL_HOSTS:
        return "127.0.0.1"
    return value


def same_database(left_url: str, right_url: str) -> bool:
    left, right = make_url(left_url), make_url(right_url)
    if left.get_backend_name() != right.get_backend_name():
        return False
    if left.get_backend_name() == "sqlite":
        return (left.database or "") == (right.database or "")
    return (
        _host_key(left.host) == _host_key(right.host)
        and (left.port or 5432) == (right.port or 5432)
        and (left.database or "") == (right.database or "")
    )


def make_engine(url: str) -> Engine:
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif url.startswith("postgresql"):
        connect_args["connect_timeout"] = 15
        connect_args["application_name"] = "taxsaathi-migrate"
    engine = create_engine(url, poolclass=NullPool, connect_args=connect_args)
    if url.startswith("sqlite"):
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def _public_tables(metadata: MetaData) -> list[Table]:
    tables = []
    for table in metadata.tables.values():
        if table.name in SKIP_TABLES:
            continue
        if table.schema not in (None, "public"):
            continue
        tables.append(table)
    return tables


def _reflect(engine: Engine) -> MetaData:
    metadata = MetaData()
    metadata.reflect(bind=engine)
    return metadata


def _counts(engine: Engine) -> dict[str, int]:
    metadata = _reflect(engine)
    counts: dict[str, int] = {}
    tables = sorted(_public_tables(metadata), key=lambda table: table.name)
    with engine.connect() as conn:
        for table in tables:
            counts[table.name] = int(
                conn.execute(
                    text(f"SELECT COUNT(*) FROM {_quote_ident(table.name)}")
                ).scalar_one()
            )
    return counts


def order_tables(tables: list[Table]) -> list[Table]:
    """Parent tables first. A table's own foreign keys are not a dependency."""
    by_name = {table.name: table for table in tables}
    remaining = {}
    for table in tables:
        needs = set()
        for fk in table.foreign_keys:
            other = fk.column.table.name
            if other != table.name and other in by_name:
                needs.add(other)
        remaining[table.name] = needs

    ordered: list[Table] = []
    ready = sorted(name for name, needs in remaining.items() if not needs)
    seen: set[str] = set()
    while ready:
        name = ready.pop(0)
        if name in seen:
            continue
        seen.add(name)
        ordered.append(by_name[name])
        for other, needs in remaining.items():
            needs.discard(name)
            if other not in seen and not needs and other not in ready:
                ready.append(other)
        ready.sort()

    if len(ordered) != len(tables):
        leftover = ", ".join(sorted(set(by_name) - seen))
        raise RuntimeError(
            "Could not order tables for copy because of a foreign-key cycle: "
            + leftover
        )
    return ordered


def _self_fk_columns(table: Table) -> list[str]:
    names = []
    for fk in table.foreign_keys:
        if fk.column.table.name == table.name:
            names.append(fk.parent.name)
    return names


def _batch_size(column_count: int, requested: int) -> int:
    if column_count <= 0:
        return 1
    # Stay under PostgreSQL's 65535 bind-parameter limit.
    return max(1, min(requested, 30000 // column_count))


def _upsert(conn: Connection, table: Table, rows: list[dict], pk_names: list[str]) -> None:
    if not rows:
        return
    dialect = conn.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as dialect_insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as dialect_insert
    else:
        raise RuntimeError(f"Unsupported destination database: {dialect}")

    inserted = list(rows[0].keys())
    stmt = dialect_insert(table).values(rows)
    updates = {
        name: stmt.excluded[name]
        for name in inserted
        if name not in pk_names
    }
    if updates:
        stmt = stmt.on_conflict_do_update(index_elements=pk_names, set_=updates)
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=pk_names)
    conn.execute(stmt)


def _apply_self_fks(
    conn: Connection,
    table: Table,
    pk_names: list[str],
    fk_names: list[str],
    pending: list[dict],
    batch_size: int,
) -> None:
    if not pending:
        return
    # Prefix the binds so a primary-key name cannot collide with a column name.
    assignments = {name: bindparam(f"b_{name}") for name in fk_names}
    where = [table.c[name] == bindparam(f"pk_{name}") for name in pk_names]
    stmt = table.update().where(*where).values(**assignments)
    payload = []
    for item in pending:
        row = {f"pk_{name}": item[name] for name in pk_names}
        for name in fk_names:
            row[f"b_{name}"] = item[name]
        payload.append(row)
    for start in range(0, len(payload), batch_size):
        conn.execute(stmt, payload[start:start + batch_size])


def _reset_sequences(conn: Connection, tables: list[Table]) -> None:
    if conn.dialect.name != "postgresql":
        return
    for table in tables:
        for column in table.primary_key.columns:
            seq = conn.execute(
                text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": table.name, "column_name": column.name},
            ).scalar()
            if not seq:
                continue
            conn.execute(
                text(
                    "SELECT setval("
                    "CAST(:seq AS regclass), "
                    f"COALESCE((SELECT MAX({_quote_ident(column.name)}) "
                    f"FROM {_quote_ident(table.name)}), 1), "
                    f"(SELECT COUNT(*) FROM {_quote_ident(table.name)}) > 0)"
                ),
                {"seq": seq},
            )


def _copy_table(
    source: Engine,
    dest_conn: Connection,
    src_table: Table,
    dst_table: Table,
    batch_size: int,
) -> int:
    pk_names = [column.name for column in dst_table.primary_key.columns]
    if not pk_names:
        raise RuntimeError(
            f"{dst_table.name} has no primary key. "
            "Refusing to copy it because a second run would duplicate rows."
        )
    dst_names = {column.name for column in dst_table.columns}
    src_names = {column.name for column in src_table.columns}
    common = [column.name for column in src_table.columns if column.name in dst_names]
    missing_pk = [name for name in pk_names if name not in common]
    if missing_pk:
        raise RuntimeError(
            f"{dst_table.name} is missing primary-key columns on one side: "
            + ", ".join(missing_pk)
        )
    skipped = sorted(src_names - dst_names)
    if skipped:
        logger.warning(
            "%s: source columns not on the destination were left behind: %s",
            dst_table.name,
            ", ".join(skipped),
        )
    self_fks = [name for name in _self_fk_columns(dst_table) if name in common]
    size = _batch_size(len(common), batch_size)
    columns = [src_table.c[name] for name in common]
    copied = 0
    pending: list[dict] = []
    batch: list[dict] = []

    def flush() -> None:
        nonlocal batch
        if batch:
            _upsert(dest_conn, dst_table, batch, pk_names)
            batch = []

    with source.connect() as src_conn:
        result = src_conn.execute(select(*columns))
        for mapping in result.mappings():
            record = {name: mapping[name] for name in common}
            saved = {
                name: record[name]
                for name in self_fks
                if record.get(name) is not None
            }
            if saved:
                for name in self_fks:
                    record[name] = None
                pending.append({**{name: record[name] for name in pk_names}, **saved})
            batch.append(record)
            copied += 1
            if len(batch) >= size:
                flush()
        flush()

    _apply_self_fks(dest_conn, dst_table, pk_names, self_fks, pending, size)
    return copied


def migrate_database(
    source_url: str,
    dest_url: str,
    *,
    dry_run: bool = False,
    batch_size: int = 200,
) -> dict:
    """Copy every application table from source_url into dest_url.

    Returns a dict with dry_run, and either source/destination counts or
    the number of source rows upserted per table.
    """
    from db.session import normalize_database_url

    source_url = normalize_database_url(source_url)
    dest_url = normalize_database_url(dest_url)
    try:
        if same_database(source_url, dest_url):
            raise RuntimeError(
                "Source and destination are the same database. Refusing to copy."
            )
    except ArgumentError as exc:
        raise RuntimeError(
            "Could not parse a database URL. "
            "URL-encode special characters in the password."
        ) from exc

    source_engine = make_engine(source_url)
    dest_engine = make_engine(dest_url)
    try:
        source_counts = _counts(source_engine)
        dest_counts = _counts(dest_engine)
        if dry_run:
            logger.info("Dry run. No rows written.")
            for name in sorted(set(source_counts) | set(dest_counts)):
                logger.info(
                    "%s: source %s, destination %s",
                    name,
                    source_counts.get(name, 0),
                    dest_counts.get(name, 0),
                )
            return {
                "dry_run": True,
                "source": source_counts,
                "destination": dest_counts,
            }

        import db.models  # noqa: F401  (register tables on Base)
        from db.session import Base

        Base.metadata.create_all(bind=dest_engine)
        source_md = _reflect(source_engine)
        dest_md = _reflect(dest_engine)
        source_by_name = {table.name: table for table in _public_tables(source_md)}
        dest_by_name = {table.name: table for table in _public_tables(dest_md)}

        missing_on_source = sorted(set(dest_by_name) - set(source_by_name))
        for name in missing_on_source:
            logger.info("Source has no table %s; destination table left as it is.", name)
        extra_on_source = sorted(set(source_by_name) - set(dest_by_name))
        for name in extra_on_source:
            logger.warning(
                "Source table %s is not part of the TaxSaathi schema; not copied.",
                name,
            )

        ordered = order_tables(
            [dest_by_name[name] for name in dest_by_name if name in source_by_name]
        )
        copied: dict[str, int] = {}
        for dst_table in ordered:
            with dest_engine.begin() as dest_conn:
                count = _copy_table(
                    source_engine,
                    dest_conn,
                    source_by_name[dst_table.name],
                    dst_table,
                    batch_size,
                )
                _reset_sequences(dest_conn, [dst_table])
            copied[dst_table.name] = count
            logger.info("%s: upserted %s rows", dst_table.name, count)
        return {"dry_run": False, "tables": copied}
    finally:
        source_engine.dispose()
        dest_engine.dispose()


def _env_source() -> str:
    return (
        os.getenv("NEON_DATABASE_URL", "").strip()
        or os.getenv("SOURCE_DATABASE_URL", "").strip()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Copy TaxSaathi data from Neon into PostgreSQL on this server. "
            "Safe to re-run: rows are upserted by primary key and "
            "destination-only rows are kept."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Connect and print row counts. Do not write.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=200,
        help="Rows per INSERT statement (default 200).",
    )
    args = parser.parse_args(argv)
    if args.batch_size < 1:
        print("Batch size must be at least 1.", file=sys.stderr)
        return 2

    source = _env_source()
    dest = os.getenv("DATABASE_URL", "").strip()
    if not source:
        print(
            "Set NEON_DATABASE_URL to the Neon connection string. "
            "SOURCE_DATABASE_URL is accepted as an alias.",
            file=sys.stderr,
        )
        return 2
    if not dest:
        print(
            "Set DATABASE_URL to PostgreSQL on this server.",
            file=sys.stderr,
        )
        return 2
    if dest.startswith("sqlite"):
        print(
            "DATABASE_URL points at SQLite. "
            "Point it at PostgreSQL on this server.",
            file=sys.stderr,
        )
        return 2

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    try:
        summary = migrate_database(
            prepare_source_url(source),
            dest,
            dry_run=args.dry_run,
            batch_size=args.batch_size,
        )
    except Exception as exc:
        logger.error("%s", _redact(str(exc)))
        return 1

    if summary["dry_run"]:
        print("Dry run finished. No rows were written.")
    else:
        total = sum(summary["tables"].values())
        print(f"Copy finished. Upserted {total} rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
