"""Vision module powered by Moondream for visual understanding."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional, Union

from PIL import Image
from pydantic import BaseModel

from super_aios.config import VisionConfig

logger = logging.getLogger(__name__)


class VisionResult(BaseModel):
    """Result from a vision analysis."""

    description: str
    answers: dict[str, str] = {}
    source: str = ""


class MoondreamVision:
    """Vision module using the Moondream model for image understanding.

    Provides image captioning, visual question answering, and screen analysis.
    """

    def __init__(self, config: Optional[VisionConfig] = None) -> None:
        self._config = config or VisionConfig()
        self._model: Any = None
        self._tokenizer: Any = None
        self._loaded = False

    def _load_model(self) -> None:
        """Lazy-load the Moondream model and tokenizer."""
        if self._loaded:
            return

        from transformers import AutoModelForCausalLM, AutoTokenizer

        logger.info(
            "Loading Moondream model '%s' (revision=%s) on %s...",
            self._config.model_name,
            self._config.revision,
            self._config.device,
        )
        self._model = AutoModelForCausalLM.from_pretrained(
            self._config.model_name,
            trust_remote_code=True,
            revision=self._config.revision,
        )
        self._tokenizer = AutoTokenizer.from_pretrained(
            self._config.model_name,
            revision=self._config.revision,
        )
        if self._config.device != "cpu":
            self._model = self._model.to(self._config.device)

        self._loaded = True
        logger.info("Moondream model loaded successfully.")

    def describe(self, image: Union[str, Path, Image.Image]) -> str:
        """Generate a natural language description of an image.

        Args:
            image: Path to an image file or a PIL Image object.

        Returns:
            A text description of the image contents.
        """
        self._load_model()
        pil_image = self._resolve_image(image)
        enc_image = self._model.encode_image(pil_image)
        description: str = self._model.answer_question(
            enc_image, "Describe this image in detail.", self._tokenizer
        )
        return description

    def ask(self, image: Union[str, Path, Image.Image], question: str) -> str:
        """Answer a question about an image (Visual QA).

        Args:
            image: Path to an image file or a PIL Image object.
            question: The question to answer about the image.

        Returns:
            The model's answer to the question.
        """
        self._load_model()
        pil_image = self._resolve_image(image)
        enc_image = self._model.encode_image(pil_image)
        answer: str = self._model.answer_question(enc_image, question, self._tokenizer)
        return answer

    def analyze(
        self,
        image: Union[str, Path, Image.Image],
        questions: Optional[list[str]] = None,
    ) -> VisionResult:
        """Perform a comprehensive analysis of an image.

        Args:
            image: Path to an image file or a PIL Image object.
            questions: Optional list of questions to answer about the image.

        Returns:
            VisionResult with description and answers to any questions.
        """
        self._load_model()
        pil_image = self._resolve_image(image)
        enc_image = self._model.encode_image(pil_image)

        description: str = self._model.answer_question(
            enc_image, "Describe this image in detail.", self._tokenizer
        )

        answers: dict[str, str] = {}
        if questions:
            for q in questions:
                answer: str = self._model.answer_question(enc_image, q, self._tokenizer)
                answers[q] = answer

        source = ""
        if isinstance(image, (str, Path)):
            source = str(image)

        return VisionResult(
            description=description,
            answers=answers,
            source=source,
        )

    def analyze_screen(self, screenshot_path: Union[str, Path]) -> VisionResult:
        """Analyze a screenshot for OS-level understanding.

        Args:
            screenshot_path: Path to a screenshot file.

        Returns:
            VisionResult with screen analysis.
        """
        screen_questions = [
            "What application windows are visible?",
            "What is the user currently doing?",
            "Are there any error messages or notifications visible?",
        ]
        return self.analyze(screenshot_path, questions=screen_questions)

    @staticmethod
    def _resolve_image(image: Union[str, Path, Image.Image]) -> Image.Image:
        """Convert a file path to a PIL Image, or pass through if already an Image."""
        if isinstance(image, Image.Image):
            return image
        path = Path(image)
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {path}")
        return Image.open(path).convert("RGB")

    @property
    def is_loaded(self) -> bool:
        """Whether the model is currently loaded."""
        return self._loaded

    def unload(self) -> None:
        """Unload the model to free memory."""
        self._model = None
        self._tokenizer = None
        self._loaded = False
        logger.info("Moondream model unloaded.")
