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
from typing import Optional


VENDORS_LIST_FILE_NAME = "vendors.list"
VENDORS_LIST_DIR_NAME = VENDORS_LIST_FILE_NAME + ".d"


class Repository:
    def __init__(
        self,
        apt_conf_dir: Path,
    ) -> None:
        self._apt_conf_dir: Path = apt_conf_dir
        self._path_to_table: dict[Path, Table] = {}

    def _load(self) -> None:
        """
        Load APT source and vendor entries from file system.

        Each source file provides a table object.

        Parses ``sources.list``, ``sources.list.d/*.list`` files
        and registers all valid entries.
        """

        self._path_to_table.clear()
        main_source_file_path = self._apt_conf_dir / VENDORS_LIST_FILE_NAME
        table = Table()
        table.loads(main_source_file_path.read_text())
        self._path_to_table[main_source_file_path] = table

        for file_path in (self._apt_conf_dir / VENDORS_LIST_DIR_NAME).glob("*.list"):
            table = Table()
            table.loads(file_path.read_text())
            self._path_to_table[file_path] = table

    def get(self, id: str) -> Optional[Entry]:
        """
        Retrieve vendor entry by ID.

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
        List vendor tables of database.

        Returns:
            Dictionary of paths and corresponding tables.
        """

        return self._path_to_table

    def _find_table(self, id: str, tables: dict):
        for table in tables.values():
            entry = table.get(id)
            if entry:
                return table
        return None
