"""vkey-bid-standardizer 单元测试 conftest"""
import os
import sys

import pytest

# 让 vkey_bid_standardizer 包可被 import
# tests/ 在顶层 vkey-bid-standardizer/ 内，包 vkey_bid_standardizer/ 是其兄弟目录
sys.path.insert(0, os.path.dirname(__file__))

from vkey_bid_standardizer import load_profile  # noqa: E402


@pytest.fixture
def profile():
    return load_profile('standard')


@pytest.fixture
def bid_sample_path():
    return os.path.join(os.path.dirname(__file__), 'fixtures', 'bid_sample.docx')
