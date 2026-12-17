"""The settings file: what it gives the guards and the tagger, and what it refuses."""

from pathlib import Path

import pydantic
import pytest

from retrieval_service.service_settings import read_settings

EXAMPLE_SETTINGS = Path(__file__).parent.parent / "retrieval.example.toml"

SMALL_SETTINGS = """
[guards]
number_guard = "rank_first"
name_guard = "off"
unit_tolerance = 0.02

[name_tagger]
labels = ["brand", "maker"]
threshold = 0.4

[units]
words = ["inch", "Zoll"]

[units.aliases]
Zoll = "inch"
"""


def settings_file(folder: Path, text: str) -> Path:
    path = folder / "retrieval.toml"
    path.write_text(text)
    return path


def test_the_settings_file_fills_the_guards_and_the_name_tagger(tmp_path: Path) -> None:
    settings = read_settings(settings_file(tmp_path, SMALL_SETTINGS))

    assert settings.guards.number_guard == "rank_first"
    assert settings.guards.name_guard == "off"
    assert settings.guards.unit_tolerance == 0.02
    # A unit word is held in lower case. The units library cannot read "Zoll", so
    # its kind and size come from its alias.
    assert set(settings.guards.unit_words) == {"inch", "zoll"}
    assert settings.guards.unit_words["zoll"] == settings.guards.unit_words["inch"]
    assert settings.name_tagger.labels == ["brand", "maker"]
    assert settings.name_tagger.threshold == 0.4


def test_the_example_settings_file_is_read_without_error() -> None:
    settings = read_settings(EXAMPLE_SETTINGS)

    assert settings.guards.number_guard == "off"
    assert settings.guards.name_guard == "off"
    assert settings.guards.unit_words['"'] == settings.guards.unit_words["inch"]


@pytest.mark.parametrize(
    ("written", "changed"),
    [
        ('number_guard = "rank_first"', 'number_guard = "rank_last"'),
        ("unit_tolerance = 0.02", "unit_tolerance = -0.02"),
        ('name_guard = "off"', 'name_guard = "off"\nnumber_gaurd = "off"'),
        ("threshold = 0.4", ""),
        ("threshold = 0.4", "threshold = true"),
        ('Zoll = "inch"', 'Zol = "inch"'),
    ],
)
def test_a_settings_file_with_a_wrong_value_an_unknown_key_or_a_missing_key_is_refused(
    tmp_path: Path, written: str, changed: str
) -> None:
    assert written in SMALL_SETTINGS
    path = settings_file(tmp_path, SMALL_SETTINGS.replace(written, changed))

    with pytest.raises(pydantic.ValidationError):
        read_settings(path)


def test_a_settings_file_may_leave_out_the_aliases(tmp_path: Path) -> None:
    without_aliases = SMALL_SETTINGS.replace('"Zoll"]', '"cm"]').split("[units.aliases]")[
        0
    ]

    settings = read_settings(settings_file(tmp_path, without_aliases))

    assert set(settings.guards.unit_words) == {"inch", "cm"}
