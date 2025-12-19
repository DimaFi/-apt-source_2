from apt_source.logging import setup_logging
from apt_source.sources import Table, Entry
import logging
from pathlib import Path
import os
import argparse
import sys
import tabulate
from apt_source.sources.table import (
    SOURCES_LIST_DIR_NAME,
    SOURCES_LIST_FILE_NAME,
    DEFAULT_APT_DIR,
)
from apt_source import vendors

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
    table = Table()
    try:
        table.load()
    except Exception as e:
        sys.exit(f"error: error loading the list of sources: {str(e)}")

    hide_opts = HideOptions.parse(args.hide)

    format = FORMAT_ALIASES[args.format]
    if not format:
        entries: list[list[str]] = []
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
                Entry.from_string(line)
            except Exception:
                content[i] = ""
                needs_fix = True
        if needs_fix:
            try:
                path.write_text("\n".join(content))
            except Exception as e:
                sys.exit(f"{e}")


def find_helper(prefix_id: str, table):
    results = [
        (id, entry)
        for id, entry in table.list_all().items()
        if id.startswith(prefix_id)
    ]
    if len(results) == 0:
        sys.exit(f"Error: source with prefix ID '{prefix_id}' not found")
    elif len(results) > 1:
        sys.exit(f"Error: ambiguous prefix '{prefix_id}'")
    return results[0]


def toggle_helper(args: argparse.Namespace, value: bool):
    table = Table()
    table.load()

    _, entry = find_helper(args.id, table)
    entry.enabled = value
    try:
        table.save()
    except Exception as e:
        sys.exit(f"{e}")


def enable_command(args: argparse.Namespace):
    toggle_helper(args, True)


def disable_command(args: argparse.Namespace):
    toggle_helper(args, False)


def add_command(args: argparse.Namespace):
    try:
        entry = Entry.from_string(args.source.strip())
    except Exception as e:
        sys.exit("Error: bad source format")

    table = Table()
    table.load()
    entry.enabled = args.enable
    table.add(entry)
    try:
        table.save()
    except Exception as e:
        sys.exit(f"{e}")


def remove_command(args: argparse.Namespace):
    table = Table()
    table.load()
    id, entry = find_helper(args.source, table)
    loc = table.get_location(id)
    if loc is not None:
        if loc.file.name == SOURCES_LIST_FILE_NAME:
            table.remove(id)
        else:
            entry.enabled = False
    else:
        entry.enabled = False

    try:
        table.save()
    except Exception as e:
        sys.exit(f"{e}")


def show_command(args: argparse.Namespace):
    table = Table()
    table.load()
    id, entry = find_helper(args.source, table)
    result = [f"Type: {entry.type}"]
    if entry.sign is not None:
        result.append(f"Sign: {entry.sign}")
        try:
            vendor_table = vendors.Table()
            vendor_table.load()
            vendor_entry = vendor_table.get(entry.sign)
            if vendor_entry:
                result.append(f"- Fingerprint: {vendor_entry.fingerprint}")
                result.append(f"- Name: {vendor_entry.name}")
        except Exception:
            pass

    result += [
        f"URI: {entry.uri}",
        f"Suite: {entry.suite}",
        f"Components: {', '.join(entry.components)}",
    ]
    loc = table.get_location(id)
    if loc is not None:
        result.append(f"File system: {loc.file}:{loc.line_number}")
    print("\n".join(result))


def main():
    setup_logging(ROOT_LOG_PATH if os.geteuid() == 0 else USER_LOG_PATH)
    logger = logging.getLogger(__name__)
    logger.info(f"Process started: {os.getpid()}")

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

    fix_parser = subparsers.add_parser("fix", help="Fix sources deleting invalid lines")
    fix_parser.set_defaults(function=fix_command)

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

    show_parser = subparsers.add_parser("show", help="Show entry metadata")
    show_parser.add_argument("source", type=str, help="source")
    show_parser.set_defaults(function=show_command)

    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
