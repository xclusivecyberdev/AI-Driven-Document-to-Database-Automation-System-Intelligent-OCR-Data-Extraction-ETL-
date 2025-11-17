"""Image preprocessing for OCR optimization."""

import cv2
import numpy as np
from PIL import Image
from typing import Tuple, Optional
import logging
from skimage import filters, morphology
from skimage.transform import rotate
from skimage.color import rgb2gray

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Image preprocessing and enhancement for better OCR results."""

    @staticmethod
    def load_image(image_path: str) -> np.ndarray:
        """Load image from file.

        Args:
            image_path: Path to image file

        Returns:
            Image as numpy array
        """
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not load image: {image_path}")
        return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    @staticmethod
    def to_grayscale(image: np.ndarray) -> np.ndarray:
        """Convert image to grayscale.

        Args:
            image: Input image

        Returns:
            Grayscale image
        """
        if len(image.shape) == 3:
            return cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        return image

    @staticmethod
    def denoise(image: np.ndarray, method: str = "bilateral") -> np.ndarray:
        """Remove noise from image.

        Args:
            image: Input image
            method: Denoising method ('bilateral', 'gaussian', 'median', 'nlm')

        Returns:
            Denoised image
        """
        if method == "bilateral":
            # Bilateral filter preserves edges while removing noise
            return cv2.bilateralFilter(image, 9, 75, 75)

        elif method == "gaussian":
            return cv2.GaussianBlur(image, (5, 5), 0)

        elif method == "median":
            return cv2.medianBlur(image, 5)

        elif method == "nlm":
            # Non-local means denoising (slower but better quality)
            if len(image.shape) == 3:
                return cv2.fastNlMeansDenoisingColored(image, None, 10, 10, 7, 21)
            else:
                return cv2.fastNlMeansDenoising(image, None, 10, 7, 21)

        return image

    @staticmethod
    def enhance_contrast(image: np.ndarray, method: str = "clahe") -> np.ndarray:
        """Enhance image contrast.

        Args:
            image: Input image
            method: Enhancement method ('clahe', 'histogram', 'adaptive')

        Returns:
            Contrast-enhanced image
        """
        gray = ImageProcessor.to_grayscale(image)

        if method == "clahe":
            # Contrast Limited Adaptive Histogram Equalization
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)

        elif method == "histogram":
            # Standard histogram equalization
            enhanced = cv2.equalizeHist(gray)

        elif method == "adaptive":
            # Adaptive thresholding
            enhanced = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
            )

        else:
            enhanced = gray

        # Convert back to color if input was color
        if len(image.shape) == 3:
            return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)

        return enhanced

    @staticmethod
    def deskew(image: np.ndarray) -> Tuple[np.ndarray, float]:
        """Detect and correct skew in document image.

        Args:
            image: Input image

        Returns:
            Tuple of (deskewed image, rotation angle)
        """
        # Convert to grayscale
        gray = ImageProcessor.to_grayscale(image)

        # Apply threshold
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

        # Find all white pixels
        coords = np.column_stack(np.where(thresh > 0))

        # Calculate minimum area bounding box
        if len(coords) == 0:
            return image, 0.0

        angle = cv2.minAreaRect(coords)[-1]

        # Correct angle
        if angle < -45:
            angle = 90 + angle
        elif angle > 45:
            angle = angle - 90

        # Rotate image
        if abs(angle) > 0.5:  # Only rotate if angle is significant
            (h, w) = image.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated = cv2.warpAffine(
                image,
                M,
                (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )
            logger.info(f"Image deskewed by {angle:.2f} degrees")
            return rotated, angle

        return image, 0.0

    @staticmethod
    def remove_borders(image: np.ndarray, threshold: int = 10) -> np.ndarray:
        """Remove black borders from scanned documents.

        Args:
            image: Input image
            threshold: Threshold for border detection

        Returns:
            Image with borders removed
        """
        gray = ImageProcessor.to_grayscale(image)

        # Find contours
        _, thresh = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(
            thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        if not contours:
            return image

        # Find the largest contour (document)
        largest_contour = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest_contour)

        # Crop to contour bounds
        return image[y : y + h, x : x + w]

    @staticmethod
    def binarize(image: np.ndarray, method: str = "otsu") -> np.ndarray:
        """Convert image to binary (black and white).

        Args:
            image: Input image
            method: Binarization method ('otsu', 'adaptive', 'sauvola')

        Returns:
            Binary image
        """
        gray = ImageProcessor.to_grayscale(image)

        if method == "otsu":
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        elif method == "adaptive":
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
            )

        elif method == "sauvola":
            # Sauvola's method (good for varying illumination)
            try:
                threshold = filters.threshold_sauvola(gray, window_size=25)
                binary = (gray > threshold).astype(np.uint8) * 255
            except Exception as e:
                logger.warning(f"Sauvola failed, using Otsu: {e}")
                _, binary = cv2.threshold(
                    gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
                )

        else:
            binary = gray

        return binary

    @staticmethod
    def remove_shadows(image: np.ndarray) -> np.ndarray:
        """Remove shadows from document images.

        Args:
            image: Input image

        Returns:
            Image with shadows removed
        """
        gray = ImageProcessor.to_grayscale(image)

        # Dilate to get background
        dilated = cv2.dilate(gray, np.ones((7, 7), np.uint8))

        # Median blur the dilated image
        bg = cv2.medianBlur(dilated, 21)

        # Calculate difference
        diff = 255 - cv2.absdiff(gray, bg)

        # Normalize
        normalized = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)

        return normalized

    @staticmethod
    def sharpen(image: np.ndarray) -> np.ndarray:
        """Sharpen image to improve OCR accuracy.

        Args:
            image: Input image

        Returns:
            Sharpened image
        """
        kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
        return cv2.filter2D(image, -1, kernel)

    @staticmethod
    def resize_for_ocr(
        image: np.ndarray, target_height: int = 1800, maintain_aspect: bool = True
    ) -> np.ndarray:
        """Resize image to optimal size for OCR.

        Args:
            image: Input image
            target_height: Target height in pixels
            maintain_aspect: Whether to maintain aspect ratio

        Returns:
            Resized image
        """
        h, w = image.shape[:2]

        if h < target_height:
            # Image is too small, upscale
            if maintain_aspect:
                scale = target_height / h
                new_w = int(w * scale)
                new_h = target_height
            else:
                new_w = int(w * (target_height / h))
                new_h = target_height

            resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
            logger.info(f"Image upscaled from {w}x{h} to {new_w}x{new_h}")
            return resized

        elif h > target_height * 2:
            # Image is too large, downscale
            if maintain_aspect:
                scale = target_height / h
                new_w = int(w * scale)
                new_h = target_height
            else:
                new_w = int(w * (target_height / h))
                new_h = target_height

            resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
            logger.info(f"Image downscaled from {w}x{h} to {new_w}x{new_h}")
            return resized

        return image

    @staticmethod
    def preprocess_pipeline(
        image: np.ndarray,
        deskew: bool = True,
        denoise: bool = True,
        enhance_contrast: bool = True,
        remove_borders: bool = False,
        binarize: bool = False,
        remove_shadows: bool = False,
        sharpen: bool = False,
    ) -> np.ndarray:
        """Apply full preprocessing pipeline.

        Args:
            image: Input image
            deskew: Whether to deskew
            denoise: Whether to denoise
            enhance_contrast: Whether to enhance contrast
            remove_borders: Whether to remove borders
            binarize: Whether to binarize
            remove_shadows: Whether to remove shadows
            sharpen: Whether to sharpen

        Returns:
            Processed image
        """
        processed = image.copy()

        if remove_borders:
            processed = ImageProcessor.remove_borders(processed)

        if deskew:
            processed, angle = ImageProcessor.deskew(processed)

        if remove_shadows:
            processed = ImageProcessor.remove_shadows(processed)

        if denoise:
            processed = ImageProcessor.denoise(processed, method="bilateral")

        if enhance_contrast:
            processed = ImageProcessor.enhance_contrast(processed, method="clahe")

        if sharpen:
            processed = ImageProcessor.sharpen(processed)

        if binarize:
            processed = ImageProcessor.binarize(processed, method="otsu")

        processed = ImageProcessor.resize_for_ocr(processed)

        return processed
