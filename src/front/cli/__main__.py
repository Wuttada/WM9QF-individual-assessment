import sys

from application.bootstrap import build_ui


def main(argv: list[str] | None = None) -> int:
    return build_ui().run(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    raise SystemExit(main())
