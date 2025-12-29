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

from .sources._repository import Repository as SourceRepository
from .vendors._repository import Repository as VendorRepository


from pathlib import Path
from typing import Optional


DEFAULT_APT_DIR = Path("/etc/apt")


class Database:
    class MissingSourceError(Exception):
        pass

    class MissingVendorError(Exception):
        pass

    def __init__(
        self,
        apt_conf_dir: Path = DEFAULT_APT_DIR,
    ) -> None:
        self._apt_conf_dir: Path = apt_conf_dir
        self.sources: SourceRepository = SourceRepository(self._apt_conf_dir)
        self.vendors: VendorRepository = VendorRepository(self._apt_conf_dir)

    def load(self) -> None:
        """
        Load APT source and vendor entries from file system.

        Each source file provides a table object.

        Parses ``sources.list``, ``sources.list.d/*.list``,
        ``vendors.list`` and ``vendors.list.d/*.list`` files
        and registers all valid entries.
        """

        self.sources._load()
        self.vendors._load()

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

        # NOTE: Vendors
        self.sources._stage_to_commit()
        self.sources._check_commit()
        self.sources._commit()

    def sign(self, source_id: str, vendor_id: Optional[str]):
        """
        Sign source entry by vendor ID.

        Args:
            source_id: Source identifier.
            vendor_id: Vendor identifier. May be None (unsign).

        Raises:
            Database.MissingSourceError: if source with given ID
              is not registered in the database.
            Database.MissingVendorError: if vendor with given ID
              is not registered in the database.
        """

        source = self.sources.get(source_id)
        if source is None:
            raise Database.MissingSourceError(f"Source '{source_id}' not found")

        if vendor_id is None:
            source.sign = None
            return

        vendor = self.vendors.get(vendor_id)
        if vendor is None:
            raise Database.MissingVendorError(f"Vendor '{vendor_id}' not found")
        source.sign = vendor_id
        # TODO: Sign validation
