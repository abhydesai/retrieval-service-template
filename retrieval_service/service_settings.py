"""The settings file: a TOML file read into the settings of the guards and the tagger."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from retrieval_service.read_numbers import prepare_unit_words
from retrieval_service.retrieval_service import GuardSettings
from retrieval_service.retrieval_types import GuardSetting


class _Table(BaseModel):
    """One table of the file. A key it does not know is refused, so a typo is seen."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class _Guards(_Table):
    number_guard: GuardSetting
    name_guard: GuardSetting
    unit_tolerance: float = Field(ge=0, lt=1)


class NameTaggerSettings(_Table):
    """What the name tagger is asked to find, and how sure it must be of a name."""

    labels: list[str]
    threshold: float = Field(ge=0, le=1)


class _Units(_Table):
    words: list[str]
    aliases: dict[str, str] = {}


class _SettingsFile(_Table):
    guards: _Guards
    name_tagger: NameTaggerSettings
    units: _Units


@dataclass(frozen=True)
class ServiceSettings:
    """The settings of the service, as its parts take them."""

    guards: GuardSettings
    name_tagger: NameTaggerSettings


def read_settings(path: Path) -> ServiceSettings:
    """Read the settings file.

    A file that cannot be read raises the error of what refused it: the file system,
    the TOML reader, pydantic for a value, or the units library for a unit word. Each
    names the file, the key or the word, and the service does not start.
    """
    file = _SettingsFile.model_validate(tomllib.loads(path.read_text()))
    guards = GuardSettings(
        file.guards.number_guard,
        file.guards.name_guard,
        file.guards.unit_tolerance,
        prepare_unit_words(file.units.words, file.units.aliases),
    )
    return ServiceSettings(guards, file.name_tagger)
