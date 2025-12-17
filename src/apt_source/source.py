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

"""
Utilities for working with APT repository source entries.

This module provides primitives for parsing, representing, loading,
modifying, and saving APT repository definitions located in
`sources.list` and `sources.list.d/*.list`.
"""

import re
from pathlib import Path
from typing import Optional
from enum import Enum

SOURCES_LIST_FILE_NAME = "sources.list"
SOURCES_LIST_DIR_NAME = SOURCES_LIST_FILE_NAME + ".d"
DEFAULT_APT_DIR = Path("/etc/apt")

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


class Entry:
    """Represents a single APT repository entry."""

    class NotEntryException(Exception):
        pass

    def __init__(
        self,
        type: str,
        sign: Optional[str],
        uri: str,
        suite: str,
        components: list[str],
        enabled: bool,
    ):
        """
        Initialize an APT repository entry.

        Args:
            type: Repository type (e.g. ``rpm``, ``rpm-src``).
            sign: Optional repository signature identifier.
            uri: Base URI of the repository.
            suite: Distribution or suite name.
            components: List of repository components.
            enabled: Whether the entry is enabled (not commented out).
        """
        self.type = type
        self.sign = sign
        self.uri = uri
        self.suite = suite
        self.components = components
        self.enabled = enabled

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

    # NOTE: What about sign? I just ignore it yet.
    def __soft_eq__(self, other):
        return (self.type, f"{self.uri}/{self.suite}") == (
            other.type,
            f"{other.uri}/{other.suite}",
        )

    def __eq__(self, other) -> bool:
        return self.__soft_eq__(other) and set(self.components) == set(other.components)

    def __lt__(self, other) -> bool:
        return self.__soft_eq__(other) and set(self.components) < set(other.components)

    def __le__(self, other) -> bool:
        return self.__soft_eq__(other) and set(self.components) <= set(other.components)

    def __gt__(self, other) -> bool:
        return self.__soft_eq__(other) and set(self.components) > set(other.components)

    def __ge__(self, other) -> bool:
        return self.__soft_eq__(other) and set(self.components) >= set(other.components)

    def __neq__(self, other) -> bool:
        return not self.__eq__(other)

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


class FileData:
    """Stores file-related metadata for a repository entry."""

    class ModificationStrategy(Enum):
        """Defines how an entry should be modified in a file."""

        REPLACE = 0
        """Replace the existing line."""

        INSERT_AFTER = 1
        """Insert the entry after the referenced line."""

        INSERT_BEFORE = 2
        """Insert the entry before the referenced line."""

    def __init__(
        self,
        file: Path,
        line_number: Optional[int],
        strategy: ModificationStrategy = ModificationStrategy.REPLACE,
    ):
        """
        Initialize file metadata for an entry.

        Args:
            file: Path to the source file.
            line_number: Line number of the entry in the file (1-based),
                or None if the entry is not yet present.
            strategy: Modification strategy to apply when saving.
        """
        self.file = file
        self.line_number = line_number
        self.mtime = file.stat().st_mtime
        self.strategy: FileData.ModificationStrategy = strategy

    def to_string(self) -> str:
        """
        Convert file metadata to a human-readable string.

        Returns:
            str: String representation in ``path:line`` format.
        """
        return f"{self.file}:{self.line_number}"


