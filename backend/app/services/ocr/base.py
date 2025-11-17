"""Base OCR engine interface."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from PIL import Image
import numpy as np


class OCRResult:
    """OCR result container."""

    def __init__(
        self,
        text: str,
        confidence: float,
        boxes: Optional[List[Dict]] = None,
        metadata: Optional[Dict] = None,
    ):
        self.text = text
        self.confidence = confidence
        self.boxes = boxes or []
        self.metadata = metadata or {}

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "text": self.text,
            "confidence": self.confidence,
            "boxes": self.boxes,
            "metadata": self.metadata,
        }


class BaseOCREngine(ABC):
    """Abstract base class for OCR engines."""

    def __init__(self, languages: List[str] = None):
        """Initialize OCR engine.

        Args:
            languages: List of language codes (e.g., ['en', 'es'])
        """
        self.languages = languages or ["en"]

    @abstractmethod
    def extract_text(self, image: np.ndarray) -> OCRResult:
        """Extract text from image.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult containing extracted text and metadata
        """
        pass

    @abstractmethod
    def extract_text_with_boxes(self, image: np.ndarray) -> OCRResult:
        """Extract text with bounding boxes.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with text and bounding box coordinates
        """
        pass

    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image before OCR.

        Args:
            image: Input image

        Returns:
            Preprocessed image
        """
        # Default implementation - can be overridden
        return image

    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Return the name of the OCR engine."""
        pass
