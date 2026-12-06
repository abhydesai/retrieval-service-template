"""The settings file: a TOML file read into the settings of the guards and the tagger."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from retrieval_service.read_numbers import prepare_unit_words
from retrieval_service.retrieval_service import GuardSettings
from retrieval_service.retrieval_types import GuardSetting


class _Table(BaseModel):
    """One table of the file. A key it does not know is refused, so a typo is seen, and
    a value of another kind is not converted: `true` is not a tolerance of 1."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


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

    @model_validator(mode="after")
    def _every_alias_is_of_a_listed_word(self) -> "_Units":
        unlisted = sorted(set(self.aliases) - set(self.words))
        if unlisted:
            raise ValueError(f"an alias is given for a word not in `words`: {unlisted}")
        return self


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
    the TOML reader, pydantic for a value, or the units library for a unit word. The
    service does not start. The errors are not given one form: the TOML reader's, for
    one, gives the line of a mistake and not the file's path.
    """
    # Read as bytes: TOML is UTF-8, whatever the machine's own encoding is.
    with path.open("rb") as toml:
        file = _SettingsFile.model_validate(tomllib.load(toml))
    guards = GuardSettings(
        file.guards.number_guard,
        file.guards.name_guard,
        file.guards.unit_tolerance,
        prepare_unit_words(file.units.words, file.units.aliases),
    )
    return ServiceSettings(guards, file.name_tagger)
