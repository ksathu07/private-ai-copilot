"""Pluggable OCR engine architecture."""

import logging
from dataclasses import dataclass
from typing import Optional
from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class OCRResult:
    """OCR processing result."""
    text: str
    confidence: float
    boxes: list[list[list[int]]] | None = None
    lines: list[dict] | None = None


class OCREngine:
    """Pluggable OCR engine with multiple backends."""

    def __init__(self, engine: str = "paddleocr", language: str = "en"):
        self.engine_name = engine
        self.language = language
        self._engine = None
        self._init_engine()

    def _init_engine(self) -> None:
        """Initialize the selected OCR engine."""
        if self.engine_name == "paddleocr":
            self._init_paddleocr()
        elif self.engine_name == "tesseract":
            self._init_tesseract()
        else:
            logger.warning("Unknown OCR engine: %s, falling back to paddleocr", self.engine_name)
            self._init_paddleocr()

    def _init_paddleocr(self) -> None:
        """Initialize PaddleOCR."""
        try:
            from paddleocr import PaddleOCR
            self._engine = PaddleOCR(
                use_angle_cls=True,
                lang=self.language,
                show_log=False,
                use_gpu=False,  # Default to CPU
            )
            logger.info("PaddleOCR initialized (lang=%s)", self.language)
        except ImportError:
            logger.warning("PaddleOCR not available")
            self._engine = None
        except Exception as e:
            logger.error("Failed to initialize PaddleOCR: %s", e)
            self._engine = None

    def _init_tesseract(self) -> None:
        """Initialize Tesseract fallback."""
        try:
            import pytesseract
            self._engine = pytesseract
            logger.info("Tesseract OCR initialized")
        except ImportError:
            logger.warning("Tesseract (pytesseract) not available")
            self._engine = None

    def process_image(self, image: Image.Image) -> OCRResult:
        """Process an image and extract text."""
        if self._engine is None:
            return OCRResult(text="", confidence=0.0)

        if self.engine_name == "paddleocr" and hasattr(self._engine, 'ocr'):
            return self._process_paddle(image)
        elif self.engine_name == "tesseract" and self._engine:
            return self._process_tesseract(image)
        else:
            return OCRResult(text="", confidence=0.0)

    def _process_paddle(self, image: Image.Image) -> OCRResult:
        """Process with PaddleOCR."""
        try:
            import numpy as np
            img_array = np.array(image)
            result = self._engine.ocr(img_array, cls=True)

            if not result or not result[0]:
                return OCRResult(text="", confidence=0.0)

            texts = []
            total_conf = 0.0
            lines = []
            boxes = []

            for line in result[0]:
                box = line[0]
                text = line[1][0]
                conf = line[1][1]

                texts.append(text)
                total_conf += conf
                boxes.append(box)
                lines.append({
                    "text": text,
                    "confidence": conf,
                    "box": box,
                })

            full_text = "\n".join(texts)
            avg_conf = total_conf / len(texts) if texts else 0.0

            return OCRResult(
                text=full_text,
                confidence=avg_conf,
                boxes=boxes,
                lines=lines,
            )
        except Exception as e:
            logger.error("PaddleOCR processing failed: %s", e)
            return OCRResult(text="", confidence=0.0)

    def _process_tesseract(self, image: Image.Image) -> OCRResult:
        """Process with Tesseract."""
        try:
            data = self._engine.image_to_data(image, output_type=self._engine.Output.DICT)
            texts = []
            total_conf = 0.0
            count = 0

            for i, text in enumerate(data["text"]):
                if text.strip():
                    conf = float(data["conf"][i])
                    if conf > 0:
                        texts.append(text)
                        total_conf += conf
                        count += 1

            full_text = " ".join(texts)
            avg_conf = total_conf / count if count > 0 else 0.0

            return OCRResult(
                text=full_text,
                confidence=avg_conf / 100.0,  # Normalize to 0-1
            )
        except Exception as e:
            logger.error("Tesseract processing failed: %s", e)
            return OCRResult(text="", confidence=0.0)

    @property
    def is_available(self) -> bool:
        """Whether the OCR engine is available."""
        return self._engine is not None
