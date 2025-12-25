from pathlib import Path
import argparse
import sys
from typing import Optional
import tabulate

from .. import api as api

from ..api.database import (
    SOURCES_LIST_DIR_NAME,
    SOURCES_LIST_FILE_NAME,
    DEFAULT_APT_DIR,
    Database,
)

ROOT_LOG_PATH = Path("/var/log/apt-source/source.log")
USER_LOG_PATH = Path.home() / ".local/share/apt-source/source.log"

FORMAT_ALIASES = {"frameless": "plain", "table": "github", "raw": None}


def slice_hash(hash: str) -> str:
    return hash[:5]


class HideOptions:
    def __init__(self, id, type, sign, uri, suite, components) -> None:
        self.id: bool = id
        self.type: bool = type
        self.sign: bool = sign
        self.uri: bool = uri
        self.suite: bool = suite
        self.components: bool = components

    @classmethod
    def parse(cls, opts: list[str]):
        return cls(
            id="id" in opts,
            type="type" in opts,
            sign="sign" in opts,
            uri="uri" in opts,
            suite="suite" in opts,
            components="components" in opts,
        )


def list_command(args: argparse.Namespace):
    data = api.Database()
    try:
        data.load()
    except Exception as e:
        sys.exit(f"error: error loading the list of sources: {str(e)}")

    hide_opts = HideOptions.parse(args.hide)

    format = FORMAT_ALIASES.get(args.format, None)
    if not format:
        entries: list[list[str]] = []
        for table in data.list_source_tables().values():
            for id, entry in table.list_all().items():
                if entry.enabled or args.all:
                    entries.append(
                        [entry.to_string()]
                        if hide_opts.id
                        else [entry.to_string(), f"# {slice_hash(id)}"]
                    )
        print(tabulate.tabulate(entries, tablefmt="plain"))
        return

    header: list[str] = []
    if not hide_opts.id:
        header.append("ID")
    if not hide_opts.type:
        header.append("Type")
    if not hide_opts.sign:
        header.append("Sign")
    if not hide_opts.uri:
        header.append("URI")
    if not hide_opts.suite:
        header.append("Suite")
    if not hide_opts.components:
        header.append("Components")
    entries: list[list[str]] = []
    if args.all:
        header.append("Enabled")
    for table in data.list_source_tables().values():
        for id, entry in table.list_all().items():
            if not (args.all or entry.enabled):
                continue
            entry_list = []
            if not hide_opts.id:
                entry_list.append(slice_hash(id))
            if not hide_opts.type:
                entry_list.append(entry.type)
            if not hide_opts.sign:
                entry_list.append(entry.sign if entry.sign else "")
            if not hide_opts.uri:
                entry_list.append(entry.uri)
            if not hide_opts.suite:
                entry_list.append(entry.suite)
            if not hide_opts.components:
                entry_list.append(", ".join(entry.components))
            if args.all:
                entry_list.append("True" if entry.enabled else "False")
            entries.append(entry_list)
    print(tabulate.tabulate(entries, headers=header, tablefmt=format))


def fix_command(args: argparse.Namespace):
    if not (DEFAULT_APT_DIR / SOURCES_LIST_FILE_NAME).exists():
        try:
            (DEFAULT_APT_DIR / SOURCES_LIST_FILE_NAME).touch()
        except Exception as e:
            sys.exit(f"{e}")

    for path in list((DEFAULT_APT_DIR / SOURCES_LIST_DIR_NAME).glob("*.list")) + [
        (DEFAULT_APT_DIR / SOURCES_LIST_FILE_NAME)
    ]:
        content = path.read_text().splitlines()
        needs_fix = False
        for i in range(len(content)):
            line = content[i].strip()
            if not line or line.startswith("#"):
                continue
            try:
                api.sources.Entry.from_string(line)
            except Exception:
                content[i] = ""
                needs_fix = True
        if needs_fix:
            try:
                path.write_text("\n".join(content))
            except Exception as e:
                sys.exit(f"{e}")


def find_helper(
    prefix_id: str, data: api.Database
) -> tuple[Path, api.sources.Table, str, api.sources.Entry]:
    results = []
    for path, table in data.list_source_tables().items():
        results += [
            (path, table, id, entry)
            for id, entry in table.list_all().items()
            if id.startswith(prefix_id)
        ]
    if len(results) == 0:
        sys.exit(f"Error: source with prefix ID '{prefix_id}' not found")
    elif len(results) > 1:
        sys.exit(f"Error: ambiguous prefix '{prefix_id}'")
    return results[0]


def toggle_helper(args: argparse.Namespace, value: bool):
    data = api.Database()
    data.load()

    _, _, _, entry = find_helper(args.id, data)
    entry.enabled = value
    try:
        data.save()
    except Exception as e:
        sys.exit(f"{e}")


def enable_command(args: argparse.Namespace):
    toggle_helper(args, True)


def disable_command(args: argparse.Namespace):
    toggle_helper(args, False)


