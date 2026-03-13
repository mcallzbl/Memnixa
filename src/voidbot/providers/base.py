"""Provider abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from voidbot.models import LLMResponse


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """Provider preset metadata."""

    name: str
    label: str
    default_base_url: str
    default_model: str


class LLMProvider(ABC):
    """Normalized provider interface."""

    @abstractmethod
    def chat(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> LLMResponse:
        """Execute one chat completion call."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Resolved model identifier."""
