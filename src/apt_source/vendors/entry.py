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

from typing import Optional
from dataclasses import dataclass
from ._parser import Parser


@dataclass
class Entry:
    """Represents a single APT vendor entry."""

    key_type: str
    vendor_id: str
    fingerprint: str
    name: str
    group: Optional[str]

    @classmethod
    def from_string(cls, string: str):
        objects = Parser(string).parse()
        if len(objects) != 1:
            raise Exception(f"Expected entries: 1, got: {len(objects)}")
        obj = objects[0]
        return cls(
            key_type="simple-key",
            vendor_id=obj["vendor_id"],
            fingerprint=obj["fingerprint"],
            group=obj.get("group"),
            name=obj["name"],
        )

    def to_string(self) -> str:
        """
        Convert the entry back to its textual representation.

        Returns:
            str: Repository entry formatted for a ``.list`` file.
        """
        heading = f'{self.key_type} "{self.vendor_id}"'
        fingerprint = f'Fingerprint "{self.fingerprint}"'
        name = f'Name "{self.name}"'
        body = [fingerprint, name, ""]
        indent = "        "
        return heading + " {\n" + ";\n".join([indent + field for field in body]) + "}"
