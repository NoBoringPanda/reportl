"""Replay one chart's input columns with bounded working memory."""

import sqlite3
from array import array
from collections.abc import Generator, Iterable, Iterator
from contextlib import ExitStack, closing, contextmanager
from itertools import chain, pairwise, zip_longest
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol, cast


class Column(Protocol):
    def __len__(self) -> int: ...
    def __iter__(self) -> Iterator[float]: ...


class _Numbers:
    """A file per column allows independent scans, even of the same column."""

    def __init__(self, path: Path, values: Iterable[float], name: str):
        self.path = path
        self.size = 0
        block = array("d")
        with path.open("wb") as file:
            for item in values:
                try:
                    value = float(item)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(f"{name} requires numeric values") from exc
                if not isfinite(value):
                    raise ValueError(f"{name} requires nonempty, finite values")
                block.append(value)
                self.size += 1
                if len(block) == 8192:
                    block.tofile(file)
                    del block[:]
            block.tofile(file)
        if not self.size:
            raise ValueError(f"{name} requires nonempty, finite values")

    def __len__(self) -> int:
        return self.size

    def __iter__(self) -> Iterator[float]:
        with self.path.open("rb") as file:
            while data := file.read(65536):
                yield from array("d", data)


@contextmanager
def _index() -> Generator[sqlite3.Connection, None, None]:
    # An empty filename opens a private, automatically removed database.
    with closing(sqlite3.connect("")) as db:
        db.execute("PRAGMA cache_size=-512")
        yield db


class Categories:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        db.execute("CREATE TABLE labels (label TEXT UNIQUE)")

    def __iter__(self) -> Iterator[str]:
        for (label,) in self.db.execute("SELECT label FROM labels ORDER BY rowid"):
            yield label

    def add(self, labels: Iterable[str]) -> int:
        try:
            cursor = self.db.executemany(
                "INSERT INTO labels VALUES (?)", ((str(x),) for x in labels)
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("Bar categories must be unique") from exc
        return cursor.rowcount


class ChartStore:
    """Store columns and share a single pass over reused input iterators."""

    def __init__(self, folder: Path, resources: ExitStack):
        self.folder = folder
        self.resources = resources
        # Hold the original inputs alongside their columns so identity keys
        # stay valid even when a temporary iterator is exhausted.
        self._columns: dict[int, tuple[Iterable[float], Column]] = {}
        self._label_inputs: dict[int, Iterable[float] | Iterable[str]] = {}
        self._categories: Categories | None = None
        self._positions: Column | None = None

    def bar_coordinates(
        self, values: Iterable[float] | Iterable[str]
    ) -> tuple[Column, Categories | None]:
        """Resolve a shared iterator before inspecting its first coordinate."""
        key = id(values)
        if key in self._columns:
            return self._columns[key][1], None
        if key not in self._label_inputs:
            items = iter(values)
            try:
                first = next(items)
            except StopIteration:
                raise ValueError("x requires nonempty, finite values") from None
            if not isinstance(first, str):
                path = self.folder / str(len(self._columns))
                column = _Numbers(
                    path, chain((first,), cast(Iterable[float], items)), "x"
                )
                self._columns[key] = (cast(Iterable[float], values), column)
                return column, None

            def labels() -> Iterator[str]:
                yield first
                for item in items:
                    if not isinstance(item, str):
                        raise TypeError(
                            "Cannot mix numeric and categorical x coordinates"
                        )
                    yield str(item)

            if self._categories is None:
                self._categories = Categories(self.resources.enter_context(_index()))
                size = self._categories.add(labels())
                self._positions = self.numbers(range(size), "x")
            elif any(a != b for a, b in zip_longest(labels(), self._categories)):
                raise ValueError("Use the same categories for all bar series")
            self._label_inputs[key] = values
        assert self._positions is not None
        return self._positions, self._categories

    def numbers(self, values: Iterable[float], name: str) -> Column:
        if isinstance(values, str):
            raise TypeError(
                f"{name} requires numeric values or a DataFrame column with data="
            )
        key = id(values)
        if key not in self._columns:
            path = self.folder / str(len(self._columns))
            self._columns[key] = (values, _Numbers(path, values, name))
        return self._columns[key][1]


@contextmanager
def chart_store() -> Generator[ChartStore, None, None]:
    with TemporaryDirectory() as folder, ExitStack() as resources:
        yield ChartStore(Path(folder), resources)


def bar_gap(coords: Iterable[float], log: bool, streaming: bool) -> float:
    """Compute global spacing without keeping all distinct coordinates in RAM."""

    def spacing(ordered: Iterable[float]) -> float:
        values = iter(ordered)
        first = next(values)
        gap = min((b - a for a, b in pairwise(chain((first,), values))), default=1.0)
        return min(gap, 2 * first) if log else gap

    if not streaming:
        return spacing(sorted(set(coords)))
    with _index() as db:
        db.execute("CREATE TABLE coords (x REAL PRIMARY KEY) WITHOUT ROWID")
        db.executemany(
            "INSERT OR IGNORE INTO coords VALUES (?)", ((x,) for x in coords)
        )
        return spacing(x for (x,) in db.execute("SELECT x FROM coords ORDER BY x"))
