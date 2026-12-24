from pathlib import Path

import pytest

from fixit.cli import main
from fixit.organizer import (
    OTHER_CATEGORY,
    format_summary,
    get_category,
    organize_directory,
    unique_destination,
)


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("photo.jpg", "Images"),
        ("BANNER.PNG", "Images"),
        ("report.pdf", "Documents"),
        ("notes.txt", "Documents"),
        ("song.mp3", "Audio"),
        ("movie.MP4", "Video"),
        ("backup.zip", "Archives"),
        ("script.py", "Code"),
        ("installer.exe", "Executables"),
        ("font.woff2", "Fonts"),
        ("data.unknownext", OTHER_CATEGORY),
        ("README", OTHER_CATEGORY),
    ],
)
def test_get_category(filename, expected):
    assert get_category(Path(filename)) == expected


def test_unique_destination_no_conflict(tmp_path):
    dest = tmp_path / "photo.jpg"
    assert unique_destination(dest) == dest


def test_unique_destination_avoids_existing_files(tmp_path):
    (tmp_path / "photo.jpg").write_text("existing", encoding="utf-8")
    (tmp_path / "photo_1.jpg").write_text("existing 1", encoding="utf-8")

    result = unique_destination(tmp_path / "photo.jpg")
    assert result == tmp_path / "photo_2.jpg"


def test_unique_destination_respects_reserved_set(tmp_path):
    dest = tmp_path / "notes.txt"
    reserved = {dest, tmp_path / "notes_1.txt"}

    assert unique_destination(dest, reserved=reserved) == tmp_path / "notes_2.txt"


def test_organize_directory_moves_files_into_category_folders(tmp_path):
    (tmp_path / "pic.png").write_text("img", encoding="utf-8")
    (tmp_path / "doc.pdf").write_text("pdf", encoding="utf-8")
    (tmp_path / "app.py").write_text("print(1)", encoding="utf-8")
    (tmp_path / "misc.xyz").write_text("other", encoding="utf-8")

    summary = organize_directory(tmp_path)

    assert summary.dry_run is False
    assert summary.total_moved == 4
    assert summary.renamed_count == 0
    assert summary.category_counts == {
        "Images": 1,
        "Documents": 1,
        "Code": 1,
        "Others": 1,
    }
    assert (tmp_path / "Images" / "pic.png").read_text(encoding="utf-8") == "img"
    assert (tmp_path / "Documents" / "doc.pdf").read_text(encoding="utf-8") == "pdf"
    assert (tmp_path / "Code" / "app.py").read_text(encoding="utf-8") == "print(1)"
    assert (tmp_path / "Others" / "misc.xyz").read_text(encoding="utf-8") == "other"
    # Unused category folders must not be created.
    assert not (tmp_path / "Audio").exists()
    assert not (tmp_path / "Video").exists()


def test_organize_directory_dry_run_makes_no_changes(tmp_path):
    source = tmp_path / "photo.jpg"
    source.write_text("img", encoding="utf-8")

    summary = organize_directory(tmp_path, dry_run=True)

    assert summary.dry_run is True
    assert summary.total_moved == 1
    assert summary.category_counts == {"Images": 1}
    assert source.exists()
    assert not (tmp_path / "Images").exists()


def test_organize_directory_prevents_overwrite(tmp_path):
    images = tmp_path / "Images"
    images.mkdir()
    existing = images / "photo.jpg"
    existing.write_text("old content", encoding="utf-8")

    incoming = tmp_path / "photo.jpg"
    incoming.write_text("new content", encoding="utf-8")

    summary = organize_directory(tmp_path)

    assert summary.total_moved == 1
    assert summary.renamed_count == 1
    assert existing.read_text(encoding="utf-8") == "old content"
    assert (images / "photo_1.jpg").read_text(encoding="utf-8") == "new content"
    assert not incoming.exists()


def test_organize_directory_dry_run_reports_rename_on_conflict(tmp_path):
    images = tmp_path / "Images"
    images.mkdir()
    (images / "photo.jpg").write_text("old", encoding="utf-8")
    (tmp_path / "photo.jpg").write_text("new", encoding="utf-8")

    summary = organize_directory(tmp_path, dry_run=True)

    assert summary.renamed_count == 1
    assert summary.moves[0].destination == images / "photo_1.jpg"
    assert (tmp_path / "photo.jpg").exists()
    assert not (images / "photo_1.jpg").exists()


def test_organize_directory_skips_hidden_and_subdirectories(tmp_path):
    hidden = tmp_path / ".secret.txt"
    hidden.write_text("hidden", encoding="utf-8")
    subdir = tmp_path / "existing_folder"
    subdir.mkdir()
    nested = subdir / "nested.jpg"
    nested.write_text("nested", encoding="utf-8")

    summary = organize_directory(tmp_path)

    assert summary.total_moved == 0
    assert summary.skipped_count == 1
    assert hidden.exists()
    assert nested.exists()


def test_organize_directory_include_hidden(tmp_path):
    hidden = tmp_path / ".notes.txt"
    hidden.write_text("hidden", encoding="utf-8")

    summary = organize_directory(tmp_path, include_hidden=True)

    assert summary.total_moved == 1
    assert summary.skipped_count == 0
    assert (tmp_path / "Documents" / ".notes.txt").exists()


def test_organize_directory_empty_folder(tmp_path):
    summary = organize_directory(tmp_path)
    assert summary.total_moved == 0
    assert summary.category_counts == {}
    assert "No files to organize." in format_summary(summary)


