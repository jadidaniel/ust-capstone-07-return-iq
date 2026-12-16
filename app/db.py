"""SQLite persistence (data/returniq.db). Control 12: SQLite has no row-level security, so EVERY read/write of
tenant data goes through TenantDB, which adds `tenant_id == <token tenant>` to every statement. Other modules
never build queries on the models directly.
"""
import json
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, Integer, String, Text, create_engine, delete, event,
                        func, select, update)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import database_url


def _now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String(32), primary_key=True)
    name = Column(String(100))


class Upload(Base):
    __tablename__ = "uploads"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    filename = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=_now)
    status = Column(String(20), default="uploaded")
    total_rows = Column(Integer, default=0)
    stats = Column(JSON, default=dict)
    availability = Column(JSON, default=dict)
    security_events = Column(JSON, default=list)
    progress_done = Column(Integer, default=0)
    progress_total = Column(Integer, default=0)
    rag_ready = Column(Boolean, default=False)
    insights_source = Column(String(20))
    error = Column(Text)


class Review(Base):
    __tablename__ = "reviews"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer, index=True, nullable=False)
    review_id = Column(String(64))
    sku = Column(String(64))
    product_name = Column(String(200))
    category = Column(String(100))
    brand = Column(String(100))
    order_id = Column(String(64))
    purchase_date = Column(String(32))
    order_value = Column(Float)
    order_quantity = Column(Float)
    currency = Column(String(8))
    user_hash = Column(String(64))
    review_text = Column(Text)  # PII-masked, sanitised
    rating = Column(Float)
    review_date = Column(String(32))
    return_id = Column(String(64))
    return_reason = Column(String(200))
    return_quantity = Column(Float)
    return_date = Column(String(32))
    refund_amount = Column(Float)
    returned = Column(Boolean, default=False)
    quarantined = Column(Boolean, default=False)
    quarantine_reason = Column(String(200))


class ReviewAnalysis(Base):
    __tablename__ = "review_analysis"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer, index=True, nullable=False)
    review_id = Column(String(64), index=True)
    sentiment = Column(String(16))
    category = Column(String(40))
    issue = Column(String(200))
    severity = Column(String(16))
    root_cause = Column(String(200))
    confidence = Column(Float)
    suggested_fix = Column(String(300))
    analysis_status = Column(String(16))  # success | fallback | failed
    provider = Column(String(32))
    model = Column(String(64))
    possible_injection = Column(Boolean, default=False)


class DashboardSnapshot(Base):
    __tablename__ = "dashboard_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer, index=True, nullable=False)
    insights = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=_now)


class DashboardHistory(Base):
    __tablename__ = "dashboard_history"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer, index=True)
    date = Column(String(32))
    reviews = Column(Integer)
    negative_sentiment = Column(Float)
    revenue_leakage = Column(Float)
    top_complaint = Column(String(100))
    high_risk_products = Column(Integer)


class Approval(Base):
    __tablename__ = "approvals"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer, index=True)
    fingerprint = Column(String(64), index=True)
    action_type = Column(String(64))
    title = Column(Text)
    priority = Column(String(10), default="Medium")
    impact_usd = Column(Float, default=0)
    metric_ids = Column(JSON, default=list)
    evidence_review_ids = Column(JSON, default=list)
    status = Column(String(20))  # automatic | pending_approval | approved | rejected
    decision_reason = Column(Text)
    requested_by = Column(String(100))
    approved_by = Column(String(100))
    created_at = Column(DateTime(timezone=True), default=_now)
    decided_at = Column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True)
    ts = Column(DateTime(timezone=True), default=_now)
    event = Column(String(100))
    severity = Column(String(16))
    request_id = Column(String(32))
    detail = Column(JSON)


class TokenBudget(Base):
    __tablename__ = "token_budget"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    day = Column(String(10), index=True)
    tokens_used = Column(Integer, default=0)


