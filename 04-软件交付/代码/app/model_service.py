# -*- coding: utf-8 -*-
"""模型服务：加载阶段三导出的部署模型，完成校验、预测、风险分级与干预建议。

输入统一为“字段名 → 值”的字典列表，内部按模型训练时的列序组装矩阵，
因此在应用中不需要 pandas，安装包可以省下二十余兆体积。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache

import joblib
import numpy as np

# 模型是用 joblib 反序列化出来的，其中的 sklearn 类在反序列化时才被导入，
# 静态分析看不到，因此这里显式导入，保证 PyInstaller 会把 sklearn 一起打包。
from sklearn.compose import ColumnTransformer          # noqa: F401
from sklearn.ensemble import RandomForestClassifier   # noqa: F401
from sklearn.pipeline import Pipeline                 # noqa: F401
from sklearn.preprocessing import (OneHotEncoder,      # noqa: F401
                                   StandardScaler)

from .paths import META_PATH, MODEL_PATH


@dataclass
class Prediction:
    """单条记录的预测结果。"""

    prob: float
    label: str
    level: str
    advice: list[str] = field(default_factory=list)


class ModelService:
    """封装部署模型的加载与推理。"""

    def __init__(self) -> None:
        self.pipeline = None
        self.meta: dict = {}
        self.error: str | None = None

    # ------------------------------------------------------------------ 加载
    def load(self) -> bool:
        try:
            self.meta = json.loads(META_PATH().read_text(encoding="utf-8"))
            self.pipeline = joblib.load(MODEL_PATH())
            self.error = None
            return True
        except Exception as exc:                                   # noqa: BLE001
            self.error = f"模型加载失败：{exc}"
            return False

    @property
    def features(self) -> list[str]:
        return self.meta.get("features", [])

    @property
    def num_cols(self) -> list[str]:
        return self.meta.get("num_cols", [])

    @property
    def cat_cols(self) -> list[str]:
        return self.meta.get("cat_cols", [])

    @property
    def categories(self) -> dict:
        return self.meta.get("categories", {})

    @property
    def default_threshold(self) -> float:
        return float(self.meta.get("threshold", 0.5))

    @property
    def metrics(self) -> dict:
        return self.meta.get("metrics_b", {})

    def feature_importance(self, top: int = 5) -> list[tuple[str, float]]:
        """按原始字段汇总独热编码后的重要性。"""
        try:
            model = self.pipeline.named_steps["model"]
            prep = self.pipeline.named_steps["prep"]
            names = list(self.num_cols) + list(
                prep.named_transformers_["cat"].get_feature_names_out(self.cat_cols))
            agg: dict[str, float] = {}
            for name, val in zip(names, model.feature_importances_):
                base = name.split("_")[0] if name not in self.num_cols else name
                for c in self.cat_cols:
                    if name.startswith(c + "_"):
                        base = c
                        break
                agg[base] = agg.get(base, 0.0) + float(val)
            return sorted(agg.items(), key=lambda kv: -kv[1])[:top]
        except Exception:                                          # noqa: BLE001
            return []

    # ------------------------------------------------------------------ 推理
    def _matrix(self, records: list[dict]) -> np.ndarray:
        rows = []
        for r in records:
            row = []
            for col in self.features:
                row.append(r[col])
            rows.append(row)
        return np.asarray(rows, dtype=object)

    def predict(self, records: list[dict], threshold: float | None = None) -> list[Prediction]:
        if self.pipeline is None:
            raise RuntimeError(self.error or "模型尚未加载")
        thr = self.default_threshold if threshold is None else float(threshold)
        proba = self.pipeline.predict_proba(self._matrix(records))[:, 1]
        out = []
        for rec, p in zip(records, proba):
            p = float(p)
            level = self.level_of(p, thr)
            out.append(Prediction(
                prob=p,
                label="预计完成" if p >= thr else "预计未完成",
                level=level,
                advice=self.advise(rec, p, level),
            ))
        return out

    @staticmethod
    def level_of(p: float, thr: float) -> str:
        """风险等级针对“掉队”而言：概率越低越危险。"""
        if p < thr - 0.15:
            return "高风险"
        if p < thr:
            return "需关注"
        return "低风险"

    # ------------------------------------------------------------------ 建议
    def advise(self, rec: dict, p: float, level: str) -> list[str]:
        """基于记录本身的可见行为给出干预动作，规则简单、可解释。"""
        tips: list[str] = []
        dur = float(rec.get("watch_duration", 0) or 0)
        hw = int(rec.get("submit_homework", 0) or 0)
        dis = int(rec.get("join_discuss", 0) or 0)
        dev = str(rec.get("device_type", ""))
        if level == "低风险":
            return ["保持当前节奏，可在结课前提醒一次总复习"]
        if dur < 5:
            tips.append(f"观看时长仅 {dur:.1f} 小时，推送本周核心章节的精讲片段")
        elif dur < 10:
            tips.append(f"观看时长 {dur:.1f} 小时，建议安排一次章节自测以巩固")
        if not hw:
            tips.append("尚未提交作业，作业提醒与截止时间一并发送")
        if not dis:
            tips.append("未参与讨论，邀请加入本周答疑帖")
        if dev == "平板" and p < self.default_threshold:
            tips.append("平板端长视频完成度偏低，建议改用电脑端学习")
        if level == "高风险":
            tips.append("概率已明显低于预警线，建议班主任一对一沟通")
        return tips or ["保持关注，下次学习行为变化后再评估"]