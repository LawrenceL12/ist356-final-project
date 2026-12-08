"""aircast — IST356 final project data pipeline.

The public API is intentionally tiny (Assignment 02: design what a package
exposes and what stays internal). Everything else is an implementation detail:

    from aircast import run, verify
"""

from .pipeline import run
from .verify import verify

__all__ = ["run", "verify"]
