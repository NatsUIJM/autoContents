import io
import sys
from pathlib import Path

import pikepdf
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from mainprogress.page_labels import apply_page_labels, build_page_label_rules


def make_pdf(page_count: int) -> pikepdf.Pdf:
    pdf = pikepdf.Pdf.new()
    for _ in range(page_count):
        pdf.add_blank_page(page_size=(612, 792))
    return pdf


def labels_of(pdf: pikepdf.Pdf) -> list[str]:
    return [page.label for page in pdf.pages]


def test_build_rules_front_matter_roman_then_body_decimal():
    rules = build_page_label_rules(10, content_start=5)

    assert rules is not None
    assert set(rules) == {0, 4}
    assert rules[0].S == pikepdf.Name.r
    assert int(rules[0].St) == 1
    assert rules[4].S == pikepdf.Name.D
    assert int(rules[4].St) == 1


def test_build_rules_skips_uncovered_cover_pages_before_roman_offset():
    rules = build_page_label_rules(10, content_start=6, roman_offset=2)

    assert rules is not None
    assert set(rules) == {0, 2, 5}
    assert "S" not in rules[0]  # 无数字部分 => 空标签
    assert rules[2].S == pikepdf.Name.r
    assert rules[5].S == pikepdf.Name.D


@pytest.mark.parametrize(
    "content_start, roman_offset",
    [(None, None), (0, None), (1, None), (-3, None), (11, None), (999, 2)],
)
def test_build_rules_returns_none_when_nothing_to_do(content_start, roman_offset):
    assert build_page_label_rules(10, content_start, roman_offset) is None


def test_build_rules_ignores_out_of_range_roman_offset():
    # roman_offset 落在前言区间外时按未知处理，前言从第 1 个物理页开始
    for offset in (-1, 4, 99):
        rules = build_page_label_rules(10, content_start=5, roman_offset=offset)
        assert rules is not None
        assert set(rules) == {0, 4}
        assert rules[0].S == pikepdf.Name.r


def test_apply_writes_front_matter_and_body_labels():
    pdf = make_pdf(10)

    assert apply_page_labels(pdf, content_start=5) == 2
    assert labels_of(pdf) == ["i", "ii", "iii", "iv", "1", "2", "3", "4", "5", "6"]


def test_apply_leaves_cover_pages_without_labels_when_roman_offset_known():
    pdf = make_pdf(10)

    assert apply_page_labels(pdf, content_start=6, roman_offset=2) == 3
    assert labels_of(pdf) == ["", "", "i", "ii", "iii", "1", "2", "3", "4", "5"]


def test_apply_is_noop_without_front_matter():
    pdf = make_pdf(3)

    assert apply_page_labels(pdf, content_start=1) == 0
    assert "/PageLabels" not in pdf.Root
    assert labels_of(pdf) == ["1", "2", "3"]


def test_apply_is_noop_for_invalid_content_start():
    pdf = make_pdf(5)

    assert apply_page_labels(pdf, content_start=0) == 0
    assert apply_page_labels(pdf, content_start=99) == 0
    assert "/PageLabels" not in pdf.Root


def test_apply_overwrites_existing_page_labels():
    pdf = make_pdf(6)
    tree = pikepdf.NumberTree.new(pdf)
    pdf.Root.PageLabels = tree.obj
    pikepdf.NumberTree(pdf.Root.PageLabels)[0] = pikepdf.Dictionary(
        S=pikepdf.Name.A, St=1
    )
    assert labels_of(pdf)[0] == "A"

    apply_page_labels(pdf, content_start=3, roman_offset=None)

    assert labels_of(pdf) == ["i", "ii", "1", "2", "3", "4"]


def test_labels_survive_save_and_reopen():
    pdf = make_pdf(8)
    apply_page_labels(pdf, content_start=4, roman_offset=None)

    buffer = io.BytesIO()
    pdf.save(buffer)
    buffer.seek(0)

    with pikepdf.Pdf.open(buffer) as reopened:
        assert labels_of(reopened) == ["i", "ii", "iii", "1", "2", "3", "4", "5"]
