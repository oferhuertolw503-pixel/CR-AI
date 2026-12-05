"""脚手架冒烟测试：确保包可导入。"""

import cr_ai


def test_version():
    assert cr_ai.__version__
