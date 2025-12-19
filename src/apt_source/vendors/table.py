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
from .entry import Entry
from ._parser import Parser

VENDORS_LIST_FILE_NAME = "vendors.list"
VENDORS_LIST_DIR_NAME = VENDORS_LIST_FILE_NAME + ".d"
DEFAULT_APT_DIR = Path("/etc/apt")


class Table:
    """
    In-memory table of APT vendor entries.

    The table is responsible for loading entries from file system.
    """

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

    def load(self) -> None:
        """
        Load repository entries from file system.

        Parses ``vendors.list`` and all ``vendors.list.d/*.list`` files
        and registers all valid entries.
        """

        self.entries.clear()
        for file_path in (self.apt_dir / VENDORS_LIST_DIR_NAME).glob("*.list"):
            self._load_file(file_path)
        self._load_file(self.apt_dir / VENDORS_LIST_FILE_NAME)

    def get(self, id: str) -> Optional[Entry]:
        """
        Retrieve an entry by ID.

        Args:
            id: Entry identifier.

        Returns:
            Entry or None if not found.
        """

        return self.entries.get(id)

    def list_all(self) -> dict[str, Entry]:
        return self.entries

    def _load_file(self, file_path: Path) -> None:
        objects = Parser(file_path.read_text()).parse()
        for obj in objects:
            self._register(
                entity=Entry(
                    key_type="simple-key",
                    vendor_id=obj["vendor_id"],
                    fingerprint=obj["fingerprint"],
                    group=obj.get("group"),
                    name=obj["name"],
                )
            )

    def _register(self, entity: Entry):
        self.entries[entity.vendor_id] = entity
