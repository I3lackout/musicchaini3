"""Presentation layer — view models and themes over raw Soul API (never reducer/state)."""

from musicchain.presentation.soul_view_model import build_soul_view_model
from musicchain.presentation.soul_style import present_soul, list_soul_themes

__all__ = [
    "build_soul_view_model",
    "present_soul",
    "list_soul_themes",
]
