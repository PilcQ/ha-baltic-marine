"""Data source clients for Baltic Marine.

Each country/data source lives in its own module so that new providers
(e.g. Sweden, Estonia, Germany) can be added without touching the rest.
"""

from .digitraffic import (
    DigitrafficAisClient,
    DigitrafficConnectionError,
    DigitrafficError,
)

__all__ = [
    "DigitrafficAisClient",
    "DigitrafficConnectionError",
    "DigitrafficError",
]
