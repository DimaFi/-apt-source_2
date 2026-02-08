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

from . import Entry, Table
from .._fs import _transaction

from pathlib import Path
from typing import Callable, Optional


FILE_NAME = "sources.list"
DIR_NAME = FILE_NAME + ".d"


class Repository:
    def __init__(
        self,
        apt_conf_dir: Path,
    ) -> None:
        self._apt_conf_dir: Path = apt_conf_dir
        self._path_to_table: dict[Path, Table] = {}
        self._transaction: _transaction.PseudoatomicTransaction = (
            _transaction.PseudoatomicTransaction()
        )

    def _load(self) -> None:
        """
        Load APT source and vendor entries from file system.

        Each source file provides a table object.

        Parses ``sources.list``, ``sources.list.d/*.list`` files
        and registers all valid entries.
        """

        self._path_to_table.clear()
        main_source_file_path = self._apt_conf_dir / FILE_NAME
        table = Table()
        self._transaction.register(main_source_file_path)
        table.loads(main_source_file_path.read_text())
        self._path_to_table[main_source_file_path] = table

        for file_path in (self._apt_conf_dir / DIR_NAME).glob("*.list"):
            table = Table()
            self._transaction.register(file_path)
            table.loads(file_path.read_text())
            self._path_to_table[file_path] = table

    def _stage_to_commit(self) -> None:
        for path, table in self._path_to_table.items():
            self._transaction.stage_write(path, table.dumps())

    def _check_commit(self) -> None:
        try:
            self._transaction.prepare()
        except Exception:
            self._transaction.clear()
            raise

    # TODO: Atomicity must be ensured: implement atomic pattern
    def _commit(self) -> None:
        try:
            self._transaction.commit()
            self._transaction.clear()
        except Exception:
            raise
        for path, table in self._path_to_table.items():
            table.source = table.dumps()

    def add(self, entry: Entry) -> None:
        """
        Add entry to default source table.

        Args:
            entry: Source entry.
        """

        path = self._apt_conf_dir / FILE_NAME
        table = self._path_to_table.get(path, None)
        if not table:
            table = Table()
            self._path_to_table[path] = table
            self._transaction.register(path)
        table.add(entry)

    def remove(self, id: str) -> None:
        """
        Remove source entry from database.

        Args:
            id: Entry identifier.
        """

        table = self._find_table(id=id, tables=self._path_to_table)
        if not table:
            return None
        return table.remove(id)

    def get(self, id: str) -> Optional[Entry]:
        """
        Retrieve source entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        table = self._find_table(id=id, tables=self._path_to_table)
        if not table:
            return None
        return table.get(id)

    def list_entries(self) -> dict[Path, Table]:
        """
        List source tables of database.

        Returns:
            Dictionary of paths and corresponding tables.
        """

        return self._path_to_table

    def add_table(self, path: Path, table: Table) -> None:
        """
        Add table by path.

        Args:
            path: Target path.
            table: Target table.
        """

        self._path_to_table[path] = table

    def remove_table(self, path: Path) -> None:
        """
        Remove table by path.

        Args:
            path: Target path.
        """

        self._path_to_table.pop(path)

    def get_table(self, path: Path) -> Optional[Table]:
        """
        Retrieve table by path.

        Args:
            path: Target path.

        Returns:
            Table or None if not found.
        """

        return self._path_to_table.get(path)

    def get_or_create_table(self, path: Path) -> Table:
        """
        Retrieve table by path or create table if not found.

        Args:
            path: Target path.

        Returns:
            Table.
        """

        if path not in self._path_to_table:
            self._path_to_table[path] = Table()
        return self._path_to_table[path]

    def select(self, predicate: Callable[[Entry], bool]) -> list[Entry]:
        result: list[Entry] = []
        for table in self.list_entries().values():
            result += table.select(predicate)
        return result

    def _find_table(self, id: str, tables: dict):
        for table in tables.values():
            entry = table.get(id)
            if entry:
                return table
        return None
