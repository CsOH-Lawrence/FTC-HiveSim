"""统一的资源路径解析。"""
from __future__ import annotations

from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
ASSETS = PACKAGE_ROOT / "assets"


def assets_dir(*parts: str) -> Path:
    """返回 ``assets/`` 下的路径。"""
    return ASSETS.joinpath(*parts)


def field_dir(*parts: str) -> Path:
    return assets_dir("field", *parts)
