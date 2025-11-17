"""Table extraction from documents."""

import cv2
import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
import logging
try:
    import camelot
except ImportError:
    camelot = None
try:
    import tabula
except ImportError:
    tabula = None
try:
    import pdfplumber
except ImportError:
    pdfplumber = None

logger = logging.getLogger(__name__)


class TableExtractor:
    """Extract tables from documents using multiple methods."""

    @staticmethod
    def extract_with_camelot(
        pdf_path: str, pages: str = "all", flavor: str = "lattice"
    ) -> List[Dict]:
        """Extract tables using Camelot (best for PDFs with clear borders).

        Args:
            pdf_path: Path to PDF file
            pages: Pages to process ('all' or '1,2,3')
            flavor: Extraction flavor ('lattice' or 'stream')

        Returns:
            List of extracted tables
        """
        if camelot is None:
            logger.error("Camelot not installed")
            return []

        try:
            tables = camelot.read_pdf(pdf_path, pages=pages, flavor=flavor)

            extracted = []
            for i, table in enumerate(tables):
                extracted.append(
                    {
                        "table_id": i,
                        "page": table.page,
                        "accuracy": table.accuracy,
                        "data": table.df.to_dict(orient="records"),
                        "rows": len(table.df),
                        "columns": len(table.df.columns),
                        "method": "camelot",
                        "flavor": flavor,
                    }
                )

            logger.info(f"Camelot extracted {len(extracted)} tables from {pdf_path}")
            return extracted

        except Exception as e:
            logger.error(f"Camelot extraction failed: {e}")
            return []

    @staticmethod
    def extract_with_tabula(pdf_path: str, pages: str = "all") -> List[Dict]:
        """Extract tables using Tabula (good for stream tables).

        Args:
            pdf_path: Path to PDF file
            pages: Pages to process ('all' or '1,2,3')

        Returns:
            List of extracted tables
        """
        if tabula is None:
            logger.error("Tabula not installed")
            return []

        try:
            tables = tabula.read_pdf(pdf_path, pages=pages, multiple_tables=True)

            extracted = []
            for i, df in enumerate(tables):
                if df is not None and not df.empty:
                    extracted.append(
                        {
                            "table_id": i,
                            "data": df.to_dict(orient="records"),
                            "rows": len(df),
                            "columns": len(df.columns),
                            "method": "tabula",
                        }
                    )

            logger.info(f"Tabula extracted {len(extracted)} tables from {pdf_path}")
            return extracted

        except Exception as e:
            logger.error(f"Tabula extraction failed: {e}")
            return []

    @staticmethod
    def extract_with_pdfplumber(pdf_path: str) -> List[Dict]:
        """Extract tables using pdfplumber.

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of extracted tables
        """
        if pdfplumber is None:
            logger.error("pdfplumber not installed")
            return []

        try:
            extracted = []

            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables()

                    for i, table in enumerate(tables):
                        if table:
                            # Convert to dataframe
                            df = pd.DataFrame(table[1:], columns=table[0])

                            extracted.append(
                                {
                                    "table_id": len(extracted),
                                    "page": page_num + 1,
                                    "data": df.to_dict(orient="records"),
                                    "rows": len(df),
                                    "columns": len(df.columns),
                                    "method": "pdfplumber",
                                }
                            )

            logger.info(f"pdfplumber extracted {len(extracted)} tables from {pdf_path}")
            return extracted

        except Exception as e:
            logger.error(f"pdfplumber extraction failed: {e}")
            return []

    @staticmethod
    def extract_from_image(image: np.ndarray) -> List[Dict]:
        """Extract tables from image using OpenCV.

        Args:
            image: Image as numpy array

        Returns:
            List of detected table regions
        """
        try:
            # Convert to grayscale
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            else:
                gray = image

            # Apply threshold
            _, thresh = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY_INV)

            # Detect horizontal lines
            horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
            horizontal_lines = cv2.morphologyEx(
                thresh, cv2.MORPH_OPEN, horizontal_kernel
            )

            # Detect vertical lines
            vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
            vertical_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel)

            # Combine lines
            table_structure = cv2.add(horizontal_lines, vertical_lines)

            # Find contours
            contours, _ = cv2.findContours(
                table_structure, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )

            tables = []
            for i, contour in enumerate(contours):
                area = cv2.contourArea(contour)
                if area > 5000:  # Filter small detections
                    x, y, w, h = cv2.boundingRect(contour)
                    tables.append(
                        {
                            "table_id": i,
                            "bbox": {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
                            "area": int(area),
                            "method": "opencv",
                        }
                    )

            logger.info(f"OpenCV detected {len(tables)} table regions")
            return tables

        except Exception as e:
            logger.error(f"OpenCV table detection failed: {e}")
            return []

    @staticmethod
    def extract_table_cells(
        image: np.ndarray, table_bbox: Dict
    ) -> Tuple[List[List], int, int]:
        """Extract individual cells from table region.

        Args:
            image: Image containing the table
            table_bbox: Bounding box of the table

        Returns:
            Tuple of (cell_grid, num_rows, num_cols)
        """
        try:
            x, y, w, h = (
                table_bbox["x"],
                table_bbox["y"],
                table_bbox["width"],
                table_bbox["height"],
            )

            # Crop to table region
            table_img = image[y : y + h, x : x + w]

            # Convert to grayscale
            if len(table_img.shape) == 3:
                gray = cv2.cvtColor(table_img, cv2.COLOR_RGB2GRAY)
            else:
                gray = table_img

            # Threshold
            _, thresh = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY_INV)

            # Detect lines
            horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
            horizontal = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel)

            vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
            vertical = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel)

            # Find contours
            h_contours, _ = cv2.findContours(
                horizontal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            v_contours, _ = cv2.findContours(
                vertical, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )

            # Extract horizontal and vertical line positions
            h_lines = sorted([cv2.boundingRect(c)[1] for c in h_contours])
            v_lines = sorted([cv2.boundingRect(c)[0] for c in v_contours])

            # Create cell grid
            cells = []
            for i in range(len(h_lines) - 1):
                row = []
                for j in range(len(v_lines) - 1):
                    cell_bbox = {
                        "x": x + v_lines[j],
                        "y": y + h_lines[i],
                        "width": v_lines[j + 1] - v_lines[j],
                        "height": h_lines[i + 1] - h_lines[i],
                    }
                    row.append(cell_bbox)
                cells.append(row)

            return cells, len(h_lines) - 1, len(v_lines) - 1

        except Exception as e:
            logger.error(f"Cell extraction failed: {e}")
            return [], 0, 0

    @staticmethod
    def extract_tables(
        file_path: str, method: Optional[str] = None, is_image: bool = False
    ) -> List[Dict]:
        """Extract tables using best available method.

        Args:
            file_path: Path to file (PDF or image)
            method: Specific method to use ('camelot', 'tabula', 'pdfplumber', 'opencv')
            is_image: Whether the file is an image

        Returns:
            List of extracted tables
        """
        if is_image:
            image = cv2.imread(file_path)
            return TableExtractor.extract_from_image(image)

        # Try different methods for PDFs
        if method:
            if method == "camelot":
                return TableExtractor.extract_with_camelot(file_path)
            elif method == "tabula":
                return TableExtractor.extract_with_tabula(file_path)
            elif method == "pdfplumber":
                return TableExtractor.extract_with_pdfplumber(file_path)

        # Try all methods and return best results
        results = []

        # Try Camelot first (best for structured tables)
        if camelot:
            camelot_results = TableExtractor.extract_with_camelot(file_path)
            results.extend(camelot_results)

        # Try pdfplumber
        if pdfplumber:
            pdfplumber_results = TableExtractor.extract_with_pdfplumber(file_path)
            results.extend(pdfplumber_results)

        # Try Tabula as fallback
        if not results and tabula:
            tabula_results = TableExtractor.extract_with_tabula(file_path)
            results.extend(tabula_results)

        return results
