"""Graphite and crimson visual tokens for the approved dashboard."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Palette:
    background: str = "#09090B"
    surface: str = "#121215"
    surface_alt: str = "#1C1C20"
    border: str = "#29292F"
    text: str = "#F5F5F7"
    muted: str = "#A0A0AA"
    accent: str = "#E21F36"
    accent_hover: str = "#B8192B"
    blue: str = "#71A5FF"
    green: str = "#48D18C"
    amber: str = "#EAB65D"

DARK = Palette()
