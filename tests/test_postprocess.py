from bs4 import BeautifulSoup

from mrs.postprocess import assign_backreference_ids, broken_internal_anchors, circled


def test_circled_numbers_are_written_digit_by_digit():
    assert [circled(1), circled(9), circled(10), circled(12)] == ["①", "⑨", "①⓪", "①②"]


def test_backreference_ids_count_each_target_separately():
    document = BeautifulSoup(
        '<a data-link-type="dfn" href="x#a"></a><a data-link-type="dfn" href="y#a"></a>'
        '<a data-link-type="dfn" href="#b"></a><a data-link-type="biblio" href="#biblio-c"></a>',
        "html5lib",
    )

    assign_backreference_ids(document)

    assert [anchor.get("id") for anchor in document.find_all("a")] == ["ref-for-a", "ref-for-a①", "ref-for-b", None]


def test_broken_internal_anchors_are_reported():
    document = BeautifulSoup('<p id="here"></p><a href="#here"></a><a href="#gone"></a>', "html5lib")

    assert broken_internal_anchors(document) == ["#gone"]


def test_heading_self_links_are_numbered_after_every_link():
    document = BeautifulSoup(
        '<h4 data-dfn-type="method" id="log">log()<a class="self-link" href="#log"></a></h4>'
        '<a data-link-type="idl" href="#log"></a>',
        "html5lib",
    )

    assign_backreference_ids(document)

    assert document.select_one("a.self-link")["id"] == "ref-for-log①"
