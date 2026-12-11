import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "fixtures"))

import pytest  # noqa: E402

from mfx.registry import SchemaRegistry  # noqa: E402
from mfx.validator import Validator  # noqa: E402


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def registry():
    return SchemaRegistry(ROOT)


@pytest.fixture(scope="session")
def validator(registry):
    return Validator(registry, content_root=ROOT / "fixtures" / "content")
