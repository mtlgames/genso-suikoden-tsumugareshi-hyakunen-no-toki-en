"""The repo's fixed paths: the original dump and the built image."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/Genso Suikoden - Tsumugareshi Hyakunen no Toki.iso"
BUILD = ROOT / "build/suikoden_tsumu_en.iso"
