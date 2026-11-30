"""SQLAlchemy ORM models for all tables specified in PART 10 of the master
prompt: Project, Reference, Provider, SearchResult, Download, SearchHistory,
Setting.
"""

from __future__ import annotations

import datetime
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime.datetime:
    return datetime.datetime.utcnow()


class Project(Base):
    """A research project: a collection of references and their output directory."""

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_directory: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    references: Mapped[list["Reference"]] = relationship(
        "Reference", back_populates="project", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_projects_name", "name"),)


class Reference(Base):
    """A single bibliographic reference belonging to a project."""

    __tablename__ = "references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )

    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    original_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    authors: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-encoded list or delimited string
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    journal: Mapped[str | None] = mapped_column(String(512), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    isbn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    matching_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project: Mapped["Project"] = relationship("Project", back_populates="references")
    search_results: Mapped[list["SearchResult"]] = relationship(
        "SearchResult", back_populates="reference", cascade="all, delete-orphan"
    )
    downloads: Mapped[list["Download"]] = relationship(
        "Download", back_populates="reference", cascade="all, delete-orphan"
    )
    search_history: Mapped[list["SearchHistory"]] = relationship(
        "SearchHistory", back_populates="reference", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_references_project_id", "project_id"),
        Index("ix_references_doi", "doi"),
        Index("ix_references_title", "title"),
        Index("ix_references_status", "status"),
    )


class Provider(Base):
    """An academic source/provider adapter and its configuration/status."""

    __tablename__ = "providers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    configuration: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-encoded config
    last_checked: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="unknown", nullable=False)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    search_results: Mapped[list["SearchResult"]] = relationship(
        "SearchResult", back_populates="provider"
    )
    search_history: Mapped[list["SearchHistory"]] = relationship(
        "SearchHistory", back_populates="provider"
    )

    __table_args__ = (Index("ix_providers_status", "status"),)


class SearchResult(Base):
    """A candidate result returned by a provider for a given reference."""

    __tablename__ = "search_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("references.id", ondelete="CASCADE"), nullable=False
    )
    provider_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("providers.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    pdf_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    access_type: Mapped[str | None] = mapped_column(String(64), nullable=True)  # open/closed/restricted/etc.
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    license: Mapped[str | None] = mapped_column(String(128), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    discovered_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    reference: Mapped["Reference"] = relationship("Reference", back_populates="search_results")
    provider: Mapped["Provider | None"] = relationship("Provider", back_populates="search_results")

    __table_args__ = (
        Index("ix_search_results_reference_id", "reference_id"),
        Index("ix_search_results_provider_id", "provider_id"),
    )


class Download(Base):
    """A download attempt (and outcome) for a reference."""

    __tablename__ = "downloads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("references.id", ondelete="CASCADE"), nullable=False
    )

    file_path: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)  # SHA-256
    status: Mapped[str] = mapped_column(String(64), default="queued", nullable=False)
    started_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    reference: Mapped["Reference"] = relationship("Reference", back_populates="downloads")

    __table_args__ = (
        Index("ix_downloads_reference_id", "reference_id"),
        Index("ix_downloads_status", "status"),
    )


class SearchHistory(Base):
    """A record of a single provider query made for a reference."""

    __tablename__ = "search_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("references.id", ondelete="CASCADE"), nullable=False
    )
    provider_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("providers.id", ondelete="SET NULL"), nullable=True
    )

    query: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime.datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    result_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    reference: Mapped["Reference"] = relationship("Reference", back_populates="search_history")
    provider: Mapped["Provider | None"] = relationship("Provider", back_populates="search_history")

    __table_args__ = (
        Index("ix_search_history_reference_id", "reference_id"),
        Index("ix_search_history_provider_id", "provider_id"),
    )


class Setting(Base):
    """A simple key/value application setting persisted in the database."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
