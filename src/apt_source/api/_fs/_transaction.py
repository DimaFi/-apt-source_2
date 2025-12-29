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

import os
import tempfile
import stat
from pathlib import Path


class TransactionError(RuntimeError):
    pass


class PseudoatomicTransaction:
    """
    Pseudo-atomic transaction for filesystem writes.

    Guarantees:
    - All checks are done before commit
    - Commit window is minimized (rename only)
    - Either all writes are committed or none

    Non-goals:
    - Rollback after partial commit
    - Protection against external filesystem mutations
    """

    def __init__(self) -> None:
        self._target_path_to_registration_mtime: dict[Path, int] = {}
        self._target_path_to_tmp_path: dict[Path, Path] = {}

    def register(self, path: Path) -> None:
        self._target_path_to_registration_mtime[path] = path.stat().st_mtime_ns

    def stage_write(self, path: Path, content: str) -> None:
        path = path.resolve()

        tmp_fd, tmp_name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            dir=str(path.parent),
        )
        tmp_path = Path(tmp_name)

        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
                if path.exists():
                    os.chmod(tmp_name, stat.S_IMODE(path.stat().st_mode))
                    os.chown(tmp_name, path.stat().st_uid, path.stat().st_gid)
                else:
                    os.chmod(tmp_name, 0o644)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

        self._target_path_to_tmp_path[path] = tmp_path

    def prepare(self) -> None:
        if len(self._target_path_to_tmp_path) == 0:
            raise TransactionError("Nothing staged for transaction")

        for target in self._target_path_to_tmp_path:
            if not target.exists():
                continue
            if not target.is_file():
                raise TransactionError(f"'{target.as_posix()}' not a file")

            registration_mtime = self._target_path_to_registration_mtime.get(
                target, None
            )
            if registration_mtime is None:
                continue
            current_mtime = target.stat().st_mtime_ns
            if registration_mtime != current_mtime:
                raise Exception(
                    f"The source '{target.as_posix()}' has been modified. The operation may not be safe."
                )

    def commit(self) -> None:
        for target, tmp in self._target_path_to_tmp_path.items():
            os.replace(tmp, target)
            self.register(target)

    def clear(self) -> None:
        for tmp_path in self._target_path_to_tmp_path.values():
            tmp_path.unlink(missing_ok=True)
        self._target_path_to_tmp_path.clear()
