'''Core rotation primitives for nginx access logs.'''
from __future__ import annotations

import gzip
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_KEEP = 7
DEFAULT_PATTERN = '*.log'
CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class RotationResult:
    '''Summary of one rotation pass.'''

    rotated: tuple[Path, ...] = ()
    removed: tuple[Path, ...] = ()
    skipped: tuple[Path, ...] = ()
    dry_run: bool = False

    @property
    def changed(self) -> bool:
        '''Return true when the pass would alter the filesystem.'''
        return bool(self.rotated or self.removed)


def _timestamp(now: datetime | None = None) -> str:
    moment = now or datetime.now(timezone.utc)
    return moment.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def _archive_path(source: Path, stamp: str, existing: set[Path]) -> Path:
    candidate = source.with_name(f'{source.name}.{stamp}.gz')
    if candidate not in existing:
        return candidate
    counter = 1
    while True:
        candidate = source.with_name(f'{source.name}.{stamp}.{counter}.gz')
        if candidate not in existing:
            return candidate
        counter += 1


def _compress(source: Path, destination: Path, dry_run: bool) -> None:
    if dry_run:
        return
    with source.open('rb') as reader, gzip.open(destination, 'wb') as writer:
        while chunk := reader.read(CHUNK_SIZE):
            writer.write(chunk)
    source.write_bytes(b'')


def _archives_for(source: Path) -> list[Path]:
    prefix = f'{source.name}.'
    return sorted(
        path
        for path in source.parent.iterdir()
        if path.is_file() and path.name.startswith(prefix) and path.name.endswith('.gz')
    )


def _prune(
    source: Path,
    keep: int,
    dry_run: bool,
    pending: Path | None = None,
) -> tuple[Path, ...]:
    archives = _archives_for(source)
    if pending is not None and pending not in archives:
        archives.append(pending)
        archives.sort()
    doomed = archives if keep == 0 else archives[:-keep] if len(archives) > keep else []
    if not dry_run:
        for archive in doomed:
            archive.unlink(missing_ok=True)
    return tuple(doomed)


def rotate_file(
    path: Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    keep: int = DEFAULT_KEEP,
    *,
    dry_run: bool = False,
    now: datetime | None = None,
) -> RotationResult:
    '''Rotate one log file when its size reaches max_bytes.'''
    if max_bytes <= 0:
        raise ValueError('max_bytes must be greater than zero')
    if keep < 0:
        raise ValueError('keep must be zero or greater')
    if not path.is_file():
        raise FileNotFoundError(f'not a file: {path}')
    if path.stat().st_size < max_bytes:
        return RotationResult(skipped=(path,), dry_run=dry_run)
    existing = set(path.parent.iterdir())
    destination = _archive_path(path, _timestamp(now), existing)
    _compress(path, destination, dry_run)
    removed = _prune(path, keep, dry_run, destination)
    return RotationResult(rotated=(destination,), removed=removed, dry_run=dry_run)


def rotate_directory(
    directory: Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    keep: int = DEFAULT_KEEP,
    pattern: str = DEFAULT_PATTERN,
    *,
    dry_run: bool = False,
    now: datetime | None = None,
) -> RotationResult:
    '''Rotate every matching regular file in directory.'''
    if max_bytes <= 0:
        raise ValueError('max_bytes must be greater than zero')
    if keep < 0:
        raise ValueError('keep must be zero or greater')
    root = Path(directory)
    if not root.is_dir():
        raise NotADirectoryError(f'not a directory: {root}')
    rotated: list[Path] = []
    removed: list[Path] = []
    skipped: list[Path] = []
    for path in sorted(root.glob(pattern)):
        if not path.is_file():
            continue
        result = rotate_file(path, max_bytes, keep, dry_run=dry_run, now=now)
        rotated.extend(result.rotated)
        removed.extend(result.removed)
        skipped.extend(result.skipped)
    return RotationResult(tuple(rotated), tuple(removed), tuple(skipped), dry_run)