class ChatMemory(Base):
    __tablename__ = "chat_memory"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String(32), index=True, nullable=False)
    upload_id = Column(Integer)
    username = Column(String(100))
    pinned_sku = Column(String(64))
    created_at = Column(DateTime(timezone=True), default=_now)


TENANT_TABLES = [Upload, Review, ReviewAnalysis, DashboardSnapshot, DashboardHistory, Approval, TokenBudget, ChatMemory]

_engine = None
_Session = None


def configure(url: str | None = None):
    """(Re)create the engine. Tests call configure('sqlite:///<tmp>')."""
    global _engine, _Session
    url = url or database_url()
    kwargs = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    _engine = create_engine(url, **kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _pragma(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()

    Base.metadata.create_all(_engine)
    _Session = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def init_db():
    if _engine is None:
        configure()


@contextmanager
def session_scope():
    init_db()
    s: Session = _Session()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def record_audit(rec: dict) -> None:
    """Audit rows are written without tenant filtering on purpose (system-level writer); reads are tenant-scoped."""
    with session_scope() as s:
        s.add(AuditEvent(tenant_id=rec.get("tenant_id"), event=rec["event"], severity=rec["severity"],
                         request_id=rec.get("request_id"), detail=rec.get("detail")))


def get_reviews(session: Session, tenant_id: str, upload_id: int, include_quarantined: bool = True) -> list[Review]:
    """THE way to read reviews: tenant_id is always in the WHERE clause (control 12)."""
    return TenantDB(session, tenant_id).reviews(upload_id, include_quarantined)


class TenantDB:
    """Every statement carries tenant_id. tenant_id comes only from the verified token (never the LLM)."""

    def __init__(self, session: Session, tenant_id: str):
        if not tenant_id:
            raise ValueError("tenant_id is required")
        self.s, self.tenant_id = session, tenant_id

    def _select(self, model):
        return select(model).where(model.tenant_id == self.tenant_id)

    # ---- uploads
    def create_upload(self, filename: str, **fields) -> Upload:
        u = Upload(tenant_id=self.tenant_id, filename=filename, **fields)
        self.s.add(u)
        self.s.flush()
        return u

    def get_upload(self, upload_id: int) -> Upload | None:
        return self.s.execute(self._select(Upload).where(Upload.id == upload_id)).scalar_one_or_none()

    def list_uploads(self) -> list[Upload]:
        return list(self.s.execute(self._select(Upload).order_by(Upload.id.desc())).scalars())

    def update_upload(self, upload_id: int, **fields) -> None:
        self.s.execute(update(Upload).where(Upload.tenant_id == self.tenant_id, Upload.id == upload_id).values(**fields))
        self.s.commit()

    # ---- reviews
    def add_reviews(self, upload_id: int, rows: list[dict]) -> None:
        self.s.add_all([Review(tenant_id=self.tenant_id, upload_id=upload_id, **r) for r in rows])
        self.s.flush()

    def reviews(self, upload_id: int, include_quarantined: bool = True) -> list[Review]:
        q = self._select(Review).where(Review.upload_id == upload_id)
        if not include_quarantined:
            q = q.where(Review.quarantined.is_(False))
        return list(self.s.execute(q.order_by(Review.id)).scalars())

    # ---- analysis
    def save_analyses(self, upload_id: int, rows: list[dict]) -> None:
        self.s.execute(delete(ReviewAnalysis).where(ReviewAnalysis.tenant_id == self.tenant_id, ReviewAnalysis.upload_id == upload_id))
        self.s.add_all([ReviewAnalysis(tenant_id=self.tenant_id, upload_id=upload_id, **r) for r in rows])
        self.s.commit()

    def analyses(self, upload_id: int) -> list[ReviewAnalysis]:
        return list(self.s.execute(self._select(ReviewAnalysis).where(ReviewAnalysis.upload_id == upload_id).order_by(ReviewAnalysis.id)).scalars())

    # ---- snapshots & history
    def save_snapshot(self, upload_id: int, insights: dict) -> None:
        self.s.execute(delete(DashboardSnapshot).where(DashboardSnapshot.tenant_id == self.tenant_id, DashboardSnapshot.upload_id == upload_id))
        self.s.add(DashboardSnapshot(tenant_id=self.tenant_id, upload_id=upload_id, insights=insights))
        self.s.commit()

    def get_snapshot(self, upload_id: int) -> dict | None:
        r = self.s.execute(self._select(DashboardSnapshot).where(DashboardSnapshot.upload_id == upload_id)).scalar_one_or_none()
        return r.insights if r else None

    def add_history(self, upload_id: int, **vals) -> None:
        self.s.execute(delete(DashboardHistory).where(DashboardHistory.tenant_id == self.tenant_id, DashboardHistory.upload_id == upload_id))
        self.s.add(DashboardHistory(tenant_id=self.tenant_id, upload_id=upload_id, **vals))
        self.s.commit()

    def history(self) -> list[DashboardHistory]:
        return list(self.s.execute(self._select(DashboardHistory).order_by(DashboardHistory.id)).scalars())

    # ---- approvals
    def find_approval(self, fingerprint: str) -> Approval | None:
        return self.s.execute(self._select(Approval).where(Approval.fingerprint == fingerprint)).scalars().first()

    def add_approval(self, **fields) -> Approval:
        a = Approval(tenant_id=self.tenant_id, **fields)
        self.s.add(a)
        self.s.commit()
        return a

    def get_approval(self, approval_id: int) -> Approval | None:
        return self.s.execute(self._select(Approval).where(Approval.id == approval_id)).scalar_one_or_none()

    def list_approvals(self, status: str | None = None, upload_id: int | None = None) -> list[Approval]:
        q = self._select(Approval)
        if status:
            q = q.where(Approval.status == status)
        if upload_id is not None:
            q = q.where(Approval.upload_id == upload_id)
        return list(self.s.execute(q.order_by(Approval.id.desc())).scalars())

    def decide_approval(self, approval_id: int, status: str, approver: str) -> Approval | None:
        a = self.get_approval(approval_id)
        if a is None:
            return None
        a.status, a.approved_by, a.decided_at = status, approver, _now()
        self.s.commit()
        return a

    # ---- audit (read)
    def recent_audit(self, limit: int = 20, security_only: bool = False) -> list[AuditEvent]:
        q = self._select(AuditEvent)
        if security_only:
            q = q.where(AuditEvent.severity == "security")
        return list(self.s.execute(q.order_by(AuditEvent.id.desc()).limit(limit)).scalars())

    # ---- token budget
    def tokens_used_today(self, day: str) -> int:
        r = self.s.execute(self._select(TokenBudget).where(TokenBudget.day == day)).scalar_one_or_none()
        return r.tokens_used if r else 0

    def add_tokens(self, day: str, tokens: int) -> None:
        r = self.s.execute(self._select(TokenBudget).where(TokenBudget.day == day)).scalar_one_or_none()
        if r:
            r.tokens_used += tokens
        else:
            self.s.add(TokenBudget(tenant_id=self.tenant_id, day=day, tokens_used=tokens))
        self.s.commit()

    # ---- chat memory (control 11: only validated facts)
    def pin_sku(self, upload_id: int, username: str, sku: str) -> bool:
        exists = self.s.execute(self._select(Review.id).where(Review.upload_id == upload_id, Review.sku == sku).limit(1)).first()
        if not exists:
            return False
        self.s.add(ChatMemory(tenant_id=self.tenant_id, upload_id=upload_id, username=username, pinned_sku=sku))
        self.s.commit()
        return True

    # ---- erasure (control 11)
    def erase_all(self) -> dict:
        counts = {}
        for model in TENANT_TABLES + [AuditEvent]:
            if model is AuditEvent:
                continue  # audit trail is retained (security evidence); it never contains review text
            r = self.s.execute(delete(model).where(model.tenant_id == self.tenant_id))
            counts[model.__tablename__] = r.rowcount
        self.s.commit()
        return counts
