"""Private source file for one streaming report."""

from collections.abc import Iterable
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from types import GeneratorType
from typing import IO
from weakref import finalize

BUFFER_SIZE = 64 * 1024


class SourceStream:
    """Stage UTF-8 fragments until the caller publishes the completed file."""

    def __init__(self, directory: Path) -> None:
        self.file = NamedTemporaryFile(  # noqa: SIM115 - owned until publication or close()
            mode="w+b", dir=directory, buffering=BUFFER_SIZE, delete=False
        )
        self.path = Path(self.file.name)
        self._cleanup = finalize(self, self._discard, self.file, self.path)

    @staticmethod
    def _discard(file: IO[bytes], path: Path) -> None:
        try:
            file.close()
        finally:
            path.unlink(missing_ok=True)

    def close(self) -> None:
        self._cleanup()

    def check_open(self) -> None:
        if self.file.closed:
            raise RuntimeError("The streaming report is closed")

    def write(self, fragments: Iterable[str]) -> None:
        try:
            self._write(fragments)
        finally:
            # Release suspended chart iterators and their scratch files
            # even if a failed disk write leaves a traceback alive.
            if isinstance(fragments, GeneratorType):
                fragments.close()

    def _write(self, fragments: Iterable[str]) -> None:
        for fragment in fragments:
            if not isinstance(fragment, str):
                raise TypeError("Typst fragments must be strings")
            if len(fragment) <= BUFFER_SIZE:
                self.file.write(fragment.encode("utf-8"))
            else:
                for start in range(0, len(fragment), BUFFER_SIZE):
                    self.file.write(
                        fragment[start : start + BUFFER_SIZE].encode("utf-8")
                    )

    def insert(self, offset: int, fragments: Iterable[str]) -> None:
        """Insert late content without loading the prefix or body into memory."""
        self.check_open()
        self.file.seek(0)
        target = SourceStream(self.path.parent)
        try:
            while offset:
                chunk = self.file.read(min(offset, BUFFER_SIZE))
                if not chunk:
                    raise OSError("Truncated temporary report")
                target.file.write(chunk)
                offset -= len(chunk)
            target.write(fragments)
            copyfileobj(self.file, target.file, BUFFER_SIZE)
            self.file.close()
            target.file.close()
            target.path.replace(self.path)
        finally:
            target.close()
