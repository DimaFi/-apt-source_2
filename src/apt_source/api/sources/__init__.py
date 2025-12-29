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

from .entry import Entry
from .table import Table
from ._repository import DIR_NAME, FILE_NAME

__all__ = ["Entry", "Table", "DIR_NAME", "FILE_NAME"]
