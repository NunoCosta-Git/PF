import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from parsers.registry import (
    RegistryHiveError,
    _normalize_value_data,
    parse_registry_key,
)


REGISTRY_HIVE = Path(__file__).parent / "fixtures" / "registry_issue22.hive"
REGISTRY_HIVE_SHA256 = (
    "8c07023d99090b354194b319264762a3107e2e5d0614f03368de64e8ca5db11e"
)


class RegistryParserTests(unittest.TestCase):
    def test_reads_known_system_hive_value_with_key_provenance(self):
        source_hash_before = hashlib.sha256(REGISTRY_HIVE.read_bytes()).hexdigest()
        self.assertEqual(source_hash_before, REGISTRY_HIVE_SHA256)

        result = parse_registry_key(REGISTRY_HIVE)

        values_by_name = {value["name"]: value for value in result["values"]}
        self.assertEqual(result["key_path"], "TimeZoneInformation")
        self.assertEqual(result["hive_type"], "UNKNOWN")
        self.assertIsNotNone(datetime.fromisoformat(result["last_written"]))
        self.assertEqual(
            values_by_name["TimeZoneKeyName"],
            {
                "name": "TimeZoneKeyName",
                "type": "RegSZ",
                "type_code": 1,
                "data": "W. Europe Standard Time",
            },
        )
        self.assertEqual(
            result["source_path"], str(REGISTRY_HIVE.resolve())
        )
        json.dumps(result)
        self.assertEqual(
            hashlib.sha256(REGISTRY_HIVE.read_bytes()).hexdigest(),
            source_hash_before,
        )

    def test_missing_registry_key_is_reported(self):
        with self.assertRaisesRegex(KeyError, "Registry key not found"):
            parse_registry_key(REGISTRY_HIVE, "Missing\\Key")

    def test_invalid_hive_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            invalid_hive = Path(temporary_directory) / "invalid.hive"
            invalid_hive.write_bytes(b"not a Registry hive")

            with self.assertRaisesRegex(RegistryHiveError, "Invalid or corrupt"):
                parse_registry_key(invalid_hive)

    def test_binary_and_nested_registry_values_are_json_safe(self):
        self.assertEqual(
            _normalize_value_data([b"\x00\xff", "value"]),
            [{"encoding": "base64", "data": "AP8="}, "value"],
        )


if __name__ == "__main__":
    unittest.main()
