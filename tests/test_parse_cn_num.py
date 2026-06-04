"""parse_cn_num 单元测试（16 case）"""
import pytest

from vkey_bid_standardizer import parse_cn_num


@pytest.mark.parametrize('s,expected', [
    # 个位
    ('一', 1),
    ('九', 9),
    # 整十
    ('十', 10),
    # 十几
    ('十一', 11),
    ('十九', 19),
    # 几十 / 几十几
    ('二十', 20),
    ('二十一', 21),
    ('二十九', 29),
    ('三十', 30),
    ('九十九', 99),
    # 文言
    ('廿', 20),
    ('卅', 30),
    ('卌', 40),
    # 「两」
    ('两', 2),
    # 边界
    ('', 0),
    ('xyz', 0),
])
def test_parse_cn_num(s, expected):
    assert parse_cn_num(s) == expected
