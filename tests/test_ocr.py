"""Tests for OCR engines."""

import pytest
import numpy as np
from PIL import Image
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.services.ocr.tesseract_engine import TesseractEngine
from app.services.ocr.easyocr_engine import EasyOCREngine
from app.services.ocr.ocr_manager import OCRManager


@pytest.fixture
def sample_image():
    """Create a simple test image with text."""
    # Create a white image with black text
    image = Image.new('RGB', (400, 100), color='white')
    # Note: In real tests, you'd use PIL.ImageDraw to add text
    return np.array(image)


@pytest.fixture
def ocr_manager():
    """Create OCR manager instance."""
    return OCRManager(
        primary_engine="tesseract",
        fallback_engines=["easyocr"],
        confidence_threshold=0.5
    )


class TestTesseractEngine:
    """Tests for Tesseract OCR engine."""

    def test_engine_initialization(self):
        """Test Tesseract engine can be initialized."""
        engine = TesseractEngine(languages=["en"])
        assert engine.engine_name == "tesseract"
        assert engine.languages == ["en"]

    def test_extract_text(self, sample_image):
        """Test text extraction."""
        engine = TesseractEngine(languages=["en"])
        result = engine.extract_text(sample_image)

        assert result is not None
        assert hasattr(result, 'text')
        assert hasattr(result, 'confidence')
        assert 0 <= result.confidence <= 1

    def test_extract_text_with_boxes(self, sample_image):
        """Test text extraction with bounding boxes."""
        engine = TesseractEngine(languages=["en"])
        result = engine.extract_text_with_boxes(sample_image)

        assert result is not None
        assert hasattr(result, 'boxes')
        assert isinstance(result.boxes, list)


class TestEasyOCREngine:
    """Tests for EasyOCR engine."""

    def test_engine_initialization(self):
        """Test EasyOCR engine can be initialized."""
        engine = EasyOCREngine(languages=["en"], gpu=False)
        assert engine.engine_name == "easyocr"
        assert engine.languages == ["en"]

    @pytest.mark.slow
    def test_extract_text(self, sample_image):
        """Test text extraction."""
        engine = EasyOCREngine(languages=["en"], gpu=False)
        result = engine.extract_text(sample_image)

        assert result is not None
        assert hasattr(result, 'text')
        assert hasattr(result, 'confidence')


class TestOCRManager:
    """Tests for OCR Manager."""

    def test_manager_initialization(self):
        """Test OCR manager initialization."""
        manager = OCRManager(primary_engine="tesseract")
        assert manager.primary_engine == "tesseract"
        assert "tesseract" in manager.get_available_engines()

    def test_extract_text(self, ocr_manager, sample_image):
        """Test text extraction through manager."""
        result = ocr_manager.extract_text(sample_image)

        assert result is not None
        assert hasattr(result, 'text')
        assert hasattr(result, 'confidence')
        assert 'engine_used' in result.metadata

    def test_fallback_mechanism(self, sample_image):
        """Test fallback to secondary engine."""
        manager = OCRManager(
            primary_engine="tesseract",
            fallback_engines=["easyocr"],
            confidence_threshold=0.9  # High threshold to trigger fallback
        )

        result = manager.extract_text(sample_image, use_fallback=True)
        assert result is not None

    def test_confidence_threshold(self, ocr_manager):
        """Test confidence threshold setting."""
        ocr_manager.set_confidence_threshold(0.8)
        assert ocr_manager.confidence_threshold == 0.8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