def add_command(args: argparse.Namespace):
    try:
        entry = api.sources.Entry.from_string(args.source.strip())
    except Exception as e:
        sys.exit("Error: bad source format")

    data = api.Database()
    data.load()
    entry.enabled = args.enable
    data.add_source(entry)
    try:
        data.save()
    except Exception as e:
        sys.exit(f"{e}")


def remove_command(args: argparse.Namespace):
    data = api.Database()
    data.load()
    path, table, id, entry = find_helper(args.source, data)
    if path.name == SOURCES_LIST_FILE_NAME:
        table.remove(id)
    else:
        entry.enabled = False

    try:
        data.save()
    except Exception as e:
        sys.exit(f"{e}")


def show_command(args: argparse.Namespace):
    data = api.Database()
    data.load()
    path, table, id, entry = find_helper(args.source, data)
    result = [f"Type: {entry.type}"]
    if entry.sign is not None:
        result.append(f"Sign: {entry.sign}")
        vendor_entry = data.get_vendor(entry.sign)
        if vendor_entry:
            result.append(f"- Fingerprint: {vendor_entry.fingerprint}")
            result.append(f"- Name: {vendor_entry.name}")

    result += [
        f"URI: {entry.uri}",
        f"Suite: {entry.suite}",
        f"Components: {', '.join(entry.components)}",
    ]
    result.append(f"File system: {path.as_posix()}:{table.get_location(id)}")
    print("\n".join(result))


def sign_helper(data: Database, source_prefix_id: str, vendor_id: Optional[str]):
    try:
        _, _, source_id, _ = find_helper(source_prefix_id, data)
        data.sign(source_id, vendor_id)
        data.save()
    except Exception as e:
        sys.exit(f"{e}")


def sign_command(args: argparse.Namespace):
    data = api.Database()
    data.load()
    if not args.source_id:
        headers = ["ID", "Fingerprint", "Name"]
        entries: list[list[str]] = []
        for table in data.list_vendor_tables().values():
            for entry in table.list_all().values():
                entries.append([entry.id, entry.fingerprint, entry.name])
        print(tabulate.tabulate(entries, tablefmt="plain", headers=headers))
        sys.exit(0)

    if args.sign_id:
        sign_helper(data, args.source_id, args.sign_id)
        sys.exit(0)

    _, _, _, source = find_helper(args.source_id, data)
    if not source.sign:
        print("The source is not signed.")
        sys.exit(0)
    vendor = data.get_vendor(source.sign)
    if not vendor:
        sys.exit(f"Error: sign '{source.sign}'")
    print(f"ID: {vendor.id}\nFingerprint: {vendor.fingerprint}\nName: {vendor.name}")


def unsign_command(args: argparse.Namespace):
    data = api.Database()
    data.load()
    sign_helper(data, args.source_id, None)


def main():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(title="commands", dest="command", required=True)

    list_parser = subparsers.add_parser(
        "list", aliases=["ls"], help="List all repositories"
    )
    list_parser.add_argument(
        "--all", "-a", action="store_true", help="List inactive repositories too"
    )
    list_parser.add_argument(
        "--format",
        "-f",
        choices=("table", "frameless", "raw"),
        default="frameless",
        help="Output format (default: frameless)",
    )
    list_parser.add_argument(
        "--hide",
        "-H",
        choices=["id", "type", "sign", "uri", "suite", "components"],
        action="append",
        default=[],
        help="Hide column",
    )
    list_parser.set_defaults(function=list_command)

    show_parser = subparsers.add_parser("show", help="Show entry metadata")
    show_parser.add_argument("source", type=str, help="source")
    show_parser.set_defaults(function=show_command)

    enable_parser = subparsers.add_parser("enable", help="Enable source by ID")
    enable_parser.add_argument("id", type=str, help="ID of source")
    enable_parser.set_defaults(function=enable_command)

    disable_parser = subparsers.add_parser("disable", help="Disable source by ID")
    disable_parser.add_argument("id", type=str, help="ID of source")
    disable_parser.set_defaults(function=disable_command)

    add_parser = subparsers.add_parser(
        "add", help="Add new entry to main source file as disabled source"
    )
    add_parser.add_argument("source", type=str, help="source")
    add_parser.add_argument(
        "--enable", "-e", action="store_true", help="Enable new source"
    )
    add_parser.set_defaults(function=add_command)

    remove_parser = subparsers.add_parser(
        "remove", aliases=["rm"], help="Remove entry from main source file"
    )
    remove_parser.add_argument("source", type=str, help="source")
    remove_parser.set_defaults(function=remove_command)

    sign_parser = subparsers.add_parser("sign", help="Add sign to source by given ID")
    sign_parser.add_argument("source_id", type=str, nargs="?", help="source")
    sign_parser.add_argument("sign_id", type=str, nargs="?", help="source")
    sign_parser.set_defaults(function=sign_command)

    unsign_parser = subparsers.add_parser(
        "unsign", help="Remove sign from entry by given ID"
    )
    unsign_parser.add_argument("source_id", type=str, help="source")
    unsign_parser.set_defaults(function=unsign_command)

    fix_parser = subparsers.add_parser("fix", help="Fix sources deleting invalid lines")
    fix_parser.set_defaults(function=fix_command)

    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
