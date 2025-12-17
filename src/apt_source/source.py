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


class AptSourceEntry:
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
        self.type = type
        self.sign = sign
        self.uri = uri
        self.suite = suite
        self.components = components
        self.enabled = enabled

    @classmethod
    def from_string(cls, string: str):
        # NOTE: Try uncomment
        is_comment = False
        if string.startswith("#"):
            is_comment = True
            string = string.removeprefix("#").strip()

        if not REPO_PATTERN.fullmatch(string):
            if is_comment:
                raise AptSourceEntry.NotEntryException("It is just a comment")
            else:
                raise AptSourceEntry.NotEntryException("Invalid repo line")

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


class AptSourceFileData:
    class ModificationStrategy(Enum):
        REPLACE = 0
        INSERT_AFTER = 1
        INSERT_BEFORE = 2

    def __init__(
        self,
        file: Path,
        line_number: Optional[int],
        strategy: ModificationStrategy = ModificationStrategy.REPLACE,
    ):
        self.file = file
        self.line_number = line_number
        self.mtime = file.stat().st_mtime
        self.strategy: AptSourceFileData.ModificationStrategy = strategy

    def to_string(self) -> str:
        return f"{self.file}:{self.line_number}"


class AptSourceTable:
    class Exception(Exception):
        pass

    class Id:
        DEFAULT = "__other"
        MAIN = "main"

        def __init__(self, name: str, relative_order: int):
            self.name: str = name
            self.relative_order: int = relative_order

        def to_string(self) -> str:
            return f"{self.name}:{self.relative_order}"

        def __eq__(self, other):
            if not isinstance(other, AptSourceTable.Id):
                return NotImplemented
            return (
                self.name == other.name and self.relative_order == other.relative_order
            )

        def __hash__(self):
            return hash((self.name, self.relative_order))

    class IdGenerator:
        def __init__(self) -> None:
            self.counts: dict[str, int] = {}

        def new(self, name: str):
            self.counts[name] = self.counts.get(name, 0) + 1
            return AptSourceTable.Id(name=name, relative_order=self.counts[name])

    def __init__(
        self,
        apt_dir: Path = DEFAULT_APT_DIR,
    ) -> None:
        self.apt_dir: Path = apt_dir
        self.entries: dict[AptSourceTable.Id, AptSourceEntry] = {}
        self.locations: dict[AptSourceTable.Id, AptSourceFileData] = {}
        self.id_generator: AptSourceTable.IdGenerator = AptSourceTable.IdGenerator()

    def load(self) -> None:
        self.entries.clear()
        self.locations.clear()
        self.id_generator = AptSourceTable.IdGenerator()
        for file_path in (self.apt_dir / SOURCES_LIST_DIR_NAME).glob("*.list"):
            if file_path.name.split(".")[0] == AptSourceTable.Id.MAIN:
                # NOTE: Ignore that
                continue
            self._load_file(file_path)
        self._load_file(self.apt_dir / SOURCES_LIST_FILE_NAME)

    def add(self, entity: AptSourceEntry):
        id = self.id_generator.new(AptSourceTable.Id.DEFAULT)
        self.entries[id] = entity

    def remove(self, id: Id) -> None:
        self.entries.pop(id)

    def get(self, id: Id) -> Optional[AptSourceEntry]:
        return self.entries.get(id)

    def get_location(self, id: Id) -> Optional[AptSourceFileData]:
        return self.locations.get(id)

    def list_all(self) -> dict[Id, AptSourceEntry]:
        return self.entries

    # TODO: Atomicity must be ensured: implement atomic pattern
    def save(self) -> None:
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
                        if (
                            file_data.strategy
                            is AptSourceFileData.ModificationStrategy.REPLACE
                        ):
                            content[index] = entry.to_string() + "\n"
                        elif (
                            index + 1 < len(content)
                            and file_data.strategy
                            is AptSourceFileData.ModificationStrategy.INSERT_AFTER
                        ):
                            content.insert(index + 1, entry.to_string() + "\n")
                        elif (
                            file_data.strategy
                            is AptSourceFileData.ModificationStrategy.INSERT_BEFORE
                        ):
                            content.insert(index, entry.to_string() + "\n")
                    else:
                        content.append(entry.to_string() + "\n")
                f.seek(0)
                f.writelines(content)
                f.truncate()

    @staticmethod
    def parse(file_path: Path) -> dict[int, AptSourceEntry]:
        result: dict[int, AptSourceEntry] = {}
        if not file_path.exists() or file_path.suffix != ".list":
            return result

        lines = file_path.read_text(encoding="utf-8").splitlines()
        for i in range(len(lines)):
            if not lines[i].strip():
                continue
            try:
                result[i + 1] = AptSourceTable._parse_line(i + 1, lines[i])
            except Exception:
                continue
        return result

    def _load_file(self, file_path: Path) -> None:
        for line_number, entity in AptSourceTable.parse(file_path).items():
            file_data_replace = AptSourceFileData(
                file_path,
                line_number,
                AptSourceFileData.ModificationStrategy.REPLACE,
            )
            self._register(entity=entity, file_data=file_data_replace)

    def _register(self, entity: AptSourceEntry, file_data: AptSourceFileData):
        name = (
            AptSourceTable.Id.MAIN
            if file_data.file == self.apt_dir / SOURCES_LIST_FILE_NAME
            else file_data.file.name.split(".")[0]
        )
        id = self.id_generator.new(name)
        self.entries[id] = entity
        self.locations[id] = file_data

    @staticmethod
    def _parse_line(line_number: int, line: str) -> AptSourceEntry:
        try:
            return AptSourceEntry.from_string(line)
        except Exception as e:
            raise Exception(f"{line_number}: {e}")

    def _get_map_source_file_to_ids(
        self,
    ) -> dict[Path, list[tuple[Optional[int], Optional[Id]]]]:
        result: dict[Path, list[tuple[Optional[int], Optional[AptSourceTable.Id]]]] = {}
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
