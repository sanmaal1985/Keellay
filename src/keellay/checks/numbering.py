"""The form of a project's numbers: the prefix of a kind, the separator and at least four digits (`C0007`, `IDEA-0004`).

The prefixes and the separator are the project's setting under `[numbers]` (`keellay paths`); every check that reads
or names a number takes its form from here, so a project with its own prefixes gets the same findings as one on the
defaults.
"""

import re
from dataclasses import dataclass

from keellay.paths import Project

# The digits of a number: four, zero-padded, or more without a leading zero (`0012`, `10000`, not `00012`), so that
# one number has one spelling.
DIGITS = r"(?:\d{4}|[1-9]\d{4,})"
TOPIC = r"[a-z0-9]+(?:-[a-z0-9]+)*"
# Letters in any script, as a prefix is: not digits, not `_`.
_LETTERS = r"[^\W\d_]*"
# Letters and digits are told apart in any script, so `提案0004` is a number as `C0007` is.
_NOT_AFTER_LETTER_OR_DIGIT = r"(?<![^\W_])"


@dataclass(frozen=True)
class Numbering:
    prefixes: dict[str, str]
    separator: str

    @classmethod
    def of(cls, project: Project) -> "Numbering":
        return cls(project.numbers.prefixes, project.numbers.separator)

    def pattern(self, kind: str) -> str:
        """A regular expression for a number of the kind."""
        return re.escape(self.prefixes[kind]) + re.escape(self.separator) + DIGITS

    def is_number(self, kind: str, value: object) -> bool:
        return isinstance(value, str) and re.fullmatch(self.pattern(kind), value) is not None

    def is_change_id(self, value: object) -> bool:
        """A change ID: its number and topic, as its folder is named (`C0007-session-expiry`)."""
        return isinstance(value, str) and re.fullmatch(rf"{self.pattern('change')}-{TOPIC}", value) is not None

    def head(self, name: str) -> str | None:
        """The number at the start of a file or folder name, with whatever letters it was written (`I0004` and
        `0004` in `I0004-topic` and `0004-topic`; `IDEA-0004` with the separator `-`), so that a bare or wrongly
        prefixed name is reported with the form it should have instead of as a name without a number. None when the
        name does not start so."""
        separator = f"(?:{re.escape(self.separator)})?" if self.separator else ""
        match = re.match(rf"^({_LETTERS}{separator}\d{{4,}})(?:-|$)", name)
        return match.group(1) if match else None

    def example(self, kind: str, value: object = None) -> str:
        """The form a number should have, from what was written: with prefix `A`, `0012` and `C0004` give `A0012`
        and `A0004`, `00012` gives `A0012`; with nothing to go by, `A0007`."""
        written = (self.head(value) or value) if isinstance(value, str) else ""
        digits = re.search(r"\d+$", written)
        number = int(digits.group(0)) if digits else 7
        return f"{self.prefixes[kind]}{self.separator}{number:04d}"

    def change_number_in(self, text: str) -> int | None:
        """The number of the first change named in the text (`C0007` in `2026-04-15, C0007: ...`)."""
        match = re.search(
            rf"{_NOT_AFTER_LETTER_OR_DIGIT}{re.escape(self.prefixes['change'])}{re.escape(self.separator)}"
            rf"(\d{{4,}})(?!\d)",
            text,
        )
        return int(match.group(1)) if match else None

    def any_number(self) -> re.Pattern[str]:
        """A number of any kind standing on its own in a text."""
        kinds = "|".join(self.pattern(kind) for kind in self.prefixes)
        return re.compile(rf"{_NOT_AFTER_LETTER_OR_DIGIT}(?:{kinds})(?!\d)")

    def change_number(self, change_id: str) -> int | None:
        """The number of a change ID in the project's form (`C0007-topic` -> 7)."""
        match = re.match(rf"^{re.escape(self.prefixes['change'])}{re.escape(self.separator)}(\d{{4,}})-", change_id)
        return int(match.group(1)) if match else None
