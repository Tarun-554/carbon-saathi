"""Command line: python -m carbon path/to/bill.jpg [--lang hi] [--json]"""

import argparse
import mimetypes
import sys
from pathlib import Path

import anthropic

from . import calculator, reader
from .prompts import LANGUAGES
from .reader import Bill, ReaderError


def main() -> int:
    p = argparse.ArgumentParser(prog="carbon", description="Estimate the carbon footprint of a bill or receipt.")
    p.add_argument("file", help="Photo, PDF or .txt of the bill (use - to read text from stdin)")
    p.add_argument("--lang", default="en", choices=sorted(LANGUAGES))
    p.add_argument("--json", action="store_true", help="Print the full result as JSON")
    args = p.parse_args()

    try:
        if args.file == "-":
            bill = Bill.from_text(sys.stdin.read())
        else:
            path = Path(args.file)
            bill = Bill(mimetypes.guess_type(path.name)[0] or "application/octet-stream", path.read_bytes(), path.name)
        fp = reader.analyze(bill, args.lang)
        print(fp.model_dump_json(indent=2) if args.json else calculator.footprint_to_markdown(fp))
    except (ReaderError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except anthropic.APIError as exc:
        print(f"Claude API error: {exc}", file=sys.stderr)
        return 1
    except TypeError as exc:
        if "auth" not in str(exc).lower():
            raise
        print("No Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
