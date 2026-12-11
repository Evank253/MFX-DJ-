"""Validation outcome vocabulary and aggregation.

NOT_CHECKED is never reduced to VALID. NOT_APPLICABLE means a layer does not
apply to the record type and is ignored during aggregation.
"""
VALID = "VALID"
VALID_WITH_WARNINGS = "VALID_WITH_WARNINGS"
INVALID = "INVALID"
INCOMPATIBLE = "INCOMPATIBLE"
REQUIRES_MIGRATION = "REQUIRES_MIGRATION"
BLOCKED = "BLOCKED"
NOT_CHECKED = "NOT_CHECKED"
NOT_APPLICABLE = "NOT_APPLICABLE"

OUTCOMES = [VALID, VALID_WITH_WARNINGS, INVALID, INCOMPATIBLE, REQUIRES_MIGRATION, BLOCKED, NOT_CHECKED]

# Higher number wins when aggregating layers.
_PRIORITY = {
    VALID: 0,
    VALID_WITH_WARNINGS: 1,
    NOT_CHECKED: 2,
    BLOCKED: 3,
    REQUIRES_MIGRATION: 4,
    INCOMPATIBLE: 5,
    INVALID: 6,
}


def aggregate(statuses):
    """Return the most severe outcome among applicable layer statuses.

    NOT_APPLICABLE entries are ignored. An empty applicable set is NOT_CHECKED,
    never VALID (fail closed).
    """
    applicable = [s for s in statuses if s != NOT_APPLICABLE]
    if not applicable:
        return NOT_CHECKED
    return max(applicable, key=lambda s: _PRIORITY[s])


def is_pass(outcome):
    """True only for VALID or VALID_WITH_WARNINGS."""
    return outcome in (VALID, VALID_WITH_WARNINGS)
