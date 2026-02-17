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

from typing import Optional, Callable
import hashlib

from .entry import Entry
from enum import Enum


class ModificationStrategy(Enum):
    """Defines how an entry should be modified in a source string."""

    REPLACE = 0
    """Replace the existing line."""

    INSERT_AFTER = 1
    """Insert the entry after the referenced line."""

    INSERT_BEFORE = 2
    """Insert the entry before the referenced line."""


class Table:
    """
    In-memory table of APT repository entries.

    The table is responsible for loading entries from strings,
    assigning stable IDs, tracking source location and source modification strategy.
    """

    class IdGenerator:
        """Generates hash as identifier"""

        def hash(self, entry: Entry) -> str:
            return hashlib.sha256(
                f"{entry.type}|{entry.uri}|{entry.suite}|{','.join(entry.components)}".encode()
            ).hexdigest()

    def __init__(
        self,
    ) -> None:
        self.source: Optional[str] = None
        self.id_generator: Table.IdGenerator = Table.IdGenerator()
        self.id_to_entry: dict[str, Optional[Entry]] = {}
        self.id_to_source_line_number: dict[str, Optional[int]] = {}
        self.id_to_source_modification_strategy: dict[
            str, Optional[ModificationStrategy]
        ] = {}

    def loads(self, sources: str) -> None:
        """
        Load entries from the string in sources.list format.
        """

        self._clear()

        self.source = sources
        lines = self.source.splitlines()
        for i in range(len(lines)):
            if not lines[i].strip():
                continue
            try:
                entry = Entry.from_string(lines[i])
                line_number = i + 1
                self._register(
                    entity=entry,
                    line_number=line_number,
                    strategy=ModificationStrategy.REPLACE,
                )
            except Exception:
                continue

    def add(self, entity: Entry):
        """
        Add a new entry not bound to a specific file.

        Args:
            entity: Repository entry to add.
        """

        self._register(
            entity=entity, line_number=None, strategy=ModificationStrategy.INSERT_AFTER
        )

    def remove(self, id: str) -> None:
        """
        Remove an entry by ID.

        Args:
            id: Entry identifier.
        """

        if id in self.id_to_entry:
            self.id_to_entry[id] = None

    def get(self, id: str) -> Optional[Entry]:
        """
        Retrieve an entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        return self.id_to_entry.get(id)

    def get_location(self, id: str) -> Optional[int]:
        return self.id_to_source_line_number.get(id)

    def list_all(self) -> dict[str, Entry]:
        return dict(
            [
                (id, entry)
                for (id, entry) in self.id_to_entry.items()
                if entry is not None
            ]
        )

    def select(self, predicate: Callable[[Entry], bool]) -> list[Entry]:
        return [entry for entry in self.list_all().values() if predicate(entry)]

    def dumps(self) -> str:
        lines = self.source.splitlines() if self.source else []
        for id, entry in self.id_to_entry.items():
            line = entry.to_string() if entry else ""
            line_number = self.id_to_source_line_number.get(id, None)
            strategy = self.id_to_source_modification_strategy.get(id, None)
            if line_number is not None and line_number <= len(lines):
                index = line_number - 1
                if strategy is ModificationStrategy.REPLACE:
                    lines[index] = line
                elif strategy is ModificationStrategy.INSERT_BEFORE:
                    lines.insert(index, line)
                elif (
                    strategy is ModificationStrategy.INSERT_AFTER
                    and line_number < len(lines)
                ):
                    lines.insert(index + 1, line)
                else:
                    lines.append(line)
            elif line:
                lines.append(line)
        return "\n".join(lines) + "\n"

    def _register(
        self, entity: Entry, line_number: Optional[int], strategy: ModificationStrategy
    ):
        id = self.id_generator.hash(entity)
        self.id_to_entry[id] = entity
        self.id_to_source_line_number[id] = line_number
        self.id_to_source_modification_strategy[id] = strategy

    def _clear(self):
        self.id_to_entry.clear()
        self.id_to_source_line_number.clear()
        self.id_to_source_modification_strategy.clear()
