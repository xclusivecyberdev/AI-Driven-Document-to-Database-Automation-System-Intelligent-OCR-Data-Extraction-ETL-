"""OCR Manager to coordinate multiple OCR engines."""

import numpy as np
from typing import List, Optional, Dict
from enum import Enum
import logging
from .base import BaseOCREngine, OCRResult
from .tesseract_engine import TesseractEngine
from .easyocr_engine import EasyOCREngine
from .transformer_engine import TransformerOCREngine

logger = logging.getLogger(__name__)


class OCREngineType(str, Enum):
    """OCR engine types."""
    TESSERACT = "tesseract"
    EASYOCR = "easyocr"
    TRANSFORMER = "transformer"


class OCRManager:
    """Manages multiple OCR engines with fallback support."""

    def __init__(
        self,
        primary_engine: str = "easyocr",
        fallback_engines: Optional[List[str]] = None,
        languages: List[str] = None,
        confidence_threshold: float = 0.7,
    ):
        """Initialize OCR Manager.

        Args:
            primary_engine: Primary OCR engine to use
            fallback_engines: List of fallback engines
            languages: List of language codes
            confidence_threshold: Minimum confidence to accept result
        """
        self.languages = languages or ["en"]
        self.confidence_threshold = confidence_threshold
        self.engines: Dict[str, BaseOCREngine] = {}

        # Initialize engines
        self._init_engine(primary_engine)

        if fallback_engines:
            for engine_name in fallback_engines:
                self._init_engine(engine_name)

        self.primary_engine = primary_engine
        self.fallback_engines = fallback_engines or []

        logger.info(
            f"OCR Manager initialized with primary: {primary_engine}, "
            f"fallbacks: {self.fallback_engines}"
        )

    def _init_engine(self, engine_name: str) -> None:
        """Initialize specific engine.

        Args:
            engine_name: Name of the engine to initialize
        """
        if engine_name in self.engines:
            return

        try:
            if engine_name == OCREngineType.TESSERACT:
                self.engines[engine_name] = TesseractEngine(languages=self.languages)
            elif engine_name == OCREngineType.EASYOCR:
                self.engines[engine_name] = EasyOCREngine(
                    languages=self.languages, gpu=False
                )
            elif engine_name == OCREngineType.TRANSFORMER:
                self.engines[engine_name] = TransformerOCREngine(
                    languages=self.languages
                )
            else:
                logger.warning(f"Unknown engine type: {engine_name}")
        except Exception as e:
            logger.error(f"Failed to initialize {engine_name}: {e}")

    def extract_text(
        self,
        image: np.ndarray,
        use_fallback: bool = True,
    ) -> OCRResult:
        """Extract text using primary engine with fallback.

        Args:
            image: Image as numpy array
            use_fallback: Whether to use fallback engines if primary fails

        Returns:
            OCRResult with best extraction
        """
        engines_to_try = [self.primary_engine]
        if use_fallback:
            engines_to_try.extend(self.fallback_engines)

        best_result = None
        errors = []

        for engine_name in engines_to_try:
            if engine_name not in self.engines:
                logger.warning(f"Engine {engine_name} not available, skipping")
                continue

            try:
                engine = self.engines[engine_name]
                result = engine.extract_text(image)

                logger.info(
                    f"{engine_name} extracted {len(result.text)} chars "
                    f"with confidence {result.confidence:.2f}"
                )

                # Check if result meets threshold
                if result.confidence >= self.confidence_threshold:
                    result.metadata["engine_used"] = engine_name
                    return result

                # Keep track of best result
                if best_result is None or result.confidence > best_result.confidence:
                    best_result = result
                    best_result.metadata["engine_used"] = engine_name

            except Exception as e:
                logger.error(f"Error with {engine_name}: {e}")
                errors.append({engine_name: str(e)})
                continue

        # Return best result even if below threshold
        if best_result:
            logger.warning(
                f"No result met confidence threshold {self.confidence_threshold}, "
                f"returning best: {best_result.confidence:.2f}"
            )
            best_result.metadata["below_threshold"] = True
            best_result.metadata["errors"] = errors
            return best_result

        # All engines failed
        logger.error("All OCR engines failed")
        return OCRResult(
            text="",
            confidence=0.0,
            metadata={
                "error": "All engines failed",
                "errors": errors,
            },
        )

    def extract_text_with_boxes(
        self,
        image: np.ndarray,
        engine_name: Optional[str] = None,
    ) -> OCRResult:
        """Extract text with bounding boxes.

        Args:
            image: Image as numpy array
            engine_name: Specific engine to use (uses primary if None)

        Returns:
            OCRResult with text and bounding boxes
        """
        engine_name = engine_name or self.primary_engine

        if engine_name not in self.engines:
            logger.error(f"Engine {engine_name} not available")
            return OCRResult(
                text="",
                confidence=0.0,
                metadata={"error": f"Engine {engine_name} not available"},
            )

        try:
            engine = self.engines[engine_name]
            result = engine.extract_text_with_boxes(image)
            result.metadata["engine_used"] = engine_name
            return result
        except Exception as e:
            logger.error(f"Error extracting with boxes using {engine_name}: {e}")
            return OCRResult(
                text="",
                confidence=0.0,
                metadata={"error": str(e), "engine": engine_name},
            )

    def ensemble_extract(
        self,
        image: np.ndarray,
        engines: Optional[List[str]] = None,
    ) -> OCRResult:
        """Extract text using multiple engines and combine results.

        Args:
            image: Image as numpy array
            engines: List of engines to use (uses all if None)

        Returns:
            Combined OCRResult
        """
        if engines is None:
            engines = list(self.engines.keys())

        results = []
        for engine_name in engines:
            if engine_name not in self.engines:
                continue

            try:
                engine = self.engines[engine_name]
                result = engine.extract_text(image)
                results.append((engine_name, result))
            except Exception as e:
                logger.error(f"Error with {engine_name} in ensemble: {e}")
                continue

        if not results:
            return OCRResult(
                text="",
                confidence=0.0,
                metadata={"error": "All ensemble engines failed"},
            )

        # Weighted voting based on confidence
        # For simplicity, we'll take the result with highest confidence
        best_engine, best_result = max(results, key=lambda x: x[1].confidence)

        best_result.metadata["ensemble_engines"] = [name for name, _ in results]
        best_result.metadata["best_engine"] = best_engine
        best_result.metadata["all_results"] = [
            {"engine": name, "confidence": res.confidence, "text_length": len(res.text)}
            for name, res in results
        ]

        return best_result

    def get_available_engines(self) -> List[str]:
        """Get list of available engines.

        Returns:
            List of engine names
        """
        return list(self.engines.keys())

    def set_confidence_threshold(self, threshold: float) -> None:
        """Set confidence threshold.

        Args:
            threshold: New confidence threshold (0-1)
        """
        self.confidence_threshold = max(0.0, min(1.0, threshold))
        logger.info(f"Confidence threshold set to {self.confidence_threshold}")
