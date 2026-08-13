from __future__ import annotations

from typing import Any

__all__ = ["test", "trade", "train"]


def __getattr__(name: str) -> Any:
    """Load the heavyweight training entry points only when requested.

    Data-processing utilities should remain importable without installing the
    reinforcement-learning environments used by training and trading.
    """
    if name == "test":
        from finrl.test import test

        return test
    if name == "trade":
        from finrl.trade import trade

        return trade
    if name == "train":
        from finrl.train import train

        return train
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
