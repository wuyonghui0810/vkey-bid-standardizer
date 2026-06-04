"""match_pattern 单元测试：12 模式 × 正反向"""
import pytest

from vkey_bid_standardizer.patterns import (
    load_patterns,
    match_pattern,
    resolve_number,
    build_number,
)


H1_CASES = [
    # (text, expected_rule_name_or_None)
    ('一、概述', 'chinese_punct'),
    ('二、对各项技术要求的响应', 'chinese_punct'),
    ('第十章 总则', 'chapter_cn'),
    ('第3章 术语', 'chapter_arabic'),
    ('附录A 数据', 'appendix_cn'),
    ('Appendix A Data', 'appendix_alpha'),
    ('1. 总则', 'single_arabic'),
    ('① 条款', 'circle_num'),
    # 反向
    ('正文段落不应被识别', None),
    ('项目概述', None),
]

H2_CASES = [
    ('（一）适用范围', 'cn_paren_both'),
    ('(一) 适用范围', 'cn_paren_both'),
    ('第一节 概述', 'section_cn'),
    ('1.1 范围', 'dot_arabic'),
    ('1. 标题 1', 'wps_label'),
    # 反向
    ('正文段落', None),
    ('普通段落', None),
]

H3_CASES = [
    ('（1）数据采集', 'arabic_paren'),
    ('第一条 范围', 'article_cn'),
    ('1.1.1 概述', 'dot_triple'),
    ('1. 整体架构', 'single_arabic'),
    ('1.1. 标题 2', 'wps_label'),
    # 反向
    ('正文', None),
]

H4_CASES = [
    ('（1）数据采集', 'arabic_paren'),
    ('1.1.1.1 详细', 'dot_quad'),
    ('1. 详细', 'single_arabic'),
    ('正文', None),
]

H5_CASES = [
    ('（1）数据采集', 'arabic_paren'),
    ('1.1.1.1.1 极详细', 'dot_quint'),
    ('1. 极详细', 'single_arabic'),
    ('正文', None),
]


def _make_parametrize_cases(profile):
    """组装 (text, level, expected_name) 三元组。"""
    cases = []
    for text, expected in H1_CASES:
        cases.append((text, 'h1', expected))
    for text, expected in H2_CASES:
        cases.append((text, 'h2', expected))
    for text, expected in H3_CASES:
        cases.append((text, 'h3', expected))
    for text, expected in H4_CASES:
        cases.append((text, 'h4', expected))
    for text, expected in H5_CASES:
        cases.append((text, 'h5', expected))
    return cases


def test_patterns_loaded(profile):
    patterns = load_patterns(profile)
    assert 'h1' in patterns
    assert 'h5' in patterns
    assert len(patterns['h1']) >= 5
    assert len(patterns['h5']) >= 1


@pytest.mark.parametrize('text,level,expected_name',
                         _make_parametrize_cases(None),
                         ids=lambda v: str(v)[:40])
def test_match_pattern(text, level, expected_name, profile):
    rules = load_patterns(profile).get(level, [])
    rule, m, title = match_pattern(rules, text)
    actual = rule['name'] if rule else None
    assert actual == expected_name, (
        f'level={level} text={text!r} expected={expected_name} got={actual}'
    )


# 单独跑 parse 解析测试（cn_to_int 规则）
@pytest.mark.parametrize('text,level,expected_num', [
    ('（一）xxx', 'h2', 1),
    ('（十）xxx', 'h2', 10),
    ('（二十一）xxx', 'h2', 21),
    ('（九十九）xxx', 'h2', 99),
])
def test_resolve_number_cn(text, level, expected_num, profile):
    rules = load_patterns(profile).get(level, [])
    rule, m, _ = match_pattern(rules, text)
    assert rule is not None
    assert resolve_number(rule, m) == expected_num


def test_build_number():
    counters = [1, 2, 3, 4, 5]
    assert build_number(counters, 1) == '1'
    assert build_number(counters, 2) == '1.2'
    assert build_number(counters, 3) == '1.2.3'
    assert build_number(counters, 4) == '1.2.3.4'
    assert build_number(counters, 5) == '1.2.3.4.5'
