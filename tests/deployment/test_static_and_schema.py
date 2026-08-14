import json
from pathlib import Path


ROOT = Path(__file__).parents[2]
CONTRACT = ROOT / "contract" / "RubricProof.py"
SCHEMA = ROOT / "schemas" / "semantic-evaluation-v1.schema.json"


def test_contract_header_and_size():
    raw = CONTRACT.read_bytes()
    first_line = raw.splitlines()[0].decode("utf-8")
    assert first_line.startswith('# { "Depends": "py-genlayer:')
    assert "py-genlayer:test" not in raw.decode("utf-8")
    assert "py-genlayer:latest" not in raw.decode("utf-8")
    assert len(raw) < 52000


def test_semantic_schema_is_strict_and_matches_runtime_enums():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["additionalProperties"] is False
    item = schema["properties"]["criteria"]["items"]
    assert item["additionalProperties"] is False
    assert item["properties"]["status"]["enum"] == ["PASS", "FAIL", "UNRESOLVED"]
    assert item["properties"]["criterion_id"]["pattern"] == "^[a-z0-9][a-z0-9_-]{0,47}$"
