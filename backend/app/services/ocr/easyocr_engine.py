"""EasyOCR engine implementation."""

import easyocr
import numpy as np
from typing import List
from .base import BaseOCREngine, OCRResult


class EasyOCREngine(BaseOCREngine):
    """EasyOCR engine implementation."""

    def __init__(self, languages: List[str] = None, gpu: bool = False):
        """Initialize EasyOCR engine.

        Args:
            languages: List of language codes (e.g., ['en', 'es'])
            gpu: Whether to use GPU acceleration
        """
        super().__init__(languages)
        self.gpu = gpu
        self.reader = easyocr.Reader(self.languages, gpu=gpu)

    @property
    def engine_name(self) -> str:
        """Return engine name."""
        return "easyocr"

    def extract_text(self, image: np.ndarray) -> OCRResult:
        """Extract text using EasyOCR.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with extracted text
        """
        # Perform OCR
        results = self.reader.readtext(image)

        # Combine all text
        full_text = " ".join([detection[1] for detection in results])

        # Calculate average confidence
        if results:
            avg_confidence = sum([detection[2] for detection in results]) / len(results)
        else:
            avg_confidence = 0.0

        return OCRResult(
            text=full_text.strip(),
            confidence=avg_confidence,
            metadata={
                "engine": self.engine_name,
                "languages": self.languages,
                "gpu_enabled": self.gpu,
                "detections": len(results),
            },
        )

    def extract_text_with_boxes(self, image: np.ndarray) -> OCRResult:
        """Extract text with bounding boxes.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with text and bounding boxes
        """
        # Perform OCR with detail
        results = self.reader.readtext(image, detail=1)

        boxes = []
        full_text = []

        for detection in results:
            bbox_coords, text, confidence = detection

            # Convert bbox coordinates to standard format
            # bbox_coords is a list of 4 points [(x1,y1), (x2,y2), (x3,y3), (x4,y4)]
            xs = [point[0] for point in bbox_coords]
            ys = [point[1] for point in bbox_coords]

            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)

            box = {
                "text": text,
                "confidence": confidence,
                "bbox": {
                    "x": int(x_min),
                    "y": int(y_min),
                    "width": int(x_max - x_min),
                    "height": int(y_max - y_min),
                },
                "polygon": [[int(p[0]), int(p[1])] for p in bbox_coords],
            }
            boxes.append(box)
            full_text.append(text)

        # Calculate average confidence
        avg_confidence = (
            sum([box["confidence"] for box in boxes]) / len(boxes) if boxes else 0.0
        )

        return OCRResult(
            text=" ".join(full_text),
            confidence=avg_confidence,
            boxes=boxes,
            metadata={
                "engine": self.engine_name,
                "languages": self.languages,
                "gpu_enabled": self.gpu,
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
        cropped = image[y : y + h, x : x + w]

        return self.extract_text(cropped)

    def detect_language(self, image: np.ndarray) -> List[str]:
        """Detect language in image.

        Args:
            image: Image as numpy array

        Returns:
            List of detected languages
        """
        # EasyOCR doesn't have explicit language detection
        # This would require additional implementation
        # For now, return configured languages
        return self.languages

    def set_recognition_threshold(self, threshold: float):
        """Set recognition threshold.

        Args:
            threshold: Confidence threshold (0-1)
        """
        # Note: EasyOCR doesn't expose this directly
        # Would need to filter results based on confidence
        pass
