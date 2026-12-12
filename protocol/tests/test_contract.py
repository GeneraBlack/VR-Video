import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1] / "v1"
SCHEMAS_DIR = ROOT / "schemas"
FIXTURES_DIR = ROOT / "fixtures"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def get_validator(schema_name: str) -> Draft202012Validator:
    schema = load_json(SCHEMAS_DIR / f"{schema_name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.mark.parametrize("schema_name", ["config", "catalog", "error"])
def test_schemas_are_valid_draft_2020_12(schema_name: str) -> None:
    validator = get_validator(schema_name)
    assert validator is not None


def test_valid_config_fixture_passes() -> None:
    validator = get_validator("config")
    validator.validate(load_json(FIXTURES_DIR / "config.valid.json"))


def test_forward_compatible_config_with_unknown_fields_passes() -> None:
    validator = get_validator("config")
    validator.validate(load_json(FIXTURES_DIR / "config.forward_compat.json"))


def test_valid_catalog_fixture_passes() -> None:
    validator = get_validator("catalog")
    validator.validate(load_json(FIXTURES_DIR / "catalog.valid.json"))


def test_valid_error_fixture_passes() -> None:
    validator = get_validator("error")
    validator.validate(load_json(FIXTURES_DIR / "error.valid.json"))


def test_config_rejects_wrong_protocol_version() -> None:
    validator = get_validator("config")
    payload = load_json(FIXTURES_DIR / "config.valid.json")
    payload["protocolVersion"] = 2
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_config_rejects_invalid_backend_name() -> None:
    validator = get_validator("config")
    payload = load_json(FIXTURES_DIR / "config.valid.json")
    payload["defaults"]["androidBackend"] = "vlc"
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_config_rejects_slot_count_above_256() -> None:
    validator = get_validator("config")
    payload = load_json(FIXTURES_DIR / "config.valid.json")
    payload["slotCount"] = 512
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_catalog_rejects_out_of_range_slot() -> None:
    validator = get_validator("catalog")
    payload = load_json(FIXTURES_DIR / "catalog.valid.json")
    payload["playlists"][0]["items"][0]["slot"] = 256
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_catalog_rejects_unknown_media_type() -> None:
    validator = get_validator("catalog")
    payload = load_json(FIXTURES_DIR / "catalog.valid.json")
    payload["playlists"][0]["items"][0]["mediaType"] = "hologram"
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_error_rejects_unknown_error_code() -> None:
    validator = get_validator("error")
    payload = load_json(FIXTURES_DIR / "error.valid.json")
    payload["error"]["code"] = "SOMETHING_RANDOM"
    with pytest.raises(ValidationError):
        validator.validate(payload)
