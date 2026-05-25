'''Command line entry point for logrot.'''
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .rotate import (
    DEFAULT_KEEP,
    DEFAULT_MAX_BYTES,
    DEFAULT_PATTERN,
    RotationResult,
    rotate_directory,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='logrot',
        description='Rotate nginx access logs by size and retain gzip archives.',
    )
    parser.add_argument('--dir', type=Path, required=True, help='directory containing nginx logs')
    parser.add_argument(
        '--max-bytes',
        type=int,
        default=DEFAULT_MAX_BYTES,
        help='rotate a log once it reaches this size in bytes',
    )
    parser.add_argument(
        '--keep',
        type=int,
        default=DEFAULT_KEEP,
        help='number of gzip archives to retain per log',
    )
    parser.add_argument('--pattern', default=DEFAULT_PATTERN, help='glob used to find log files')
    parser.add_argument('--dry-run', action='store_true', help='report planned changes only')
    return parser


def format_result(result: RotationResult, root: Path) -> list[str]:
    lines: list[str] = []
    for path in result.rotated:
        lines.append(f'rotated {path.relative_to(root)}')
    for path in result.removed:
        lines.append(f'removed {path.relative_to(root)}')
    for path in result.skipped:
        lines.append(f'skipped {path.relative_to(root)}')
    if result.dry_run and result.changed:
        lines.append('dry run: no files were changed')
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = rotate_directory(
            args.dir,
            max_bytes=args.max_bytes,
            keep=args.keep,
            pattern=args.pattern,
            dry_run=args.dry_run,
        )
    except (OSError, ValueError) as exc:
        print(f'logrot: {exc}', file=sys.stderr)
        return 2
    for line in format_result(result, args.dir):
        print(line)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
