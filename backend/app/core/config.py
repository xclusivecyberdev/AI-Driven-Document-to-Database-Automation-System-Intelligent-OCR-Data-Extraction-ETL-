"""Core configuration settings for the document automation system."""

from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import validator
import os


class Settings(BaseSettings):
    """Application settings."""

    # API Settings
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Document Automation System"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "AI-Driven Document-to-Database Automation System"

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALGORITHM: str = "HS256"

    # Database - PostgreSQL
    POSTGRES_SERVER: str = os.getenv("POSTGRES_SERVER", "localhost")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "postgres")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "document_automation")
    POSTGRES_PORT: str = os.getenv("POSTGRES_PORT", "5432")

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    # Database - MongoDB
    MONGODB_URL: str = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    MONGODB_DB: str = os.getenv("MONGODB_DB", "document_automation")

    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = 0

    # OCR Settings
    OCR_ENGINE: str = os.getenv("OCR_ENGINE", "easyocr")  # tesseract, easyocr, transformer
    OCR_LANGUAGES: List[str] = ["en"]
    TESSERACT_CMD: Optional[str] = os.getenv("TESSERACT_CMD", None)

    # Pre-processing Settings
    IMAGE_PREPROCESSING_ENABLED: bool = True
    AUTO_DESKEW: bool = True
    NOISE_REDUCTION: bool = True
    CONTRAST_ENHANCEMENT: bool = True

    # Extraction Settings
    NER_MODEL: str = "en_core_web_sm"  # spaCy model
    TRANSFORMER_NER_MODEL: str = "dslim/bert-base-NER"
    CONFIDENCE_THRESHOLD: float = 0.7

    # Validation Settings
    ENABLE_DUPLICATE_DETECTION: bool = True
    ENABLE_VENDOR_VERIFICATION: bool = True
    ENABLE_ANOMALY_DETECTION: bool = True

    # File Storage
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_UPLOAD_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: List[str] = ["pdf", "png", "jpg", "jpeg", "tiff", "bmp"]

    # Processing
    MAX_WORKERS: int = 4
    BATCH_SIZE: int = 10
    PROCESSING_TIMEOUT: int = 300  # 5 minutes

    # Celery
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "logs/app.log")

    # External APIs
    WEBHOOK_URL: Optional[str] = os.getenv("WEBHOOK_URL", None)
    ERP_API_URL: Optional[str] = os.getenv("ERP_API_URL", None)
    ERP_API_KEY: Optional[str] = os.getenv("ERP_API_KEY", None)

    # Model Paths
    MODELS_DIR: str = "./models"
    CUSTOM_MODEL_PATH: Optional[str] = None

    # Analytics
    ENABLE_ANALYTICS: bool = True
    ANALYTICS_RETENTION_DAYS: int = 90

    class Config:
        case_sensitive = True
        env_file = ".env"


settings = Settings()
