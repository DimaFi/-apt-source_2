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

from .entry import Entry
from ._parser import Parser

from typing import Optional


class Table:
    """
    In-memory table of APT vendor entries.

    The table is responsible for loading entries from file system.
    """

    def __init__(
        self,
    ) -> None:
        """
        Initialize the table.

        Args:
            apt_dir: Path to the APT configuration directory.
        """

        self.entries: dict[str, Entry] = {}

    def loads(self, string: str) -> None:
        """
        Load entries from the string in vendors.list format.
        """

        self.entries.clear()
        objects = Parser(string).parse()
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

    def _register(self, entity: Entry):
        self.entries[entity.vendor_id] = entity
