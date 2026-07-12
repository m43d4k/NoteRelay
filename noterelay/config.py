from __future__ import annotations

import re
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.toml"


class ConfigError(ValueError):
    """Raised when config.toml is missing or invalid."""


class PortSelectionError(ValueError):
    """Raised when configured selectors do not resolve to exactly one port."""


@dataclass(frozen=True, slots=True)
class Selector:
    kind: str
    value: str

    def matches(self, port_name: str) -> bool:
        candidate = _normalize(port_name)
        if self.kind == "name":
            return _normalize(self.value) in candidate
        try:
            return re.search(unicodedata.normalize("NFKC", self.value), candidate, re.IGNORECASE) is not None
        except re.error as exc:
            raise ConfigError(f"invalid regex for selector: {exc}") from exc


@dataclass(frozen=True, slots=True)
class MidiConfig:
    channel: int
    device: Selector
    port: Selector


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def _require_table(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{path} must be a table")
    return value


def _reject_unknown(table: dict[str, Any], allowed: set[str], path: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise ConfigError(f"unknown key: {path}.{unknown[0]}")


def _parse_selector(value: Any, path: str) -> Selector:
    table = _require_table(value, path)
    _reject_unknown(table, {"name", "regex"}, path)
    present = [key for key in ("name", "regex") if key in table]
    if len(present) != 1:
        raise ConfigError(f"{path} must contain exactly one of name or regex")

    kind = present[0]
    selector_value = table[kind]
    if not isinstance(selector_value, str) or not selector_value:
        raise ConfigError(f"{path}.{kind} must be a non-empty string")
    if kind == "regex":
        try:
            re.compile(unicodedata.normalize("NFKC", selector_value), re.IGNORECASE)
        except re.error as exc:
            raise ConfigError(f"invalid regex in {path}.regex: {exc}") from exc
    return Selector(kind, selector_value)


def load_config(path: Path = CONFIG_PATH) -> MidiConfig:
    try:
        with path.open("rb") as file:
            raw = tomllib.load(file)
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"cannot read config file: {exc}") from exc

    _reject_unknown(raw, {"midi"}, "config")
    midi = _require_table(raw.get("midi"), "midi")
    _reject_unknown(midi, {"channel", "device", "port"}, "midi")

    channel = midi.get("channel")
    if isinstance(channel, bool) or not isinstance(channel, int) or not 1 <= channel <= 16:
        raise ConfigError("midi.channel must be an integer from 1 to 16")

    return MidiConfig(
        channel=channel,
        device=_parse_selector(midi.get("device"), "midi.device"),
        port=_parse_selector(midi.get("port"), "midi.port"),
    )


def select_port(config: MidiConfig, ports: list[str]) -> str:
    matches = [port for port in ports if config.device.matches(port)]
    matches = [port for port in matches if config.port.matches(port)]
    if not matches:
        raise PortSelectionError("no MIDI output port matches the configured selectors")
    if len(matches) > 1:
        joined = ", ".join(matches)
        raise PortSelectionError(f"multiple MIDI output ports match: {joined}")
    return matches[0]

