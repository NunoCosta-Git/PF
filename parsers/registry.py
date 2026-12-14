import base64
from datetime import datetime
from pathlib import Path

from Registry import Registry


class RegistryHiveError(ValueError):
    """Raised when a Registry hive cannot be parsed."""


def _timestamp(value):
    if value is None:
        return None
    return value.isoformat()


def _normalize_value_data(value):
    if isinstance(value, bytes):
        return {
            "encoding": "base64",
            "data": base64.b64encode(value).decode("ascii"),
        }
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [_normalize_value_data(item) for item in value]
    if value is None or isinstance(value, (bool, float, int, str)):
        return value
    raise TypeError(f"Unsupported Registry value type: {type(value).__name__}")


def parse_registry_key(hive_path, key_path=""):
    """Read one Registry key, its direct values and subkeys without changing the hive."""
    source = Path(hive_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Registry hive is not a file: {source}")
    if not isinstance(key_path, str):
        raise TypeError("Registry key path must be a string.")

    relative_key_path = key_path.strip().replace("/", "\\").strip("\\")
    try:
        registry = Registry.Registry(str(source))
        key = registry.root() if not relative_key_path else registry.open(relative_key_path)
        subkeys = sorted(key.subkeys(), key=lambda item: item.name().casefold())
        values = sorted(key.values(), key=lambda item: item.name().casefold())
        return {
            "source_path": str(source),
            "hive_type": registry.hive_type().name,
            "key_path": key.path(),
            "last_written": _timestamp(key.timestamp()),
            "subkeys": [
                {
                    "name": subkey.name(),
                    "key_path": subkey.path(),
                    "last_written": _timestamp(subkey.timestamp()),
                }
                for subkey in subkeys
            ],
            "values": [
                {
                    "name": value.name(),
                    "type": value.value_type_str(),
                    "type_code": value.value_type(),
                    "data": _normalize_value_data(value.value()),
                }
                for value in values
            ],
        }
    except Registry.RegistryKeyNotFoundException as exc:
        raise KeyError(f"Registry key not found in hive: {relative_key_path}") from exc
    except Registry.RegistryParse.ParseException as exc:
        raise RegistryHiveError(f"Invalid or corrupt Registry hive: {source}") from exc
