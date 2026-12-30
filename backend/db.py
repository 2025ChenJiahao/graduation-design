"""Persistent state. Files are stored separately under the runtime directory."""
import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint, create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(UTC)


def iso(value: datetime):
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 << 20)
    return f"scrypt1${salt.hex()}${digest.hex()}"


def matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[1])
    return hmac.compare_digest(password_hash(password, salt), stored)


def token_hash(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(default=True)


class Login(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(16), index=True, default="ready")
    progress: Mapped[int] = mapped_column(default=0)
    stage: Mapped[str] = mapped_column(String(256), default="等待分析")
    error: Mapped[str | None] = mapped_column(Text)
    demo: Mapped[bool] = mapped_column(default=False)
    meta: Mapped[dict | None] = mapped_column(JSON)
    source: Mapped[str | None] = mapped_column(String(64))
    result: Mapped[str | None] = mapped_column(String(32))
    report_count: Mapped[int] = mapped_column(default=0)
    reports: Mapped[list["Report"]] = relationship(order_by="Report.version.desc()")


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("case_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"))
    version: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    source_result: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    username: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(Text)


class Setting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[str | None] = mapped_column(String(256))


def audit(db, username, action, detail=""):
    db.add(Audit(username=username, action=action, detail=detail))


class Store:
    def __init__(self):
        runtime = Path(os.getenv("ARTERYLAB_RUNTIME", ROOT / ".runtime")).resolve()
        self.images = runtime / "images"
        self.weights = Path(os.getenv("ARTERYLAB_WEIGHTS", ROOT / "weights")).resolve()
        if (self.weights == self.images or self.weights in self.images.parents
                or self.images in self.weights.parents):
            raise ValueError("模型目录与影像目录必须分开")
        url = os.getenv("DATABASE_URL")
        target = make_url(url) if url else URL.create("sqlite", database=str(runtime / "arterylab.db"))
        if target.drivername in {"postgres", "postgresql"}:
            target = target.set(drivername="postgresql+psycopg")
        self.engine = create_engine(target, pool_pre_ping=True)
        if target.get_backend_name() == "sqlite":
            event.listen(self.engine, "connect", self._sqlite)
        self.session = sessionmaker(self.engine, expire_on_commit=False)

    @staticmethod
    def _sqlite(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=15000")

    def initialize(self):
        self.images.mkdir(parents=True, exist_ok=True)
        self.weights.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(self.engine)

    def models(self):
        return {p.name: p for p in self.weights.iterdir()
                if p.suffix.lower() == ".pt" and p.is_file() and not p.is_symlink()
                and p.resolve().parent == self.weights and len(p.name) <= 255}
