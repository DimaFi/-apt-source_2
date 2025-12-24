#
# Copyright (C) 2025 Kirill Sharov <sheriffkorov@altlinux.org>
#
# This file is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA 02110-1301, USA.
#

import re
from typing import Optional
from dataclasses import dataclass

REPO_PATTERN = re.compile(
    r"^\s*"
    r"(rpm|rpm-dir|rpm-src|rpm-src-dir)"  # Type
    r"(\s+\[[A-Za-z0-9_-]+\])?"  # Sign (optional)
    r"\s+"
    r"(https?://|ftp://|rsync://|file:///)[^\s]+"  # URI
    r"\s+"
    r"([^\s]+)"  # Suite
    r"(\s+[^\s]+)+"  # Components (at least one)
    r"\s*"
)
"""
Regular expression for validating APT repository entries.

Expected format <type> [[<sign>]] <uri> <suite> <components...>.
"""


@dataclass
class Entry:
    """Represents a single APT repository entry."""

    class NotEntryException(Exception):
        pass

    type: str
    sign: Optional[str]
    uri: str
    suite: str
    components: list[str]
    enabled: bool

    @classmethod
    def from_string(cls, string: str):
        """
        Parse a repository entry from a string.

        The method supports commented entries (starting with ``#``)
        and determines whether the entry is enabled automatically.

        Args:
            string: Line from a ``.list`` file.

        Returns:
            Entry: Parsed repository entry.

        Raises:
            Entry.NotEntryException: If the string is not a valid
                repository entry or is only a comment.
        """
        # NOTE: Try uncomment
        is_comment = False
        if string.startswith("#"):
            is_comment = True
            string = string.removeprefix("#").strip()

        if not REPO_PATTERN.fullmatch(string):
            if is_comment:
                raise Entry.NotEntryException("It is just a comment")
            else:
                raise Entry.NotEntryException("Invalid repo line")

        result = string.split()
        is_signed = result[1].startswith("[") and result[1].endswith("]")

        (sign, shift) = (result[1][1:-1], 2) if is_signed else (None, 1)
        return cls(
            result[0],
            sign,
            result[shift],
            result[shift + 1],
            result[shift + 2 :],
            not is_comment,
        )

    def to_string(self) -> str:
        """
        Convert the entry back to its textual representation.

        Returns:
            str: Repository entry formatted for a ``.list`` file.
        """
        builder = []
        if not self.enabled:
            builder.append("#")
        builder.append(self.type)
        if self.sign:
            builder.append(f"[{self.sign}]")
        builder.append(self.uri)
        builder.append(self.suite)
        builder += self.components
        return " ".join(builder)
