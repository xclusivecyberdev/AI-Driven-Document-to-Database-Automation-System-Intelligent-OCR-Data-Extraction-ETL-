"""Transformer-based OCR engine using TrOCR."""

from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from PIL import Image
import numpy as np
from typing import List
import torch
from .base import BaseOCREngine, OCRResult


class TransformerOCREngine(BaseOCREngine):
    """Transformer-based OCR using TrOCR model."""

    def __init__(
        self,
        languages: List[str] = None,
        model_name: str = "microsoft/trocr-base-printed",
        device: str = None,
    ):
        """Initialize Transformer OCR engine.

        Args:
            languages: List of language codes
            model_name: HuggingFace model name
            device: Device to run on ('cpu', 'cuda', or None for auto)
        """
        super().__init__(languages)
        self.model_name = model_name

        # Set device
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        # Load model and processor
        self.processor = TrOCRProcessor.from_pretrained(model_name)
        self.model = VisionEncoderDecoderModel.from_pretrained(model_name)
        self.model.to(self.device)
        self.model.eval()

    @property
    def engine_name(self) -> str:
        """Return engine name."""
        return "transformer"

    def extract_text(self, image: np.ndarray) -> OCRResult:
        """Extract text using transformer model.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with extracted text
        """
        # Convert to PIL Image
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image).convert("RGB")

        # Preprocess image
        pixel_values = self.processor(image, return_tensors="pt").pixel_values
        pixel_values = pixel_values.to(self.device)

        # Generate text
        with torch.no_grad():
            generated_ids = self.model.generate(pixel_values)

        # Decode text
        generated_text = self.processor.batch_decode(
            generated_ids, skip_special_tokens=True
        )[0]

        # Note: TrOCR doesn't provide confidence scores directly
        # We can estimate it based on model probability if needed
        confidence = 0.8  # Default confidence

        return OCRResult(
            text=generated_text.strip(),
            confidence=confidence,
            metadata={
                "engine": self.engine_name,
                "model": self.model_name,
                "device": self.device,
            },
        )

    def extract_text_with_boxes(self, image: np.ndarray) -> OCRResult:
        """Extract text with bounding boxes.

        Note: TrOCR is a full-image model and doesn't provide boxes.
        This method will extract text without boxes.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with text (no boxes)
        """
        # TrOCR processes entire images, not regions
        # For box detection, we'd need to combine with a detection model
        result = self.extract_text(image)
        result.boxes = []
        return result

    def extract_text_batch(self, images: List[np.ndarray]) -> List[OCRResult]:
        """Extract text from multiple images in batch.

        Args:
            images: List of images as numpy arrays

        Returns:
            List of OCRResults
        """
        # Convert all images to PIL
        pil_images = []
        for img in images:
            if isinstance(img, np.ndarray):
                pil_images.append(Image.fromarray(img).convert("RGB"))
            else:
                pil_images.append(img)

        # Batch process
        pixel_values = self.processor(
            pil_images, return_tensors="pt", padding=True
        ).pixel_values
        pixel_values = pixel_values.to(self.device)

        # Generate text for batch
        with torch.no_grad():
            generated_ids = self.model.generate(pixel_values)

        # Decode all texts
        generated_texts = self.processor.batch_decode(
            generated_ids, skip_special_tokens=True
        )

        # Create results
        results = []
        for text in generated_texts:
            results.append(
                OCRResult(
                    text=text.strip(),
                    confidence=0.8,
                    metadata={
                        "engine": self.engine_name,
                        "model": self.model_name,
                        "device": self.device,
                    },
                )
            )

        return results


class TransformerOCRWithDetection(TransformerOCREngine):
    """Transformer OCR combined with text detection."""

    def __init__(
        self,
        languages: List[str] = None,
        model_name: str = "microsoft/trocr-base-printed",
        detector_engine=None,
        device: str = None,
    ):
        """Initialize with detection capability.

        Args:
            languages: List of language codes
            model_name: HuggingFace model name
            detector_engine: OCR engine for text detection (e.g., EasyOCR)
            device: Device to run on
        """
        super().__init__(languages, model_name, device)
        self.detector_engine = detector_engine

    def extract_text_with_boxes(self, image: np.ndarray) -> OCRResult:
        """Extract text with bounding boxes using detection + recognition.

        Args:
            image: Image as numpy array

        Returns:
            OCRResult with text and bounding boxes
        """
        if not self.detector_engine:
            return super().extract_text_with_boxes(image)

        # Use detector to get boxes
        detection_result = self.detector_engine.extract_text_with_boxes(image)

        # For each box, use transformer for recognition
        refined_boxes = []
        full_text = []

        for box in detection_result.boxes:
            bbox = box["bbox"]
            x, y, w, h = bbox["x"], bbox["y"], bbox["width"], bbox["height"]

            # Crop region
            region = image[y : y + h, x : x + w]

            # Recognize text with transformer
            if region.size > 0:
                result = self.extract_text(region)
                box["text"] = result.text
                box["confidence"] = result.confidence
                refined_boxes.append(box)
                full_text.append(result.text)

        # Calculate average confidence
        avg_confidence = (
            sum([box["confidence"] for box in refined_boxes]) / len(refined_boxes)
            if refined_boxes
            else 0.0
        )

        return OCRResult(
            text=" ".join(full_text),
            confidence=avg_confidence,
            boxes=refined_boxes,
            metadata={
                "engine": "transformer_with_detection",
                "recognition_model": self.model_name,
                "detection_engine": self.detector_engine.engine_name,
                "device": self.device,
            },
        )
