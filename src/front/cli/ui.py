"""UserInterface: parses input, runs the matching Command, prints the result or a friendly error.

Knows nothing about SQL, pandas or files, only the Command protocol.
"""

import argparse
import shlex
from collections.abc import Callable, Sequence

from domain.models import BasketError
from infrastructure.observability.activity_log import ActivityLogger

from .commands import Command, Output


class UserInterface:
    def __init__(
        self,
        commands: Sequence[Command],
        logger: ActivityLogger,
        out: Output = print,
        read: Callable[[str], str] = input,
    ) -> None:
        self._commands = {c.name: c for c in commands}
        self._log, self._out, self._read = logger, out, read
        self._parser = self._build_parser(commands)

    @staticmethod
    def _build_parser(commands: Sequence[Command]) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="basket", description="Supermarket basket management"
        )
        sub = parser.add_subparsers(dest="command", metavar="COMMAND")
        for c in commands:
            c.configure(sub.add_parser(c.name, help=c.help, description=c.help))
        sub.add_parser(
            "shell",
            help="interactive prompt; type commands without the 'basket' prefix",
        )
        return parser

    def run(self, argv: Sequence[str]) -> int:
        """Run one command line. Returns a process exit code."""
        try:
            args = self._parser.parse_args(list(argv))
        except SystemExit as exc:  # argparse already printed usage / help
            return int(exc.code or 0)
        if args.command is None:
            self._parser.print_help()
            return 0
        if args.command == "shell":
            return self._shell()
        try:
            self._commands[args.command].run(args, self._out)
            return 0
        except (BasketError, ValueError, FileNotFoundError) as exc:
            self._log.error(args.command, error=str(exc))
            self._out(f"error: {exc}")
            return 1

    def _shell(self) -> int:
        self._out(
            "Basket management. Commands: "
            + ", ".join(self._commands)
            + ". 'help' or 'quit'."
        )
        while True:
            try:
                line = self._read("basket> ").strip()
            except (EOFError, KeyboardInterrupt):
                return 0
            if line in ("quit", "exit"):
                return 0
            if line == "shell":
                continue
            try:
                self.run(shlex.split("--help" if line == "help" else line))
            except ValueError as exc:  # e.g. unbalanced quote
                self._out(f"error: {exc}")
