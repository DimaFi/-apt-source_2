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

from pathlib import Path
from typing import Optional
from enum import Enum
import hashlib
from .entry import Entry

SOURCES_LIST_FILE_NAME = "sources.list"
SOURCES_LIST_DIR_NAME = SOURCES_LIST_FILE_NAME + ".d"
DEFAULT_APT_DIR = Path("/etc/apt")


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

    class IdGenerator:
        """Generates hash as identifier"""

        def hash(self, entry: Entry) -> str:
            return hashlib.sha256(
                f"{entry.type}|{entry.uri}|{entry.suite}|{','.join(entry.components)}".encode()
            ).hexdigest()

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
        self.entries: dict[str, Entry] = {}
        self.locations: dict[str, FileData] = {}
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
            self._load_file(file_path)
        self._load_file(self.apt_dir / SOURCES_LIST_FILE_NAME)

    def add(self, entity: Entry):
        """
        Add a new entry not bound to a specific file.

        Args:
            entity: Repository entry to add.
        """

        id = self.id_generator.hash(entity)
        self.entries[id] = entity

    def remove(self, id: str) -> None:
        """
        Remove an entry by ID.

        Args:
            id: Entry identifier.
        """

        self.entries.pop(id)

    def get(self, id: str) -> Optional[Entry]:
        """
        Retrieve an entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        return self.entries.get(id)

    def get_location(self, id: str) -> Optional[FileData]:
        return self.locations.get(id)

    def list_all(self) -> dict[str, Entry]:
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
        id = self.id_generator.hash(entity)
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
    ) -> dict[Path, list[tuple[Optional[int], Optional[str]]]]:
        result: dict[Path, list[tuple[Optional[int], Optional[str]]]] = {}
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
