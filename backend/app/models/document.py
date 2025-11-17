"""Database models for document management."""

from sqlalchemy import Column, Integer, String, DateTime, JSON, Float, Boolean, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from ..core.database import Base


class DocumentType(str, enum.Enum):
    """Document type enumeration."""
    INVOICE = "invoice"
    RECEIPT = "receipt"
    CONTRACT = "contract"
    PURCHASE_ORDER = "purchase_order"
    FORM = "form"
    ID_DOCUMENT = "id_document"
    BANK_STATEMENT = "bank_statement"
    BILL_OF_LADING = "bill_of_lading"
    OTHER = "other"


class ProcessingStatus(str, enum.Enum):
    """Processing status enumeration."""
    UPLOADED = "uploaded"
    PREPROCESSING = "preprocessing"
    OCR_IN_PROGRESS = "ocr_in_progress"
    EXTRACTING = "extracting"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    REVIEW_REQUIRED = "review_required"
    APPROVED = "approved"
    REJECTED = "rejected"


class Document(Base):
    """Document model."""

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(String(100), unique=True, index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)  # in bytes
    mime_type = Column(String(100))

    # Document classification
    document_type = Column(SQLEnum(DocumentType), default=DocumentType.OTHER)
    confidence = Column(Float, default=0.0)

    # Processing status
    status = Column(SQLEnum(ProcessingStatus), default=ProcessingStatus.UPLOADED)
    processing_started_at = Column(DateTime, nullable=True)
    processing_completed_at = Column(DateTime, nullable=True)
    processing_time = Column(Float, nullable=True)  # in seconds

    # Metadata
    page_count = Column(Integer, default=1)
    language = Column(String(10), default="en")
    ocr_engine = Column(String(50))

    # User & audit
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Error handling
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    # Relationships
    extractions = relationship("Extraction", back_populates="document", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="document", cascade="all, delete-orphan")


class Extraction(Base):
    """Extraction results model."""

    __tablename__ = "extractions"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)

    # Extracted data (stored as JSON)
    raw_text = Column(Text)
    structured_data = Column(JSON)  # Extracted fields
    entities = Column(JSON)  # NER entities
    tables = Column(JSON)  # Extracted tables

    # Invoice-specific fields
    invoice_number = Column(String(100), index=True)
    invoice_date = Column(DateTime, nullable=True)
    due_date = Column(DateTime, nullable=True)

    # Financial fields
    subtotal = Column(Float)
    tax_amount = Column(Float)
    total_amount = Column(Float)
    currency = Column(String(10), default="USD")

    # Vendor/Customer information
    vendor_name = Column(String(255))
    vendor_address = Column(Text)
    vendor_tax_id = Column(String(50))
    customer_name = Column(String(255))
    customer_address = Column(Text)

    # Line items (stored as JSON array)
    line_items = Column(JSON)

    # Confidence scores
    extraction_confidence = Column(Float, default=0.0)
    field_confidences = Column(JSON)  # Per-field confidence scores

    # Validation
    is_validated = Column(Boolean, default=False)
    validation_errors = Column(JSON)
    validation_warnings = Column(JSON)

    # Review status
    requires_review = Column(Boolean, default=False)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_notes = Column(Text)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="extractions")


class AuditLog(Base):
    """Audit log for tracking all changes."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)

    # Action details
    action = Column(String(100), nullable=False)  # upload, process, validate, approve, etc.
    action_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    action_at = Column(DateTime, default=datetime.utcnow)

    # Changes
    changes = Column(JSON)  # Before/after state
    metadata = Column(JSON)  # Additional context

    # IP and user agent
    ip_address = Column(String(45))
    user_agent = Column(String(500))

    # Relationships
    document = relationship("Document", back_populates="audit_logs")


class User(Base):
    """User model for authentication and authorization."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)

    # Profile
    full_name = Column(String(255))
    role = Column(String(50), default="user")  # admin, reviewer, user

    # Status
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

    # API access
    api_key = Column(String(100), unique=True, nullable=True)


class Vendor(Base):
    """Vendor database for verification."""

    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False, index=True)

    # Contact information
    address = Column(Text)
    city = Column(String(100))
    state = Column(String(100))
    country = Column(String(100))
    postal_code = Column(String(20))
    phone = Column(String(50))
    email = Column(String(255))
    website = Column(String(255))

    # Tax and business information
    tax_id = Column(String(50), index=True)
    business_number = Column(String(50))

    # Payment terms
    payment_terms = Column(String(100))
    currency = Column(String(10), default="USD")

    # Status
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)

    # Metadata
    metadata = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
