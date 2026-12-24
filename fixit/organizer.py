"""Automatic file organizer helpers using pathlib and shutil."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

OTHER_CATEGORY = "Others"

CATEGORY_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "Images": (
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".svg",
        ".webp",
        ".ico",
        ".tiff",
        ".tif",
        ".heic",
    ),
    "Documents": (
        ".pdf",
        ".doc",
        ".docx",
        ".txt",
        ".rtf",
        ".odt",
        ".md",
        ".csv",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".epub",
    ),
    "Audio": (".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"),
    "Video": (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm"),
    "Archives": (".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"),
    "Code": (
        ".py",
        ".js",
        ".ts",
        ".jsx",
        ".tsx",
        ".java",
        ".c",
        ".cpp",
        ".h",
        ".hpp",
        ".cs",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".html",
        ".css",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".toml",
        ".sh",
        ".bat",
        ".sql",
    ),
    "Executables": (".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage"),
    "Fonts": (".ttf", ".otf", ".woff", ".woff2"),
}

EXTENSION_TO_CATEGORY: dict[str, str] = {
    ext: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for ext in extensions
}


@dataclass(frozen=True)
class MoveRecord:
    """Represents a single planned or completed file move."""

    source: Path
    destination: Path
    category: str
    renamed: bool = False


@dataclass
class OrganizeSummary:
    """Summary of an organize operation."""

    directory: Path
    dry_run: bool
    moves: list[MoveRecord] = field(default_factory=list)
    category_counts: dict[str, int] = field(default_factory=dict)
    skipped_count: int = 0

    @property
    def total_moved(self) -> int:
        """Return the number of files moved (or planned in dry-run mode)."""
        return len(self.moves)

    @property
    def renamed_count(self) -> int:
        """Return the number of files renamed to prevent overwriting."""
        return sum(1 for record in self.moves if record.renamed)


def get_category(path: Path) -> str:
    """Return the category folder name for ``path`` based on its extension.

    Matching is case-insensitive. Files without a recognized extension are
    placed in ``"Others"``.
    """
    return EXTENSION_TO_CATEGORY.get(path.suffix.lower(), OTHER_CATEGORY)


def unique_destination(dest: Path, reserved: set[Path] | None = None) -> Path:
    """Return a destination path that does not overwrite an existing file.

    If ``dest`` already exists (or is already present in ``reserved``), appends
    ``_1``, ``_2``, and so on before the file suffix until a free name is found.
    """
    taken = reserved if reserved is not None else set()
    candidate = dest
    counter = 1
    while candidate.exists() or candidate in taken:
        candidate = dest.with_name(f"{dest.stem}_{counter}{dest.suffix}")
        counter += 1
    return candidate


def organize_directory(
    directory: Path,
    dry_run: bool = False,
    include_hidden: bool = False,
) -> OrganizeSummary:
    """Organize top-level files in ``directory`` into category subfolders.

    Args:
        directory: Folder whose immediate files should be organized.
        dry_run: When ``True``, compute and return planned moves without
            creating folders or moving files.
        include_hidden: When ``True``, include dotfiles (names starting with ``.``).

    Returns:
        An :class:`OrganizeSummary` describing every planned or completed move.

    Raises:
        ValueError: If ``directory`` does not exist, is not a directory, or a
            target category name conflicts with an existing file.
    """
    target_dir = Path(directory)
    if not target_dir.exists():
        raise ValueError(f"Error: directory not found '{target_dir}'")
    if not target_dir.is_dir():
        raise ValueError(f"Error: path is not a directory '{target_dir}'")

    summary = OrganizeSummary(directory=target_dir, dry_run=dry_run)
    reserved: set[Path] = set()

    entries = sorted(target_dir.iterdir(), key=lambda p: p.name.lower())
    for item in entries:
        if item.is_symlink():
            summary.skipped_count += 1
            continue
        if not item.is_file():
            continue
        if not include_hidden and item.name.startswith("."):
            summary.skipped_count += 1
            continue

        category = get_category(item)
        category_dir = target_dir / category

        if (category_dir.exists() or category_dir.is_symlink()) and (
            not category_dir.is_dir()
        ):
            raise ValueError(
                f"Error: cannot create category folder '{category_dir}' "
                "because a file with that name exists"
            )

        desired = category_dir / item.name
        destination = unique_destination(desired, reserved=reserved)
        reserved.add(destination)
        renamed = destination.name != item.name

        summary.moves.append(
            MoveRecord(
                source=item,
                destination=destination,
                category=category,
                renamed=renamed,
            )
        )
        summary.category_counts[category] = summary.category_counts.get(category, 0) + 1

    if not dry_run:
        for record in summary.moves:
            record.destination.parent.mkdir(exist_ok=True)
            shutil.move(str(record.source), str(record.destination))

    return summary


def format_summary(summary: OrganizeSummary) -> str:
    """Format an :class:`OrganizeSummary` as human-readable CLI output."""
    lines: list[str] = []
    prefix = "[DRY RUN] " if summary.dry_run else "Moved: "

    if not summary.moves:
        empty_prefix = "[DRY RUN] " if summary.dry_run else ""
        lines.append(f"{empty_prefix}No files to organize.")
    else:
        for record in summary.moves:
            rel_dest = f"{record.category}/{record.destination.name}"
            note = " (renamed to avoid overwrite)" if record.renamed else ""
            lines.append(f"{prefix}{record.source.name} -> {rel_dest}{note}")

    lines.append("")
    heading = "Summary (dry run):" if summary.dry_run else "Summary:"
    lines.append(heading)

    for category in sorted(summary.category_counts):
        lines.append(f"  {category}: {summary.category_counts[category]}")

    total = summary.total_moved
    noun = "file" if total == 1 else "files"
    action = "would be moved" if summary.dry_run else "moved"
    total_line = f"  Total: {total} {noun} {action}"
    if summary.renamed_count:
        total_line += f" ({summary.renamed_count} renamed to avoid overwrite)"
    lines.append(total_line)

    if summary.skipped_count:
        skipped_noun = "item" if summary.skipped_count == 1 else "items"
        lines.append(f"  Skipped: {summary.skipped_count} {skipped_noun}")

    return "\n".join(lines)
