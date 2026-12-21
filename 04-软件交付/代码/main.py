# -*- coding: utf-8 -*-
"""桌面应用入口。打包与源码运行共用此文件。

参数：
    --selftest   只做模型与数据自检，把结果写入 exe 同目录的 selftest.log 后退出
"""

from __future__ import annotations

import ctypes
import sys


def _enable_dpi() -> None:
    """让高分屏下的窗口文字保持清晰。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:                                  # noqa: BLE001
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:                              # noqa: BLE001
            pass


def main() -> None:
    from app.ui import main as run

    run()


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        from app.selfcheck import run as selfcheck

        sys.exit(selfcheck())
    _enable_dpi()
    sys.exit(main())