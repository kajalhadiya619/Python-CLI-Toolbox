import pytest

from fixit.analyzer import (
    DEFAULT_TOP_N,
    DEFAULT_WPM,
    analyze_file,
    analyze_text,
    format_analysis,
)
from fixit.cli import main


def test_analyze_text_basic():
    text = "Python is great.\nPython makes CLI tools easy!\nEasy python."
    result = analyze_text(text, top_n=3, wpm=200)

    assert result.words == 10
    assert result.lines == 3
    assert result.characters == len(text)
    assert result.reading_time_minutes == 1
    assert result.top_words == [("python", 3), ("easy", 2), ("is", 1)]
    assert result.wpm == 200
    assert result.source is None


def test_analyze_text_empty_and_whitespace():
    empty = analyze_text("")
    assert empty.words == 0
    assert empty.characters == 0
    assert empty.lines == 0
    assert empty.reading_time_minutes == 0
    assert empty.top_words == []

    spaces = analyze_text("   \t\n  ")
    assert spaces.words == 0
    assert spaces.reading_time_minutes == 0
    assert spaces.top_words == []


def test_analyze_text_custom_wpm_rounds_up():
    text = " ".join(["word"] * 201)
    assert analyze_text(text, wpm=200).reading_time_minutes == 2
    assert analyze_text("one two three four", wpm=2).reading_time_minutes == 2


def test_analyze_text_defaults():
    text = "one two three four five six"
    result = analyze_text(text)

    assert len(result.top_words) == DEFAULT_TOP_N
    assert result.wpm == DEFAULT_WPM


def test_analyze_text_invalid_text():
    with pytest.raises(ValueError, match="text must be a string"):
        analyze_text(None)  # type: ignore[arg-type]


@pytest.mark.parametrize("top_n", [0, -2, True, False, 1.5, "3"])
def test_analyze_text_invalid_top_n(top_n):
    with pytest.raises(ValueError, match="top_n must be a positive integer"):
        analyze_text("hello world", top_n=top_n)


@pytest.mark.parametrize("wpm", [0, -10, True, 1.5, "200"])
def test_analyze_text_invalid_wpm(wpm):
    with pytest.raises(ValueError, match="wpm must be a positive integer"):
        analyze_text("hello world", wpm=wpm)


def test_analyze_file_txt(tmp_path):
    sample = tmp_path / "notes.txt"
    sample.write_text("Hello world!\nHello Python.\n", encoding="utf-8")

    result = analyze_file(sample, top_n=2, wpm=100)

    assert result.source == sample
    assert result.words == 4
    assert result.lines == 2
    assert result.characters == len("Hello world!\nHello Python.\n")
    assert result.reading_time_minutes == 1
    assert result.top_words == [("hello", 2), ("world", 1)]


def test_analyze_file_uppercase_extension(tmp_path):
    sample = tmp_path / "README.TXT"
    sample.write_text("alpha beta alpha", encoding="utf-8")

    result = analyze_file(sample)
    assert result.words == 3
    assert result.top_words[0] == ("alpha", 2)


def test_analyze_file_missing(tmp_path):
    with pytest.raises(ValueError, match="file not found"):
        analyze_file(tmp_path / "missing.txt")


def test_analyze_file_is_directory(tmp_path):
    with pytest.raises(ValueError, match="not a file"):
        analyze_file(tmp_path)


@pytest.mark.parametrize("filename", ["doc.md", "report.pdf", "README"])
def test_analyze_file_rejects_non_txt(tmp_path, filename):
    file_path = tmp_path / filename
    file_path.write_text("some content", encoding="utf-8")

    with pytest.raises(ValueError, match=r"only \.txt files are supported"):
        analyze_file(file_path)


def test_analyze_file_invalid_utf8(tmp_path):
    sample = tmp_path / "bad.txt"
    sample.write_bytes(b"\xff\xfe\x00\x80")

    with pytest.raises(ValueError, match="not valid UTF-8"):
        analyze_file(sample)


def test_format_analysis_with_source_and_words(tmp_path):
    sample = tmp_path / "story.txt"
    sample.write_text("Cat dog cat bird.", encoding="utf-8")

    output = format_analysis(analyze_file(sample, top_n=2, wpm=150))

    assert "Text Analysis Report" in output
    assert "File: story.txt" in output
    assert "Words: 4" in output
    assert "Characters: 17" in output
    assert "Lines: 1" in output
    assert "Estimated Reading Time: 1 min (at 150 wpm)" in output
    assert "1. cat (2)" in output
    assert "2. dog (1)" in output


def test_format_analysis_without_source_and_empty_text():
    output = format_analysis(analyze_text(""))

    assert "File:" not in output
    assert "Words: 0" in output
    assert "Estimated Reading Time: 0 min (at 200 wpm)" in output
    assert "  (none)" in output


def test_cli_analyze_command(tmp_path, capsys):
    sample = tmp_path / "sample.txt"
    sample.write_text("apple banana apple\ncherry apple banana\n", encoding="utf-8")

    exit_code = main(["analyze", str(sample), "--top", "2", "--wpm", "2"])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "File: sample.txt" in out
    assert "Words: 6" in out
    assert "Lines: 2" in out
    assert "Estimated Reading Time: 3 min (at 2 wpm)" in out
    assert "1. apple (3)" in out
    assert "2. banana (2)" in out
    assert "cherry" not in out


def test_cli_analyze_missing_file_returns_one(tmp_path, capsys):
    exit_code = main(["analyze", str(tmp_path / "missing.txt")])
    err = capsys.readouterr().err

    assert exit_code == 1
    assert "file not found" in err


def test_cli_analyze_unsupported_extension_returns_one(tmp_path, capsys):
    sample = tmp_path / "notes.md"
    sample.write_text("# Heading\n", encoding="utf-8")

    exit_code = main(["analyze", str(sample)])
    err = capsys.readouterr().err

    assert exit_code == 1
    assert "only .txt files are supported" in err


def test_cli_analyze_invalid_options_return_one(tmp_path, capsys):
    sample = tmp_path / "notes.txt"
    sample.write_text("hello world", encoding="utf-8")

    assert main(["analyze", str(sample), "--top", "0"]) == 1
    assert "top_n must be a positive integer" in capsys.readouterr().err

    assert main(["analyze", str(sample), "--wpm", "0"]) == 1
    assert "wpm must be a positive integer" in capsys.readouterr().err


def test_cli_list_includes_analyze(capsys):
    exit_code = main(["list"])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "analyze: analyze a .txt file for counts, top words and reading time" in out
