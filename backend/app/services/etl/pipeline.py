"""ETL Pipeline for document processing."""

import os
import uuid
from typing import Dict, Optional
from datetime import datetime
import logging
import json
from pathlib import Path

from ..ocr.ocr_manager import OCRManager
from ..preprocessing.image_processor import ImageProcessor
from ..extraction.ner_extractor import NERExtractor
from ..extraction.table_extractor import TableExtractor
from ..validation.validator import DocumentValidator, DuplicateDetector, AnomalyDetector

logger = logging.getLogger(__name__)


class DocumentProcessingPipeline:
    """Complete ETL pipeline for document processing."""

    def __init__(self, config: Optional[Dict] = None):
        """Initialize processing pipeline.

        Args:
            config: Pipeline configuration
        """
        self.config = config or {}

        # Initialize components
        self.ocr_manager = OCRManager(
            primary_engine=self.config.get("ocr_engine", "easyocr"),
            fallback_engines=self.config.get("fallback_engines", ["tesseract"]),
            languages=self.config.get("languages", ["en"]),
        )

        self.image_processor = ImageProcessor()
        self.ner_extractor = NERExtractor()
        self.table_extractor = TableExtractor()
        self.validator = DocumentValidator()
        self.duplicate_detector = DuplicateDetector()
        self.anomaly_detector = AnomalyDetector()

        logger.info("Document processing pipeline initialized")

    def process_document(
        self,
        file_path: str,
        document_type: str = "invoice",
        preprocessing_enabled: bool = True,
    ) -> Dict:
        """Process a single document through the full pipeline.

        Args:
            file_path: Path to document file
            document_type: Type of document
            preprocessing_enabled: Whether to preprocess images

        Returns:
            Processing results
        """
        document_id = str(uuid.uuid4())
        start_time = datetime.utcnow()

        logger.info(f"Processing document {document_id}: {file_path}")

        try:
            result = {
                "document_id": document_id,
                "file_path": file_path,
                "document_type": document_type,
                "status": "processing",
                "started_at": start_time.isoformat(),
                "stages": {},
            }

            # Stage 1: Load and preprocess
            stage_result = self._stage_preprocessing(file_path, preprocessing_enabled)
            result["stages"]["preprocessing"] = stage_result

            if stage_result["status"] != "success":
                result["status"] = "failed"
                result["error"] = stage_result.get("error")
                return result

            # Stage 2: OCR
            stage_result = self._stage_ocr(stage_result["processed_image"])
            result["stages"]["ocr"] = stage_result

            if stage_result["status"] != "success":
                result["status"] = "failed"
                result["error"] = stage_result.get("error")
                return result

            ocr_text = stage_result["text"]
            ocr_confidence = stage_result["confidence"]

            # Stage 3: Table extraction (if applicable)
            stage_result = self._stage_table_extraction(file_path)
            result["stages"]["table_extraction"] = stage_result
            tables = stage_result.get("tables", [])

            # Stage 4: Data extraction
            stage_result = self._stage_data_extraction(
                ocr_text, document_type, tables
            )
            result["stages"]["data_extraction"] = stage_result

            if stage_result["status"] != "success":
                result["status"] = "failed"
                result["error"] = stage_result.get("error")
                return result

            extracted_data = stage_result["data"]

            # Stage 5: Validation
            stage_result = self._stage_validation(extracted_data, document_type)
            result["stages"]["validation"] = stage_result

            validation_result = stage_result["validation_result"]

            # Stage 6: Duplicate detection
            stage_result = self._stage_duplicate_detection(extracted_data, document_type)
            result["stages"]["duplicate_detection"] = stage_result

            # Stage 7: Anomaly detection
            stage_result = self._stage_anomaly_detection(extracted_data)
            result["stages"]["anomaly_detection"] = stage_result

            # Compile final result
            result["status"] = "completed"
            result["extracted_data"] = extracted_data
            result["validation"] = validation_result
            result["ocr_confidence"] = ocr_confidence
            result["requires_review"] = (
                not validation_result["is_valid"]
                or ocr_confidence < 0.7
                or stage_result.get("is_duplicate", False)
                or len(stage_result.get("anomalies", [])) > 0
            )

            # Calculate processing time
            end_time = datetime.utcnow()
            result["completed_at"] = end_time.isoformat()
            result["processing_time"] = (end_time - start_time).total_seconds()

            logger.info(
                f"Document {document_id} processed successfully in "
                f"{result['processing_time']:.2f}s"
            )

            return result

        except Exception as e:
            logger.error(f"Pipeline error for {document_id}: {e}", exc_info=True)
            return {
                "document_id": document_id,
                "status": "failed",
                "error": str(e),
                "error_type": type(e).__name__,
            }

    def _stage_preprocessing(
        self, file_path: str, enabled: bool
    ) -> Dict:
        """Preprocessing stage."""
        try:
            # Load image
            image = self.image_processor.load_image(file_path)

            if enabled:
                # Apply preprocessing pipeline
                processed = self.image_processor.preprocess_pipeline(
                    image,
                    deskew=True,
                    denoise=True,
                    enhance_contrast=True,
                    remove_shadows=False,
                    binarize=False,
                )
            else:
                processed = image

            return {
                "status": "success",
                "processed_image": processed,
                "original_shape": image.shape,
                "processed_shape": processed.shape,
            }

        except Exception as e:
            logger.error(f"Preprocessing failed: {e}")
            return {"status": "failed", "error": str(e)}

    def _stage_ocr(self, image) -> Dict:
        """OCR stage."""
        try:
            # Perform OCR
            result = self.ocr_manager.extract_text(image, use_fallback=True)

            return {
                "status": "success",
                "text": result.text,
                "confidence": result.confidence,
                "engine_used": result.metadata.get("engine_used"),
                "metadata": result.metadata,
            }

        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return {"status": "failed", "error": str(e)}

    def _stage_table_extraction(self, file_path: str) -> Dict:
        """Table extraction stage."""
        try:
            # Check if it's a PDF
            is_pdf = file_path.lower().endswith(".pdf")

            if is_pdf:
                tables = self.table_extractor.extract_tables(file_path)
            else:
                tables = []

            return {
                "status": "success",
                "tables": tables,
                "table_count": len(tables),
            }

        except Exception as e:
            logger.error(f"Table extraction failed: {e}")
            return {"status": "success", "tables": [], "warning": str(e)}

    def _stage_data_extraction(
        self, text: str, document_type: str, tables: list
    ) -> Dict:
        """Data extraction stage."""
        try:
            # Extract invoice fields
            extracted_data = self.ner_extractor.extract_invoice_fields(text)

            # Extract entities
            entities = self.ner_extractor.extract_entities(text)
            extracted_data["entities"] = entities

            # Extract line items
            line_items = self.ner_extractor.extract_line_items(text, tables)
            if line_items:
                extracted_data["line_items"] = line_items

            # Add document type
            extracted_data["document_type"] = document_type

            # Add confidence based on number of extracted fields
            total_possible_fields = 15  # Rough estimate
            extracted_fields = len([v for v in extracted_data.values() if v])
            confidence = min(extracted_fields / total_possible_fields, 1.0)
            extracted_data["extraction_confidence"] = confidence

            return {
                "status": "success",
                "data": extracted_data,
                "fields_extracted": extracted_fields,
            }

        except Exception as e:
            logger.error(f"Data extraction failed: {e}")
            return {"status": "failed", "error": str(e)}

    def _stage_validation(self, data: Dict, document_type: str) -> Dict:
        """Validation stage."""
        try:
            validation_result = self.validator.validate(data, document_type)

            return {
                "status": "success",
                "validation_result": validation_result.to_dict(),
                "is_valid": validation_result.is_valid,
                "error_count": len(validation_result.errors),
                "warning_count": len(validation_result.warnings),
            }

        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return {"status": "failed", "error": str(e)}

    def _stage_duplicate_detection(self, data: Dict, document_type: str) -> Dict:
        """Duplicate detection stage."""
        try:
            duplicate_result = self.duplicate_detector.check_duplicate(
                data, document_type
            )

            return {
                "status": "success",
                "is_duplicate": duplicate_result["is_duplicate"],
                "confidence": duplicate_result["confidence"],
                "similar_documents": duplicate_result["similar_documents"],
            }

        except Exception as e:
            logger.error(f"Duplicate detection failed: {e}")
            return {"status": "success", "is_duplicate": False, "warning": str(e)}

    def _stage_anomaly_detection(self, data: Dict) -> Dict:
        """Anomaly detection stage."""
        try:
            anomalies = self.anomaly_detector.detect_anomalies(data)

            return {
                "status": "success",
                "anomalies": anomalies,
                "anomaly_count": len(anomalies),
                "has_critical_anomalies": any(
                    a["severity"] == "high" for a in anomalies
                ),
            }

        except Exception as e:
            logger.error(f"Anomaly detection failed: {e}")
            return {"status": "success", "anomalies": [], "warning": str(e)}

    def process_batch(
        self, file_paths: list, document_type: str = "invoice"
    ) -> Dict:
        """Process multiple documents in batch.

        Args:
            file_paths: List of file paths
            document_type: Type of documents

        Returns:
            Batch processing results
        """
        batch_id = str(uuid.uuid4())
        start_time = datetime.utcnow()

        logger.info(f"Processing batch {batch_id} with {len(file_paths)} documents")

        results = []
        successful = 0
        failed = 0

        for file_path in file_paths:
            result = self.process_document(file_path, document_type)
            results.append(result)

            if result["status"] == "completed":
                successful += 1
            else:
                failed += 1

        end_time = datetime.utcnow()

        return {
            "batch_id": batch_id,
            "total_documents": len(file_paths),
            "successful": successful,
            "failed": failed,
            "results": results,
            "started_at": start_time.isoformat(),
            "completed_at": end_time.isoformat(),
            "processing_time": (end_time - start_time).total_seconds(),
        }

    def save_results(self, result: Dict, output_dir: str):
        """Save processing results to disk.

        Args:
            result: Processing result
            output_dir: Output directory
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            # Save JSON result
            json_path = output_path / f"{result['document_id']}.json"
            with open(json_path, "w") as f:
                json.dump(result, f, indent=2, default=str)

            logger.info(f"Results saved to {json_path}")

        except Exception as e:
            logger.error(f"Failed to save results: {e}")
