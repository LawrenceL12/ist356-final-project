"""errors.py — a small exception hierarchy with readable failure messages.

A pipeline fails in three different places (network, name resolution, data
validation). Distinct exception types let the CLI say exactly which one broke
instead of dumping a bare KeyError three steps away from the real cause.
"""

from __future__ import annotations


class AircastError(Exception):
    """Base class for every error this project raises on purpose."""


class ExtractionError(AircastError):
    """An API call failed, returned an error payload, or no cache was available."""


class PlaceResolutionError(AircastError):
    """A geocoder result is ambiguous and no human decision is on file."""


class ValidationError(AircastError):
    """A transformed table violates a grain, range, or completeness check."""
