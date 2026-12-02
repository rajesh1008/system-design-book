"""Effect-recovery laboratory: a fenced ledger and an independent supplier simulator.

The supplier is imported unchanged by ``recovery_races``. Nothing here calls a
model or a network service. Both stores are SQLite files.
"""

__all__ = ["supplier", "ledger"]
