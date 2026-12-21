# -*- coding: utf-8 -*-
"""打包自检：脱离源码环境验证 exe 内模型、样例数据与推理是否可用。

由 main.py 以 `学习预警助手.exe --selftest` 触发，结果写入 exe 同目录的
selftest.log，退出码 0 表示通过。打包脚本与报告都以此作为“确认能启动”的证据。
"""

from __future__ import annotations

import time
import traceback

from .io_tools import load_sample
from .model_service import ModelService


def run() -> int:
    from .paths import install_dir

    log_path = install_dir() / "selftest.log"
    lines: list[str] = [f"时间 {time.strftime('%Y-%m-%d %H:%M:%S')}"]
    code = 0
    try:
        svc = ModelService()
        ok = svc.load()
        lines.append(f"模型加载：{'成功' if ok else '失败 ' + str(svc.error)}")
        if not ok:
            code = 2
        else:
            lines.append(f"阈值：{svc.default_threshold}｜特征：{len(svc.features)} 个")
            res = load_sample(svc.categories)
            lines.append(f"样例数据：{len(res.records)} 条")
            preds = svc.predict(res.records)
            avg = sum(p.prob for p in preds) / len(preds)
            warn = sum(1 for p in preds if p.label == "预计未完成")
            lines.append(f"推理：{len(preds)} 条完成，平均概率 {avg:.4f}，预警 {warn} 条")
            lines.append(f"首条：概率 {preds[0].prob:.4f}，{preds[0].label}，{preds[0].level}")
    except Exception:                                       # noqa: BLE001
        lines.append("异常：\n" + traceback.format_exc())
        code = 1
    lines.append(f"退出码：{code}")
    try:
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass
    return code