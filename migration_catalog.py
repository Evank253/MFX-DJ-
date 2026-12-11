"""Production migration catalog for MFX-DJ-SCHEMA-002.

Version 0.1.0 is the first schema version of every family, so no production migrations exist.
The validator therefore reports older versions as INCOMPATIBLE (no migration path). Synthetic
migrations used to exercise the framework are defined only in tests/.
"""
from .migrations import MigrationRegistry


def production_registry():
    return MigrationRegistry()
