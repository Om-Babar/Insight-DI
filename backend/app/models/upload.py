from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import ForeignKey, String, Integer, DateTime, JSON, Float
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class UploadMetadata(Base):
    __tablename__ = "upload_metadata"

    upload_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # csv, xlsx, json
    detected_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # SALES, INVENTORY, etc.
    detection_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(50), default="UPLOADED")  # UPLOADED, MAPPED, VALIDATED, PROCESSED, ERROR
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    file_profile: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    quality_report: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )


class SchemaMapping(Base):
    __tablename__ = "schema_mappings"

    mapping_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upload_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    source_column: Mapped[str] = mapped_column(String(100), nullable=False)
    canonical_column: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    is_confirmed: Mapped[bool] = mapped_column(default=True)


class Quarantine(Base):
    __tablename__ = "integration_quarantine"
    retryable: Mapped[bool] = mapped_column(default=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(255))
    reason: Mapped[str] = mapped_column(String(255))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class IdentityKey(Base):
    __tablename__ = "integration_identity_keys"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id", ondelete="CASCADE"), index=True)


class EntityAlias(Base):
    __tablename__ = "integration_entity_aliases"
    entity: Mapped[str] = mapped_column(String(16), primary_key=True)
    external_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    canonical_id: Mapped[str] = mapped_column(String(50), index=True)
    method: Mapped[str] = mapped_column(String(40))


class SourceRevision(Base):
    __tablename__ = "integration_source_revisions"
    entity: Mapped[str] = mapped_column(String(24), primary_key=True)
    record_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)


class SchemaVersion(Base):
    __tablename__ = "integration_schema_versions"
    source: Mapped[str] = mapped_column(String(512), primary_key=True)
    entity: Mapped[str] = mapped_column(String(32), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    signature: Mapped[dict] = mapped_column(JSON)
    changes: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MappingEvidence(Base):
    __tablename__ = "integration_mapping_evidence"
    source: Mapped[str] = mapped_column(String(512), primary_key=True)
    entity: Mapped[str] = mapped_column(String(32), primary_key=True)
    header: Mapped[str] = mapped_column(String(255), primary_key=True)
    target: Mapped[str] = mapped_column(String(100))
    successes: Mapped[int] = mapped_column(Integer)
    failures: Mapped[int] = mapped_column(Integer)
    last_digest: Mapped[str] = mapped_column(String(64))


class ExtraFields(Base):
    __tablename__ = "integration_extra_fields"
    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(512))
    entity: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON)
