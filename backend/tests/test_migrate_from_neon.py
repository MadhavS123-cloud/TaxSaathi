"""Copy from a source database into a destination, preserving keys."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import db.models  # noqa: F401
from db.models import (
    Activity,
    Case,
    ChatMessage,
    Client,
    Document,
    Firm,
    Reconciliation,
    RefreshToken,
    ReviewItem,
    User,
)
from db.session import Base
from scripts.migrate_neon_to_postgres import (
    main,
    migrate_database,
    order_tables,
    prepare_source_url,
)


def test_neon_source_url_requires_ssl_without_logging_changes():
    url = prepare_source_url(
        "postgresql://owner:secret@ep-cool.aws.neon.tech/neondb"
    )
    assert url.startswith("postgresql+psycopg2://owner:secret@")
    assert "sslmode=require" in url

    already = prepare_source_url(
        "postgresql://owner:secret@ep-cool.aws.neon.tech/neondb?sslmode=require"
    )
    assert already.count("sslmode=") == 1

    local = prepare_source_url(
        "postgresql://taxsaathi:secret@127.0.0.1:5432/taxsaathi?connect_timeout=10"
    )
    assert "sslmode" not in local
    assert "connect_timeout=10" in local


def test_copy_order_respects_foreign_keys():
    names = [table.name for table in order_tables(list(Base.metadata.sorted_tables))]
    assert names.index("firms") < names.index("users")
    assert names.index("firms") < names.index("clients")
    assert names.index("clients") < names.index("cases")
    assert names.index("cases") < names.index("documents")
    assert names.index("cases") < names.index("reconciliations")
    assert names.index("cases") < names.index("chat_messages")
    assert names.index("cases") < names.index("activities")
    assert names.index("firms") < names.index("review_items")
    assert names.index("users") < names.index("refresh_tokens")


def _seed(engine):
    Base.metadata.create_all(engine)
    now = datetime(2026, 1, 15, 9, 30, tzinfo=timezone.utc)
    with Session(engine) as db:
        db.add(Firm(id="firm-1", name="Sharma & Associates"))
        db.add(User(
            id="user-1",
            name="CA Rajesh Sharma",
            email="rajesh@firm.in",
            password_hash="hashed-password",
            firm_id="firm-1",
            role="admin",
        ))
        db.add(Client(
            id="client-1",
            firm_id="firm-1",
            legal_name="Apex Traders",
            gstin="27AABCR1234F1Z5",
        ))
        db.add(Case(
            id="case-1",
            firm_id="firm-1",
            client_id="client-1",
            title="FY 2024-25 GST",
            owner="rajesh@firm.in",
        ))
        db.add(Document(
            id="doc-1",
            case_id="case-1",
            filename="invoice.pdf",
            extracted_json={"invoice_number": "INV-1001", "total": 45000},
        ))
        db.add(Reconciliation(
            id="recon-1",
            case_id="case-1",
            result_json={"matched": 3, "exceptions": 1},
        ))
        db.add(ReviewItem(
            id="review-1",
            firm_id="firm-1",
            case_id="case-1",
            item_type="draft_email",
            title="Note to Apex",
            detail="Please send the missing invoice.",
        ))
        db.add(ChatMessage(
            id="chat-1",
            case_id="case-1",
            role="assistant",
            content="Section 16 requires a tax invoice.",
            citations_json=[{"section": "16"}],
        ))
        db.add(Activity(
            id=42,
            firm_id="firm-1",
            case_id="case-1",
            type="upload",
            description="Stored invoice.pdf",
            owner="rajesh@firm.in",
        ))
        db.add(RefreshToken(
            id="token-new",
            user_id="user-1",
            token_hash="b" * 64,
            expires_at=now + timedelta(days=7),
        ))
        db.add(RefreshToken(
            id="token-old",
            user_id="user-1",
            token_hash="a" * 64,
            expires_at=now + timedelta(days=1),
            replaced_by_id="token-new",
        ))
        db.commit()


def _sqlite(path) -> str:
    return "sqlite:///" + path.as_posix()


def test_copy_preserves_ids_and_can_be_rerun(tmp_path):
    source_url = _sqlite(tmp_path / "source.db")
    dest_url = _sqlite(tmp_path / "dest.db")
    source = create_engine(source_url)
    _seed(source)

    dry = migrate_database(source_url, dest_url, dry_run=True)
    assert dry["dry_run"] is True
    assert dry["source"]["firms"] == 1
    assert dry["source"]["activities"] == 1
    assert "firms" not in dry["destination"]

    first = migrate_database(source_url, dest_url)
    assert first["tables"]["firms"] == 1
    assert first["tables"]["refresh_tokens"] == 2
    assert first["tables"]["activities"] == 1

    dest = create_engine(dest_url)
    with Session(dest) as db:
        firm = db.get(Firm, "firm-1")
        assert firm.name == "Sharma & Associates"
        user = db.get(User, "user-1")
        assert user.firm_id == "firm-1"
        assert user.password_hash == "hashed-password"
        case = db.get(Case, "case-1")
        assert case.client_id == "client-1"
        assert case.owner == "rajesh@firm.in"
        document = db.get(Document, "doc-1")
        assert document.extracted_json["invoice_number"] == "INV-1001"
        recon = db.get(Reconciliation, "recon-1")
        assert recon.result_json["matched"] == 3
        old = db.get(RefreshToken, "token-old")
        assert old.replaced_by_id == "token-new"
        assert db.get(Activity, 42).description == "Stored invoice.pdf"
        # A row created on the server after the first copy must survive a re-run.
        db.add(Firm(id="local-only", name="Entered on the server"))
        db.commit()

    with Session(source) as db:
        db.get(Firm, "firm-1").name = "Sharma LLP"
        db.add(Client(id="client-2", firm_id="firm-1", legal_name="Second Client"))
        db.commit()

    second = migrate_database(source_url, dest_url)
    assert second["tables"]["firms"] == 1
    assert second["tables"]["clients"] == 2

    with Session(dest) as db:
        assert db.get(Firm, "firm-1").name == "Sharma LLP"
        assert db.get(Firm, "local-only").name == "Entered on the server"
        assert db.get(Client, "client-2").legal_name == "Second Client"
        assert db.query(Firm).count() == 2
    dest.dispose()
    source.dispose()


def test_same_database_is_refused(tmp_path):
    url = _sqlite(tmp_path / "only.db")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    with pytest.raises(RuntimeError, match="same database"):
        migrate_database(url, url)


def test_cli_requires_connection_strings(monkeypatch):
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("SOURCE_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://taxsaathi:secret@127.0.0.1:5432/taxsaathi")
    assert main([]) == 2

    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@ep.neon.tech/neondb")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///tmp/should-not-be-used.db")
    assert main([]) == 2

    monkeypatch.setenv("DATABASE_URL", "")
    assert main([]) == 2


def test_cli_help_does_not_connect():
    with pytest.raises(SystemExit) as raised:
        main(["--help"])
    assert raised.value.code == 0