def test_organize_directory_missing_path_raises_value_error(tmp_path):
    missing = tmp_path / "does_not_exist"
    with pytest.raises(ValueError, match="directory not found"):
        organize_directory(missing)


def test_organize_directory_file_path_raises_value_error(tmp_path):
    file_path = tmp_path / "file.txt"
    file_path.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="not a directory"):
        organize_directory(file_path)


def test_organize_directory_category_conflicts_with_file(tmp_path):
    (tmp_path / "Images").write_text("not a folder", encoding="utf-8")
    (tmp_path / "photo.jpg").write_text("img", encoding="utf-8")

    with pytest.raises(ValueError, match="cannot create category folder"):
        organize_directory(tmp_path)


def test_organize_directory_category_conflict_prevents_partial_moves(tmp_path):
    doc = tmp_path / "a.txt"
    doc.write_text("doc", encoding="utf-8")
    conflict = tmp_path / "Images"
    conflict.write_text("not a folder", encoding="utf-8")
    photo = tmp_path / "photo.jpg"
    photo.write_text("img", encoding="utf-8")
    audio = tmp_path / "z.mp3"
    audio.write_text("song", encoding="utf-8")

    with pytest.raises(ValueError, match="cannot create category folder"):
        organize_directory(tmp_path)

    assert doc.read_text(encoding="utf-8") == "doc"
    assert conflict.read_text(encoding="utf-8") == "not a folder"
    assert photo.read_text(encoding="utf-8") == "img"
    assert audio.read_text(encoding="utf-8") == "song"
    assert not (tmp_path / "Documents").exists()
    assert not (tmp_path / "Others").exists()
    assert not (tmp_path / "Audio").exists()


def test_organize_directory_others_conflict_prevents_partial_moves(tmp_path):
    doc = tmp_path / "a.txt"
    doc.write_text("doc", encoding="utf-8")
    others = tmp_path / "Others"
    others.write_text("not a folder", encoding="utf-8")

    with pytest.raises(ValueError, match="cannot create category folder"):
        organize_directory(tmp_path)

    assert doc.read_text(encoding="utf-8") == "doc"
    assert others.read_text(encoding="utf-8") == "not a folder"
    assert not (tmp_path / "Documents").exists()


def test_organize_directory_dry_run_category_conflict_raises(tmp_path):
    conflict = tmp_path / "Images"
    conflict.write_text("not a folder", encoding="utf-8")
    photo = tmp_path / "photo.jpg"
    photo.write_text("img", encoding="utf-8")

    with pytest.raises(ValueError, match="cannot create category folder"):
        organize_directory(tmp_path, dry_run=True)

    assert conflict.read_text(encoding="utf-8") == "not a folder"
    assert photo.read_text(encoding="utf-8") == "img"


def test_organize_directory_unneeded_category_named_file_moves_to_others(tmp_path):
    (tmp_path / "Images").write_text("just a file", encoding="utf-8")

    summary = organize_directory(tmp_path)

    assert summary.total_moved == 1
    assert summary.category_counts == {"Others": 1}
    assert (tmp_path / "Others" / "Images").read_text(encoding="utf-8") == "just a file"


def test_cli_organize_category_conflict_returns_one(tmp_path, capsys):
    conflict = tmp_path / "Images"
    conflict.write_text("not a folder", encoding="utf-8")
    photo = tmp_path / "photo.jpg"
    photo.write_text("img", encoding="utf-8")

    exit_code = main(["organize", str(tmp_path)])
    err = capsys.readouterr().err

    assert exit_code == 1
    assert "cannot create category folder" in err
    assert conflict.read_text(encoding="utf-8") == "not a folder"
    assert photo.read_text(encoding="utf-8") == "img"
    assert not (tmp_path / "Others").exists()


def test_format_summary_dry_run_and_renamed(tmp_path):
    images = tmp_path / "Images"
    images.mkdir()
    (images / "a.jpg").write_text("old", encoding="utf-8")
    (tmp_path / "a.jpg").write_text("new", encoding="utf-8")

    output = format_summary(organize_directory(tmp_path, dry_run=True))

    assert "[DRY RUN] a.jpg -> Images/a_1.jpg (renamed to avoid overwrite)" in output
    assert "Summary (dry run):" in output
    assert "Images: 1" in output
    assert "Total: 1 file would be moved (1 renamed to avoid overwrite)" in output


def test_cli_organize_command(tmp_path, capsys):
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "pic.jpg").write_text("img", encoding="utf-8")

    exit_code = main(["organize", str(tmp_path)])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert (tmp_path / "Documents" / "notes.txt").exists()
    assert (tmp_path / "Images" / "pic.jpg").exists()
    assert "Summary:" in out
    assert "Total: 2 files moved" in out


def test_cli_organize_dry_run(tmp_path, capsys):
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")

    exit_code = main(["organize", str(tmp_path), "--dry-run"])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert (tmp_path / "notes.txt").exists()
    assert not (tmp_path / "Documents").exists()
    assert "[DRY RUN]" in out
    assert "would be moved" in out


def test_cli_organize_missing_directory_returns_one(tmp_path, capsys):
    exit_code = main(["organize", str(tmp_path / "missing")])
    err = capsys.readouterr().err

    assert exit_code == 1
    assert "directory not found" in err


def test_cli_list_includes_organize(capsys):
    exit_code = main(["list"])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "organize: organize files in a directory by extension" in out
