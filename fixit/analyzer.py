"""Text file analyzer built on top of fixit's word utilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fixit import wordcount, wordtools

DEFAULT_TOP_N = 5
DEFAULT_WPM = 200


@dataclass(frozen=True)
class TextAnalysis:
    """Summary statistics for analyzed text or a ``.txt`` file."""

    words: int
    characters: int
    lines: int
    reading_time_minutes: int
    top_words: list[tuple[str, int]]
    wpm: int = DEFAULT_WPM
    source: Path | None = None


def analyze_text(
    text: str,
    *,
    top_n: int = DEFAULT_TOP_N,
    wpm: int = DEFAULT_WPM,
    source: Path | None = None,
) -> TextAnalysis:
    """Analyze a string and return counts, reading time, and top words.

    Args:
        text: The text content to analyze.
        top_n: Maximum number of most frequent words to include (at least 1).
        wpm: Reading speed in words per minute (positive integer).
        source: Optional source file path for display in formatted reports.

    Raises:
        ValueError: If ``text`` is not a string, ``top_n`` is not a positive
            integer, or ``wpm`` is not a positive integer.
    """
    if not isinstance(text, str):
        raise ValueError("text must be a string")  # noqa: TRY004
    if not isinstance(top_n, int) or isinstance(top_n, bool) or top_n < 1:
        raise ValueError("top_n must be a positive integer")

    reading_minutes = wordtools.reading_time(text, wpm=wpm)
    frequent_words = wordcount.top_words(text, n=top_n)

    return TextAnalysis(
        words=wordcount.count_words(text),
        characters=wordcount.count_chars(text),
        lines=wordcount.count_lines(text),
        reading_time_minutes=reading_minutes,
        top_words=frequent_words,
        wpm=wpm,
        source=source,
    )


def analyze_file(
    path: Path,
    *,
    top_n: int = DEFAULT_TOP_N,
    wpm: int = DEFAULT_WPM,
) -> TextAnalysis:
    """Read and analyze a UTF-8 ``.txt`` file.

    Raises:
        ValueError: If ``path`` does not exist, is not a file, does not have a
            ``.txt`` extension, cannot be read, or contains invalid UTF-8.
    """
    target = Path(path)
    if not target.exists():
        raise ValueError(f"Error: file not found '{target}'")
    if not target.is_file():
        raise ValueError(f"Error: path is not a file '{target}'")
    if target.suffix.lower() != ".txt":
        raise ValueError(
            f"Error: only .txt files are supported (got '{target.name}')"
        )

    try:
        text = target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Error: file is not valid UTF-8 text '{target}'") from exc
    except OSError as exc:
        raise ValueError(f"Error: cannot read file '{target}'") from exc

    return analyze_text(text, top_n=top_n, wpm=wpm, source=target)


def format_analysis(analysis: TextAnalysis) -> str:
    """Format a :class:`TextAnalysis` as a clean, readable CLI report."""
    lines: list[str] = [
        "Text Analysis Report",
        "--------------------",
    ]
    if analysis.source is not None:
        lines.append(f"File: {analysis.source.name}")

    lines.extend(
        [
            f"Words: {analysis.words}",
            f"Characters: {analysis.characters}",
            f"Lines: {analysis.lines}",
            (
                f"Estimated Reading Time: {analysis.reading_time_minutes} min "
                f"(at {analysis.wpm} wpm)"
            ),
            "",
            "Top Words:",
        ]
    )

    if not analysis.top_words:
        lines.append("  (none)")
    else:
        for rank, (word, count) in enumerate(analysis.top_words, start=1):
            lines.append(f"  {rank}. {word} ({count})")

    return "\n".join(lines)
