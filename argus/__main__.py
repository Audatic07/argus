"""Enable `python -m argus ...` as an alias for the `argus` console script."""

from argus.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
