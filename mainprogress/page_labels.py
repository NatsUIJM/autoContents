"""PDF 页面标签（/PageLabels）写入。

依据 autoContents 已有的识别结果重建页面标签，使阅读器导航栏显示的页码
与书页上印刷的页码一致：

- 前言部分使用小写罗马数字（i, ii, iii ...）
- 正文从 content_start 开始重新以阿拉伯数字 1 计数
- 若 roman_offset 已知，其之前的封面等无页码页面不写数字部分

字段语义与 pdf_metadata_extractor 保持一致：
- content_start = 物理页码 - 印刷页码，即印刷第 1 页的 1-based 物理页码
- roman_offset  = 物理页码 - 罗马数字值，即罗马数字 i 所在页的 0-based 索引
"""

from pikepdf import Dictionary, Name, NumberTree


def build_page_label_rules(
    total_pages: int,
    content_start: int | None,
    roman_offset: int | None = None,
) -> dict[int, Dictionary] | None:
    """构造 {0-based 起始页索引: 标签字典}，无需写入时返回 None。

    返回 None 的情形：页数非法、没有前言（content_start <= 1）、
    或 content_start 超出文档页数。此时阅读器默认的 1..n 已经是正确的。
    """
    if not isinstance(total_pages, int) or total_pages <= 0:
        return None
    if not isinstance(content_start, int) or content_start <= 1:
        return None

    body_start = content_start - 1
    if body_start >= total_pages:
        return None

    # roman_offset 只在位于前言区间内时可信，否则视为未知
    roman_start = 0
    if isinstance(roman_offset, int) and 0 <= roman_offset < body_start:
        roman_start = roman_offset

    rules: dict[int, Dictionary] = {}
    if roman_start > 0:
        # 无 /S 表示标签没有数字部分，只保留空前缀 => 该区间显示为空标签
        rules[0] = Dictionary(P="")
    rules[roman_start] = Dictionary(S=Name.r, St=1)
    rules[body_start] = Dictionary(S=Name.D, St=1)
    return rules


def apply_page_labels(
    pdf,
    content_start: int | None,
    roman_offset: int | None = None,
) -> int:
    """把页面标签写入已打开的 pikepdf.Pdf 文档。

    返回写入的规则数；0 表示文档未被改动。
    """
    rules = build_page_label_rules(len(pdf.pages), content_start, roman_offset)
    if not rules:
        return 0

    if "/PageLabels" in pdf.Root:
        del pdf.Root.PageLabels

    tree = NumberTree.new(pdf)
    pdf.Root.PageLabels = tree.obj
    labels = NumberTree(pdf.Root.PageLabels)
    for index, rule in rules.items():
        labels[index] = rule
    return len(rules)
