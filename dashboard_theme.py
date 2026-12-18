"""Visual design tokens for Windows 11 Optimizer Pro.

Keep the palette here so the dashboard can be reskinned without touching
optimization or registry logic.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Palette:
    background: str = "#090D16"
    surface: str = "#121A29"
    surface_alt: str = "#182235"
    border: str = "#283449"
    text: str = "#F2F6FC"
    muted: str = "#91A1B8"
    accent: str = "#F0445C"
    accent_hover: str = "#D63850"
    blue: str = "#61B4FF"
    green: str = "#39D0A0"
    amber: str = "#FFCA70"

DARK = Palette()
