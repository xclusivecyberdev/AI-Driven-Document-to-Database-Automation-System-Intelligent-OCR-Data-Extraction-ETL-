"""Tesseract OCR engine implementation."""

import pytesseract
from PIL import Image
import numpy as np
from typing import List
from .base import BaseOCREngine, OCRResult


class TesseractEngine(BaseOCREngine):
    """Tesseract OCR engine."""

    def __init__(self, languages: List[str] = None, tesseract_cmd: str = None):
        """Initialize Tesseract engine.

        Args:
            languages: List of language codes
            tesseract_cmd: Path to tesseract executable
        """
        super().__init__(languages)

        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    @property
    def engine_name(self) -> str:
        """Return engine name."""
        return "tesseract"

    def extract_text(self, image: np.ndarray) -> OCRResult:
        """Extract text using Tesseract.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with extracted text
        """
        # Convert numpy array to PIL Image
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image)

        # Configure language
        lang = "+".join(self.languages)

        # Extract text
        text = pytesseract.image_to_string(image, lang=lang)

        # Get confidence data
        data = pytesseract.image_to_data(image, lang=lang, output_type=pytesseract.Output.DICT)

        # Calculate average confidence (excluding -1 values)
        confidences = [int(conf) for conf in data["conf"] if int(conf) != -1]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return OCRResult(
            text=text.strip(),
            confidence=avg_confidence / 100.0,  # Normalize to 0-1
            metadata={
                "engine": self.engine_name,
                "languages": self.languages,
                "word_count": len([w for w in data["text"] if w.strip()]),
            },
        )

    def extract_text_with_boxes(self, image: np.ndarray) -> OCRResult:
        """Extract text with bounding boxes.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with text and bounding boxes
        """
        # Convert numpy array to PIL Image
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image)

        # Configure language
        lang = "+".join(self.languages)

        # Extract text and data
        data = pytesseract.image_to_data(image, lang=lang, output_type=pytesseract.Output.DICT)

        # Build boxes list
        boxes = []
        full_text = []

        for i in range(len(data["text"])):
            text = data["text"][i].strip()
            if not text:
                continue

            conf = int(data["conf"][i])
            if conf == -1:
                continue

            box = {
                "text": text,
                "confidence": conf / 100.0,
                "bbox": {
                    "x": data["left"][i],
                    "y": data["top"][i],
                    "width": data["width"][i],
                    "height": data["height"][i],
                },
                "block_num": data["block_num"][i],
                "par_num": data["par_num"][i],
                "line_num": data["line_num"][i],
                "word_num": data["word_num"][i],
            }
            boxes.append(box)
            full_text.append(text)

        # Calculate average confidence
        confidences = [box["confidence"] for box in boxes]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return OCRResult(
            text=" ".join(full_text),
            confidence=avg_confidence,
            boxes=boxes,
            metadata={
                "engine": self.engine_name,
                "languages": self.languages,
                "total_boxes": len(boxes),
            },
        )

    def extract_text_by_region(
        self, image: np.ndarray, region: tuple
    ) -> OCRResult:
        """Extract text from specific region.

        Args:
            image: Image as numpy array
            region: Tuple of (x, y, width, height)

        Returns:
            OCRResult from specified region
        """
        x, y, w, h = region

        # Crop image to region
        if isinstance(image, np.ndarray):
            cropped = image[y : y + h, x : x + w]
        else:
            cropped = image.crop((x, y, x + w, y + h))

        return self.extract_text(cropped)

    def detect_orientation(self, image: np.ndarray) -> dict:
        """Detect image orientation and script.

        Args:
            image: Image as numpy array

        Returns:
            Dictionary with orientation info
        """
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image)

        osd = pytesseract.image_to_osd(image, output_type=pytesseract.Output.DICT)

        return {
            "orientation": osd.get("orientation", 0),
            "rotate": osd.get("rotate", 0),
            "orientation_confidence": osd.get("orientation_conf", 0) / 100.0,
            "script": osd.get("script", "Latin"),
            "script_confidence": osd.get("script_conf", 0) / 100.0,
        }
