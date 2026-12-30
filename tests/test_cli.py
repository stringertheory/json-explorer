import json
import sys

import pytest

from json_explorer.cli import main


@pytest.fixture
def run_cli(monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["json-explorer", "-n", *args])
        main()
        return capsys.readouterr().out

    return run


@pytest.mark.parametrize(
    "documents",
    [
        [["first", "second"]],
        [{"name": "café"}, {"name": "tea"}, {"extra": True}],
    ],
)
def test_json_files_match_json_lines(run_cli, tmp_path, documents):
    paths = []
    for i, document in enumerate(documents):
        path = tmp_path / f"response {i}.json"
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")
        paths.append(str(path))

    lines = tmp_path / "responses.jsonl"
    lines.write_text("\n".join(map(json.dumps, documents)), encoding="utf-8")
    report = run_cli("--json", *paths)
    assert report.startswith("<!doctype html>")
    assert report == run_cli(str(lines))


@pytest.mark.parametrize(
    "args",
    [
        ["--json"],
        ["--example", "--json", "a.json"],
        ["data.jsonl", "--json", "a.json"],
    ],
)
def test_json_requires_files_and_excludes_other_inputs(run_cli, args):
    with pytest.raises(SystemExit) as error:
        run_cli(*args)
    assert error.value.code == 2


def test_invalid_json_identifies_the_file(run_cli, tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text("{}", encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{}\n{}", encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        run_cli("--json", str(good), str(bad))
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "bad.json" in captured.err
    assert "Extra data" in captured.err
