from pathlib import Path

import pytest

from noterelay.config import ConfigError, PortSelectionError, load_config, select_port


def write_config(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_load_name_selectors(tmp_path: Path) -> None:
    path = write_config(
        tmp_path / "config.toml",
        """
[midi]
channel = 16
[midi.device]
name = "iac_driver"
[midi.port]
name = "bus1"
""",
    )
    config = load_config(path)
    assert config.channel == 16
    assert select_port(config, ["IAC_Driver Bus1", "IAC_Driver Bus2"]) == "IAC_Driver Bus1"


def test_load_regex_selectors_with_unicode_normalization(tmp_path: Path) -> None:
    path = write_config(
        tmp_path / "config.toml",
        r"""
[midi]
channel = 1
[midi.device]
regex = "ＩＡＣ.*"
[midi.port]
regex = "Bus\\s*0?1"
""",
    )
    config = load_config(path)
    assert select_port(config, ["iac driver Bus 01"]) == "iac driver Bus 01"


@pytest.mark.parametrize(
    "body",
    [
        "[midi]\nchannel = 0\n[midi.device]\nname='x'\n[midi.port]\nname='y'",
        "[midi]\nchannel = 1\nunknown = 2\n[midi.device]\nname='x'\n[midi.port]\nname='y'",
        "[midi]\nchannel = 1\n[midi.device]\nname='x'\nregex='x'\n[midi.port]\nname='y'",
        "[midi]\nchannel = 1\n[midi.device]\nname='x'\n[midi.port]\nregex='['",
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, body: str) -> None:
    with pytest.raises(ConfigError):
        load_config(write_config(tmp_path / "config.toml", body))


def test_port_selection_requires_exactly_one_match(tmp_path: Path) -> None:
    config = load_config(
        write_config(
            tmp_path / "config.toml",
            "[midi]\nchannel=1\n[midi.device]\nname='iac'\n[midi.port]\nname='bus'",
        )
    )
    with pytest.raises(PortSelectionError):
        select_port(config, [])
    with pytest.raises(PortSelectionError):
        select_port(config, ["IAC Bus1", "IAC Bus2"])

