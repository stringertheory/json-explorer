from pathlib import Path

import bs4
import pytest

from json_explorer.cli import jsonl_iterator
from json_explorer.explore import INDEX, Node, TripleCounter

FIXTURE_DIR = Path(__file__).parent.resolve() / "data"


@pytest.fixture
def example1():
    objects = jsonl_iterator(FIXTURE_DIR / "example1.jsonl")
    return TripleCounter.from_objects(objects)


@pytest.fixture
def example1_render(example1):
    return example1.html()


@pytest.fixture
def example1_soup(example1_render):
    return bs4.BeautifulSoup(example1_render, features="html.parser")


def test_counts_simple(example1):
    # only one type seen for "refresh"
    refresh_types = example1[("refresh",)]
    assert len(refresh_types) == 1

    # the type seen is an int
    assert refresh_types.get("int")

    # only one unique integer value seen
    refresh_int_values = refresh_types["int"]
    assert len(refresh_int_values) == 1

    # the value was always 20, and it was seen three times
    assert refresh_int_values.get(20) == 3


def test_counts_medium(example1):
    # only one type seen for d.rows[*].id
    row_id_types = example1[("d", "rows", INDEX, "id")]
    assert len(row_id_types) == 1

    # the type seen is an int
    assert row_id_types.get("int")

    # there were 89 different unique int values
    row_id_int_values = row_id_types["int"]
    assert len(row_id_int_values) == 89

    # the value 3490233 occurs once
    assert row_id_int_values.get(3490233) == 1


def test_counts_complicated(example1):
    # three different types seen for d.rows[*].stream
    row_stream_types = example1[("d", "rows", INDEX, "stream")]
    assert len(row_stream_types) == 3

    # the types seen are null, object, and array
    assert row_stream_types.get("NoneType")
    assert row_stream_types.get("dict")
    assert row_stream_types.get("list")

    # null occurred 61 times
    assert row_stream_types["NoneType"][None] == 61

    # when it was an array, it was always empty
    row_stream_list_lengths = row_stream_types["list"]
    assert len(row_stream_list_lengths) == 1
    assert row_stream_list_lengths.get(0)

    # when stream was an object, it had between 2 and 7 properties
    row_stream_dict_lengths = row_stream_types["dict"]
    assert min(row_stream_dict_lengths) == 2
    assert max(row_stream_dict_lengths) == 7


def test_render_simple(example1_render):
    assert example1_render.startswith("<!doctype html>")


def test_document_tree(example1_soup):
    # tree exists
    ul = example1_soup.find("ul", {"class": "tree"})
    assert ul

    # has only one root element
    li_list = ul.find_all("li", recursive=False)
    assert len(li_list) == 1

    # this example has three objects, each always with exactly three
    # properties
    root = li_list[0]
    root_text = root.find("summary").find("span", {"class": "type"}).text
    assert root_text == "object 3, always 3 properties"
    assert len(root.find("ul").find_all("li", recursive=False)) == 3


def dialog_for_jmespath(soup, jmespath):
    for h2 in soup.find_all("h2", {"class": "jmespath"}):
        if h2.text.strip() == jmespath:
            return h2.find_parent("dialog")
    return None


def render_soup(objects):
    rendered = TripleCounter.from_objects(objects).html()
    return bs4.BeautifulSoup(rendered, features="html.parser")


def test_document_dialog_jmespath(example1_soup):
    for jmespath in ["refresh", "d.rows[*].id", "d.rows[*].stream"]:
        assert dialog_for_jmespath(example1_soup, jmespath)


def test_every_button_opens_its_own_dialog(example1_soup):
    dialog_ids = [d["id"] for d in example1_soup.find_all("dialog")]
    assert len(dialog_ids) == len(set(dialog_ids))

    buttons = example1_soup.find("ul", {"class": "tree"}).find_all("button")
    assert sorted(b["data-dialog"] for b in buttons) == sorted(dialog_ids)


def test_keys_that_look_like_nested_paths_stay_distinct():
    soup = render_soup([{"a.b": 1}, {"a": {"b": 2}}])

    flat = dialog_for_jmespath(soup, '"a.b"')
    nested = dialog_for_jmespath(soup, "a.b")
    assert flat and nested
    assert flat["id"] != nested["id"]


@pytest.mark.parametrize(
    "objects",
    [
        [{"<img src=x onerror=alert(1)>": 1}],
        [{"nested": {"<img src=x onerror=alert(1)>": [1]}}],
        [{"key": "<img src=x onerror=alert(1)>"}],
        [{"key": "<img src=x>"}, {"key": "<b>"}],
    ],
)
def test_data_cannot_inject_markup(objects):
    soup = render_soup(objects)
    assert soup.find("img") is None
    assert soup.find("b") is None


def test_key_text_is_displayed_literally():
    key = '<it\'s & "quoted">'
    soup = render_soup([{key: 1}])
    tree = soup.find("ul", {"class": "tree"})
    assert key in tree.text


def test_tree_has_no_inline_handlers(example1_soup):
    tree = example1_soup.find("ul", {"class": "tree"})
    assert not tree.find_all(onclick=True)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ((), ""),
        (("a", "b_1"), "a.b_1"),
        (("a", INDEX, "b"), "a[*].b"),
        ((INDEX, INDEX), "[*][*]"),
        (("a.b",), '"a.b"'),
        (("a", "b-c", INDEX), 'a."b-c"[*]'),
        (("with space",), '"with space"'),
        (("1st",), '"1st"'),
        (("",), '""'),
        (('say "hi"',), '"say \\"hi\\""'),
        (("caf\u00e9",), '"caf\u00e9"'),
    ],
)
def test_jmespath_quotes_keys_when_needed(path, expected):
    assert Node(path, "node-0").jmespath() == expected