class Table:
    """
    In-memory table of APT repository entries.

    The table is responsible for loading entries from file system,
    assigning stable user-facing IDs, tracking file locations,
    and saving changes back to source files.
    """

    class Exception(Exception):
        pass

    class Id:
        """
        User-facing identifier of a repository entry.

        IDs consist of a name (usually derived from the source file)
        and a relative order within that group.
        """

        DEFAULT = "__other"
        """Identifier name for entries not associated with a file."""

        MAIN = "main"
        """Identifier name for entries from the main sources.list file."""

        def __init__(self, name: str, relative_order: int):
            self.name: str = name
            self.relative_order: int = relative_order

        def to_string(self) -> str:
            """
            Convert the ID to its string representation.

            Returns:
                str: ID in ``name:order`` format.
            """

            return f"{self.name}:{self.relative_order}"

        def __eq__(self, other):
            if not isinstance(other, Table.Id):
                return NotImplemented
            return (
                self.name == other.name and self.relative_order == other.relative_order
            )

        def __hash__(self):
            return hash((self.name, self.relative_order))

    class IdGenerator:
        """Generates sequential IDs grouped by name."""

        def __init__(self) -> None:
            self.counts: dict[str, int] = {}

        def new(self, name: str):
            """
            Generate a new ID for the given name.

            Args:
                name: ID group name.

            Returns:
                Table.Id: Newly generated ID.
            """

            self.counts[name] = self.counts.get(name, 0) + 1
            return Table.Id(name=name, relative_order=self.counts[name])

    def __init__(
        self,
        apt_dir: Path = DEFAULT_APT_DIR,
    ) -> None:
        """
        Initialize the table.

        Args:
            apt_dir: Path to the APT configuration directory.
        """

        self.apt_dir: Path = apt_dir
        self.entries: dict[Table.Id, Entry] = {}
        self.locations: dict[Table.Id, FileData] = {}
        self.id_generator: Table.IdGenerator = Table.IdGenerator()

    def load(self) -> None:
        """
        Load repository entries from file system.

        Parses ``sources.list`` and all ``sources.list.d/*.list`` files
        and registers all valid entries.
        """

        self.entries.clear()
        self.locations.clear()
        self.id_generator = Table.IdGenerator()
        for file_path in (self.apt_dir / SOURCES_LIST_DIR_NAME).glob("*.list"):
            if file_path.name.split(".")[0] == Table.Id.MAIN:
                # NOTE: Ignore that
                continue
            self._load_file(file_path)
        self._load_file(self.apt_dir / SOURCES_LIST_FILE_NAME)

    def add(self, entity: Entry):
        """
        Add a new entry not bound to a specific file.

        Args:
            entity: Repository entry to add.
        """

        id = self.id_generator.new(Table.Id.DEFAULT)
        self.entries[id] = entity

    def remove(self, id: Id) -> None:
        """
        Remove an entry by ID.

        Args:
            id: Entry identifier.
        """

        self.entries.pop(id)

    def get(self, id: Id) -> Optional[Entry]:
        """
        Retrieve an entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        return self.entries.get(id)

    def get_location(self, id: Id) -> Optional[FileData]:
        return self.locations.get(id)

    def list_all(self) -> dict[Id, Entry]:
        return self.entries

    # TODO: Atomicity must be ensured: implement atomic pattern
    def save(self) -> None:
        """
        Persist all changes back to source files.

        The method ensures that source files were not modified
        externally by checking modification times.

        WARN: Not atomic yet.

        Raises:
            Exception: If a source file was modified externally.
        """

        for path, ids in self._get_map_source_file_to_ids().items():
            mtime = path.stat().st_mtime
            with path.open("r+") as f:
                content = f.readlines()
                for line, id in ids:
                    if not id:
                        if line is not None and line <= len(content):
                            content[line - 1] = ""
                        continue

                    entry = self.entries.get(id)
                    if not entry:
                        continue
                    file_data = self.locations.get(id)
                    if file_data and file_data.mtime != mtime:
                        raise Exception(
                            f"The source '{path.as_posix()}' has been modified. The operation may not be safe."
                        )

                    index = line - 1 if line is not None else None
                    if index is not None and index < len(content) and file_data:
                        if file_data.strategy is FileData.ModificationStrategy.REPLACE:
                            content[index] = entry.to_string() + "\n"
                        elif (
                            index + 1 < len(content)
                            and file_data.strategy
                            is FileData.ModificationStrategy.INSERT_AFTER
                        ):
                            content.insert(index + 1, entry.to_string() + "\n")
                        elif (
                            file_data.strategy
                            is FileData.ModificationStrategy.INSERT_BEFORE
                        ):
                            content.insert(index, entry.to_string() + "\n")
                    else:
                        content.append(entry.to_string() + "\n")
                f.seek(0)
                f.writelines(content)
                f.truncate()

    @staticmethod
    def parse(file_path: Path) -> dict[int, Entry]:
        """
        Parse a ``.list`` file into repository entries.

        Args:
            file_path: Path to the source file.

        Returns:
            dict[int, Entry]: Mapping of line numbers to entries.
        """

        result: dict[int, Entry] = {}
        if not file_path.exists() or file_path.suffix != ".list":
            return result

        lines = file_path.read_text(encoding="utf-8").splitlines()
        for i in range(len(lines)):
            if not lines[i].strip():
                continue
            try:
                result[i + 1] = Table._parse_line(i + 1, lines[i])
            except Exception:
                continue
        return result

    def _load_file(self, file_path: Path) -> None:
        for line_number, entity in Table.parse(file_path).items():
            file_data_replace = FileData(
                file_path,
                line_number,
                FileData.ModificationStrategy.REPLACE,
            )
            self._register(entity=entity, file_data=file_data_replace)

    def _register(self, entity: Entry, file_data: FileData):
        name = (
            Table.Id.MAIN
            if file_data.file == self.apt_dir / SOURCES_LIST_FILE_NAME
            else file_data.file.name.split(".")[0]
        )
        id = self.id_generator.new(name)
        self.entries[id] = entity
        self.locations[id] = file_data

    @staticmethod
    def _parse_line(line_number: int, line: str) -> Entry:
        try:
            return Entry.from_string(line)
        except Exception as e:
            raise Exception(f"{line_number}: {e}")

    def _get_map_source_file_to_ids(
        self,
    ) -> dict[Path, list[tuple[Optional[int], Optional[Id]]]]:
        result: dict[Path, list[tuple[Optional[int], Optional[Table.Id]]]] = {}
        for id, file_data in self.locations.items():
            result[file_data.file] = result.setdefault(file_data.file, [])
            result[file_data.file].append(
                (file_data.line_number, id if id in self.entries else None)
            )
        for id, _ in self.entries.items():
            if id in self.locations:
                continue
            file_path = self.apt_dir / SOURCES_LIST_FILE_NAME
            result[file_path] = result.setdefault(file_path, [])
            result[file_path].append((None, id))
        return result
