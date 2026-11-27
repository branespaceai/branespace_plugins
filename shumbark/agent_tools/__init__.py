"""Shumbark Studio 3D's Agent tools: read-only and local, each a typed capability with its own contract."""

from __future__ import annotations

from .contract import register as register_contract
from .scene import handle


def register(context) -> None:
    register_contract(context, handle)
