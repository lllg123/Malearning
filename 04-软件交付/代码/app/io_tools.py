# -*- coding: utf-8 -*-
"""数据导入：CSV 文件、粘贴文本、手动录入三条入口，统一校验后交给模型。

不依赖 pandas，逐行解析并给出“第几行、哪一列、期望什么”的明确提示。
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path

FIELD_LABELS = {
    "user_id": "学员编号",
    "course_id": "课程编号",
    "gender": "性别",
    "age": "年龄",
    "education": "学历",
    "device_type": "设备类型",
    "watch_duration": "观看时长（小时）",
    "submit_homework": "提交作业",
    "join_discuss": "参与讨论",
}

ALIASES = {
    "user_id": ["学员编号", "用户编号", "学号", "user_id", "userid", "id"],
    "course_id": ["课程编号", "课程号", "课程", "course_id", "courseid", "course"],
    "gender": ["性别", "gender", "sex"],
    "age": ["年龄", "age"],
    "education": ["学历", "education", "edu"],
    "device_type": ["设备类型", "设备", "终端", "device_type", "device"],
    "watch_duration": ["观看时长", "观看时长（小时）", "学习时长", "时长", "watch_duration", "duration"],
    "submit_homework": ["提交作业", "交作业", "作业", "submit_homework", "homework"],
    "join_discuss": ["参与讨论", "讨论", "join_discuss", "discuss"],
}

REQUIRED = ["course_id", "gender", "age", "education", "device_type",
            "watch_duration", "submit_homework", "join_discuss"]


@dataclass
class ImportResult:
    records: list[dict]
    messages: list[str]
    skipped: int

    @property
    def ok(self) -> bool:
        return len(self.records) > 0


class DataError(ValueError):
    """数据校验失败，message 直接展示给用户。"""


def _norm_header(h: str) -> str:
    return h.strip().lower().replace(" ", "").replace("（", "(").replace("）", ")")


def _build_map(header: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    norm = [_norm_header(h) for h in header]
    for field, names in ALIASES.items():
        for i, h in enumerate(norm):
            if h in [_norm_header(n) for n in names]:
                mapping[field] = i
                break
    return mapping


def _to_bool(val: str, row_no: int, col: str) -> int:
    s = str(val).strip().lower()
    if s in {"1", "是", "y", "yes", "true", "已提交", "已参与", "有"}:
        return 1
    if s in {"0", "否", "n", "no", "false", "未提交", "未参与", "无", ""}:
        return 0
    raise DataError(f"第 {row_no} 行「{col}」只能是 是/否（或 1/0），当前为“{val}”")


def _to_float(val: str, row_no: int, col: str, lo: float, hi: float) -> float:
    try:
        v = float(str(val).strip())
    except (TypeError, ValueError):
        raise DataError(f"第 {row_no} 行「{col}」需要数字，当前为“{val}”") from None
    if v < lo or v > hi:
        raise DataError(f"第 {row_no} 行「{col}」超出合理范围 {lo}—{hi}，当前为 {v}")
    return round(v, 2)


def _to_int(val: str, row_no: int, col: str, lo: int, hi: int) -> int:
    try:
        v = int(float(str(val).strip()))
    except (TypeError, ValueError):
        raise DataError(f"第 {row_no} 行「{col}」需要整数，当前为“{val}”") from None
    if v < lo or v > hi:
        raise DataError(f"第 {row_no} 行「{col}」应在 {lo}—{hi} 之间，当前为 {v}")
    return v


def _row_to_record(cells: list[str], mapping: dict[str, int], row_no: int,
                   categories: dict[str, list[str]]) -> dict:
    def get(field: str) -> str:
        i = mapping.get(field, -1)
        return cells[i].strip() if 0 <= i < len(cells) else ""

    missing = [FIELD_LABELS[f] for f in REQUIRED if f not in mapping]
    if missing:
        raise DataError("表头缺少必需列：" + "、".join(missing))

    rec = {
        "user_id": get("user_id") or f"R{row_no:04d}",
        "course_id": get("course_id"),
        "gender": get("gender"),
        "age": _to_int(get("age"), row_no, "年龄", 12, 80),
        "education": get("education"),
        "device_type": get("device_type"),
        "watch_duration": _to_float(get("watch_duration"), row_no, "观看时长", 0, 500),
        "submit_homework": _to_bool(get("submit_homework"), row_no, "提交作业"),
        "join_discuss": _to_bool(get("join_discuss"), row_no, "参与讨论"),
    }
    for col in ("course_id", "gender", "education", "device_type"):
        allowed = categories.get(col, [])
        if allowed and rec[col] not in allowed:
            raise DataError(
                f"第 {row_no} 行「{FIELD_LABELS[col]}」取值“{rec[col]}”不在模型支持范围内，"
                f"可选：{'、'.join(allowed)}")
    return rec


def parse_table(text: str, categories: dict[str, list[str]]) -> ImportResult:
    """解析带表头的文本（逗号、制表符、分号均可）。"""
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise DataError("没有读到任何内容，请先粘贴数据或选择文件")
    sample = text.splitlines()[0]
    delim = max([",", "\t", ";", "|"], key=lambda d: sample.count(d))
    if sample.count(delim) == 0:
        raise DataError("首行没有识别到分隔符，请用逗号或制表符分隔，并保留表头")
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = [r for r in reader if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise DataError("只有表头没有数据行")
    mapping = _build_map(rows[0])
    records, messages, skipped = [], [], 0
    for i, cells in enumerate(rows[1:], start=2):
        try:
            records.append(_row_to_record(cells, mapping, i, categories))
        except DataError as exc:
            skipped += 1
            if len(messages) < 5:
                messages.append(str(exc))
    if not records:
        detail = "；".join(messages) if messages else "全部行都未通过校验"
        raise DataError(f"没有任何一行通过校验（共 {skipped} 行被跳过）：{detail}")
    if skipped:
        messages.append(f"另有 {max(0, skipped - len(messages))} 行因同类问题被跳过")
    return ImportResult(records, messages, skipped)


def read_csv_file(path: str | Path, categories: dict[str, list[str]]) -> ImportResult:
    """按常见编码依次尝试读取本地 CSV。"""
    p = Path(path)
    if not p.exists():
        raise DataError(f"文件不存在：{p}")
    if p.stat().st_size == 0:
        raise DataError(f"文件是空的：{p.name}")
    return parse_table(decode_bytes(p.read_bytes()), categories)


def decode_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise DataError("文件编码无法识别，请另存为 UTF-8 或 GBK 编码的 CSV")


def load_sample(categories: dict[str, list[str]]) -> ImportResult:
    from .paths import SAMPLE_PATH

    p = SAMPLE_PATH()
    if not p.exists():
        raise DataError(f"未找到样例数据文件：{p}")
    return read_csv_file(p, categories)


def to_csv_text(rows: list[dict], headers: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r.get(h, "") for h in headers])
    return buf.getvalue()