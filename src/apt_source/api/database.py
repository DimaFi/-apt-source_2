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

from . import sources
from . import vendors
from ._fs import _transaction

from pathlib import Path
from typing import Optional


DEFAULT_APT_DIR = Path("/etc/apt")
SOURCES_LIST_FILE_NAME = "sources.list"
SOURCES_LIST_DIR_NAME = SOURCES_LIST_FILE_NAME + ".d"
VENDORS_LIST_FILE_NAME = "vendors.list"
VENDORS_LIST_DIR_NAME = VENDORS_LIST_FILE_NAME + ".d"


class Database:
    class MissingSourceError(Exception):
        pass

    class MissingVendorError(Exception):
        pass

    def __init__(
        self,
        apt_conf_dir: Path = DEFAULT_APT_DIR,
    ) -> None:
        self.apt_conf_dir: Path = apt_conf_dir
        self.path_to_source_table: dict[Path, sources.Table] = {}
        self.path_to_vendor_table: dict[Path, vendors.Table] = {}
        self._transaction: _transaction.PseudoatomicTransaction = (
            _transaction.PseudoatomicTransaction()
        )

    def load(self) -> None:
        """
        Load APT source and vendor entries from file system.

        Each source file provides a table object.

        Parses ``sources.list``, ``sources.list.d/*.list``,
        ``vendors.list`` and ``vendors.list.d/*.list`` files
        and registers all valid entries.
        """

        self._load_sources()
        self._load_vendors()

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

        for path, table in self.path_to_source_table.items():
            self._transaction.stage_write(path, table.dumps())
        self._transaction.prepare()
        self._transaction.commit()
        self._transaction.clear()
        for path, table in self.path_to_source_table.items():
            table.source = table.dumps()

    def add_source(self, entry: sources.Entry) -> None:
        """
        Add entry to default source table.

        Args:
            entry: Source entry.
        """

        path = self.apt_conf_dir / SOURCES_LIST_FILE_NAME
        table = self.path_to_source_table.get(path, None)
        if not table:
            table = sources.Table()
            self.path_to_source_table[path] = table
            self._transaction.register(path)
        table.add(entry)

    def remove_source(self, id: str) -> None:
        """
        Remove source entry from database.

        Args:
            id: Entry identifier.
        """

        table = self._find_table(id=id, tables=self.path_to_source_table)
        if not table:
            return None
        return table.remove(id)

    def get_source(self, id: str) -> Optional[sources.Entry]:
        """
        Retrieve source entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        table = self._find_table(id=id, tables=self.path_to_source_table)
        if not table:
            return None
        return table.get(id)

    def list_source_tables(self) -> dict[Path, sources.Table]:
        """
        List source tables of database.

        Returns:
            Dictionary of paths and corresponding tables.
        """

        return self.path_to_source_table

    def get_vendor(self, id: str) -> Optional[vendors.Entry]:
        """
        Retrieve vendor entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        table = self._find_table(id=id, tables=self.path_to_vendor_table)
        if not table:
            return None
        return table.get(id)

    def list_vendor_tables(self) -> dict[Path, vendors.Table]:
        """
        List vendor tables of database.

        Returns:
            Dictionary of paths and corresponding tables.
        """

        return self.path_to_vendor_table

    def sign(self, source_id: str, vendor_id: Optional[str]):
        """
        Sign source entry by vendor ID.

        Args:
            source_id: Source identifier.
            vendor_id: Vendor identifier.

        Raises:
            Database.MissingSourceError: if source with given ID
              is not registered in the database.
            Database.MissingVendorError: if vendor with given ID
              is not registered in the database.
        """

        source = self.get_source(source_id)
        if source is None:
            raise Database.MissingSourceError(f"Source '{source_id}' not found")

        if vendor_id is None:
            source.sign = None
            return

        vendor = self.get_vendor(vendor_id)
        if vendor is None:
            raise Database.MissingVendorError(f"Vendor '{vendor_id}' not found")
        source.sign = vendor_id
        # TODO: Sign validation

    def _find_table(self, id: str, tables: dict):
        for table in tables.values():
            entry = table.get(id)
            if entry:
                return table
        return None

    def _load_sources(self) -> None:
        self.path_to_source_table.clear()
        main_source_file_path = self.apt_conf_dir / SOURCES_LIST_FILE_NAME
        table = sources.Table()
        self._transaction.register(main_source_file_path)
        table.loads(main_source_file_path.read_text())
        self.path_to_source_table[main_source_file_path] = table

        for file_path in (self.apt_conf_dir / SOURCES_LIST_DIR_NAME).glob("*.list"):
            table = sources.Table()
            self._transaction.register(file_path)
            table.loads(file_path.read_text())
            self.path_to_source_table[file_path] = table

    def _load_vendors(self) -> None:
        self.path_to_vendor_table.clear()
        table = vendors.Table()
        main_source_file_path = self.apt_conf_dir / VENDORS_LIST_FILE_NAME
        table.loads(main_source_file_path.read_text())
        self.path_to_vendor_table[main_source_file_path] = table

        for file_path in (self.apt_conf_dir / VENDORS_LIST_DIR_NAME).glob("*.list"):
            table = vendors.Table()
            table.loads(file_path.read_text())
            self.path_to_vendor_table[file_path] = table
