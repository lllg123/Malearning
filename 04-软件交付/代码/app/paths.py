# -*- coding: utf-8 -*-
"""资源定位：兼容源码运行与 exe 运行两种形态。"""

from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "学习预警助手"
APP_VERSION = "1.0.0"


def install_dir() -> Path:
    """程序所在目录（exe 为 exe 所在目录，源码为 代码 目录）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource(rel: str) -> Path:
    """打包进 exe 的只读资源，顺序查找：临时解包目录 → 安装目录 → 源码目录。"""
    meipass = getattr(sys, "_MEIPASS", None)
    cands = []
    if meipass:
        cands.append(Path(meipass) / rel)
    cands.append(install_dir() / rel)
    cands.append(Path(__file__).resolve().parent.parent / rel)
    for p in cands:
        if p.exists():
            return p
    return cands[-1]


MODEL_PATH = lambda: resource("models/deploy_model.joblib")          # noqa: E731
META_PATH = lambda: resource("models/model_meta.json")               # noqa: E731
SAMPLE_PATH = lambda: resource("样例数据/样例_学员学习记录.csv")        # noqa: E731
ICON_PATH = lambda: resource("assets/icon.ico")                      # noqa: E731