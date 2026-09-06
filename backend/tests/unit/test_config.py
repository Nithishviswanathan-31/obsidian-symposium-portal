import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.unit


def test_unknown_environment_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="prod")


def test_wildcard_cors_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=["*"])
