"""subnet-doctor: a read-only diagnosis for a Bittensor subnet.

Reads a metagraph snapshot and a subnet's cost and weight-similarity surfaces, runs
a fixed set of checks that map to known failure modes, and prints what the numbers
mean and which hyperparameter addresses them. No wallet, no key, no write path.
"""

from .doctor import diagnose, resolve_checks
from .model import SCHEMA_VERSION, DoctorError, NoSnapshot
from .report import Report
from .sources import DEFAULT_ENDPOINT, FileSource, MetagraphedSource, build_source

__version__ = "0.1.0"

__all__ = [
    "SCHEMA_VERSION",
    "DoctorError",
    "NoSnapshot",
    "Report",
    "DEFAULT_ENDPOINT",
    "FileSource",
    "MetagraphedSource",
    "build_source",
    "diagnose",
    "resolve_checks",
    "__version__",
]
