#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""机器学习实战项目（二）· 数据集构建脚本

任务：基于用户特征预测在线课程学习完成率（finish_status）

输入（默认 raw_data/ 目录）：
    user_info.csv        用户档案：user_id, gender, age, education, register_time, device_type
    course_behavior.csv  课程行为：user_id, course_id, watch_duration, submit_homework,
                         join_discuss, finish_status, learn_date

输出（默认 output_dataset/ 目录）：
    dataset_a_train.csv / dataset_a_test.csv   全量样本，含 education=unknown，随机 8:2
    dataset_b.csv                              dataset_b 全量
    dataset_b_train.csv / dataset_b_test.csv   剔除 unknown，随机 8:2
    dataset_c_train.csv / dataset_c_test.csv   负样本欠采样至 1:1，随机 8:2
    dataset_d_train.csv / dataset_d_test.csv   正样本 SMOTE 至 1:1，随机 8:2
    dataset_e_train.csv / dataset_e_test.csv   按 learn_date 时间 8:2 切分
    split_record.json                          各数据集样本量与划分记录
    dataset_summary.csv                        汇总表，可直接贴进实验报告

用法：
    python data_process/make_dataset.py
    python data_process/make_dataset.py --raw-dir raw_data --out-dir output_dataset
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

TARGET = "finish_status"
RANDOM_STATE = 42
TEST_SIZE = 0.2
TIME_SPLIT_QUANTILE = 0.8

REQUIRED_USER_COLS = [
    "user_id", "gender", "age", "education", "register_time", "device_type",
]
REQUIRED_BEH_COLS = [
    "user_id", "course_id", "watch_duration", "submit_homework",
    "join_discuss", "finish_status", "learn_date",
]
CAT_COLS = ["gender", "education", "device_type"]


# --------------------------------------------------------------------------- #
# 1. 读取
# --------------------------------------------------------------------------- #
def load_raw(raw_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    user_path = raw_dir / "user_info.csv"
    beh_path = raw_dir / "course_behavior.csv"

    missing = [str(p) for p in (user_path, beh_path) if not p.exists()]
    if missing:
        sys.exit(
            "缺少原始数据文件：\n  " + "\n  ".join(missing)
            + "\n请把 user_info.csv 和 course_behavior.csv 放进 raw_data/ 目录后重试。"
        )

    df_user = pd.read_csv(user_path)
    df_beh = pd.read_csv(beh_path)

    for name, df, required in (
        ("user_info.csv", df_user, REQUIRED_USER_COLS),
        ("course_behavior.csv", df_beh, REQUIRED_BEH_COLS),
    ):
        lack = [c for c in required if c not in df.columns]
        if lack:
            sys.exit(f"{name} 缺少字段：{lack}\n实际字段：{list(df.columns)}")

    return df_user, df_beh


# --------------------------------------------------------------------------- #
# 2. 清洗
# --------------------------------------------------------------------------- #
def clean(df_user: pd.DataFrame, df_beh: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    stat: dict[str, int] = {}

    stat["user_raw"] = len(df_user)
    stat["behavior_raw"] = len(df_beh)

    # 完全重复的行为记录属于采集冗余，直接去重
    dup = int(df_beh.duplicated().sum())
    df_beh = df_beh.drop_duplicates().copy()
    stat["behavior_dup_removed"] = dup

    # 用户档案：education 缺失填 unknown；age 缺失样本删除
    edu_na = int(df_user["education"].isna().sum())
    df_user["education"] = (
        df_user["education"].fillna("unknown").astype(str).str.strip().replace({"": "unknown"})
    )
    stat["education_filled_unknown"] = edu_na

    age_na = int(df_user["age"].isna().sum())
    df_user = df_user.dropna(subset=["age"]).copy()
    df_user["age"] = df_user["age"].astype(float).round().astype("int64")
    stat["age_missing_dropped"] = age_na

    # 观看时长：非数值按 0 处理，负数是采集异常，置 0
    df_beh["watch_duration"] = pd.to_numeric(df_beh["watch_duration"], errors="coerce").fillna(0.0)
    neg = int((df_beh["watch_duration"] < 0).sum())
    df_beh.loc[df_beh["watch_duration"] < 0, "watch_duration"] = 0.0
    stat["watch_duration_negative_fixed"] = neg

    # 标签与二值字段规整
    df_beh[TARGET] = pd.to_numeric(df_beh[TARGET], errors="coerce")
    df_beh = df_beh.dropna(subset=[TARGET]).copy()
    df_beh[TARGET] = df_beh[TARGET].astype("int64")
    for c in ("submit_homework", "join_discuss"):
        df_beh[c] = pd.to_numeric(df_beh[c], errors="coerce").fillna(0).astype("int64")

    # 时间字段统一为 datetime
    df_user["register_time"] = pd.to_datetime(df_user["register_time"], errors="coerce")
    df_beh["learn_date"] = pd.to_datetime(df_beh["learn_date"], errors="coerce")
    bad_date = int(df_beh["learn_date"].isna().sum())
    df_beh = df_beh.dropna(subset=["learn_date"]).copy()
    stat["learn_date_invalid_dropped"] = bad_date

    stat["user_clean"] = len(df_user)
    stat["behavior_clean"] = len(df_beh)
    return df_user, df_beh, stat


# --------------------------------------------------------------------------- #
# 3. 多源整合
# --------------------------------------------------------------------------- #
def merge_sources(df_user: pd.DataFrame, df_beh: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    merged = df_beh.merge(df_user, on="user_id", how="left", suffixes=("", "_user"))

    unmatched_mask = merged["gender"].isna() | merged["age"].isna()
    unmatched = int(unmatched_mask.sum())
    merged = merged.loc[~unmatched_mask].copy()

    # 只保留建模需要的列，避免顺序随输入变化
    cols = [
        "user_id", "gender", "age", "education", "device_type",
        "course_id", "watch_duration", "submit_homework", "join_discuss",
        TARGET, "learn_date",
    ]
    merged = merged[cols]

    for c in ("gender", "device_type"):
        merged[c] = merged[c].astype(str).str.strip()
    merged["education"] = merged["education"].astype(str).str.strip()

    stat = {"merged_total": len(merged), "unmatched_dropped": unmatched}
    return merged, stat


# --------------------------------------------------------------------------- #
# 4. 候选数据集
# --------------------------------------------------------------------------- #
def random_split(df: pd.DataFrame, name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    y = df[TARGET]
    stratify = y if y.nunique() > 1 and y.value_counts().min() >= 2 else None
    train, test = train_test_split(
        df, test_size=TEST_SIZE, random_state=RANDOM_STATE, shuffle=True, stratify=stratify
    )
    return train.reset_index(drop=True), test.reset_index(drop=True)


def undersample_negative(df: pd.DataFrame) -> pd.DataFrame:
    """负样本随机欠采样到与正样本 1:1。"""
    pos = df[df[TARGET] == 1]
    neg = df[df[TARGET] == 0]
    n = min(len(pos), len(neg))
    if n == 0:
        return df.copy()
    neg_s = neg.sample(n=n, random_state=RANDOM_STATE)
    out = pd.concat([pos, neg_s]).sample(frac=1.0, random_state=RANDOM_STATE)
    return out.reset_index(drop=True)


def smote_positive(df: pd.DataFrame) -> pd.DataFrame | None:
    """对正样本做 SMOTE 过采样到 1:1。类别列编码为整数→重采样→还原。"""
    try:
        from imblearn.over_sampling import SMOTE
    except ImportError:
        print("[warn] 未安装 imbalanced-learn，跳过 Dataset-D（SMOTE）")
        return None

    work = df.drop(columns=["learn_date"]).copy()
    maps: dict[str, list] = {}
    for c in CAT_COLS:
        work[c] = work[c].astype("category")
        maps[c] = list(work[c].cat.categories)
        work[c] = work[c].cat.codes.astype("int64")

    feat_cols = [c for c in work.columns if c not in ("user_id", TARGET)]
    X, y = work[feat_cols], work[TARGET]

    pos_n = int((y == 1).sum())
    neg_n = int((y == 0).sum())
    if pos_n == 0:
        print("[warn] 正样本为 0，跳过 Dataset-D（SMOTE）")
        return None
    if pos_n >= neg_n:
        print("[warn] 正样本已不少于负样本，Dataset-D 等同 Dataset-B")
        return df.drop(columns=["learn_date"]).copy()

    smote = SMOTE(random_state=RANDOM_STATE)
    X_res, y_res = smote.fit_resample(X, y)

    out = X_res.copy()
    out[TARGET] = y_res.astype("int64")
    for c, cats in maps.items():
        codes = out[c].round().clip(0, len(cats) - 1).astype("int64")
        out[c] = pd.Categorical.from_codes(codes, categories=cats).astype(str)

    # 合成样本没有对应的真实用户与学习时间，D 只输出特征列 + 标签
    ordered = [c for c in CAT_COLS + ["age", "course_id", "watch_duration",
                                      "submit_homework", "join_discuss"] if c in out.columns]
    out = out[ordered + [TARGET]]
    return out.reset_index(drop=True)


def time_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    cut = df["learn_date"].quantile(TIME_SPLIT_QUANTILE)
    train = df[df["learn_date"] <= cut]
    test = df[df["learn_date"] > cut]
    # 边界重合导致测试集为空时的兜底：按排序位置切
    if len(test) == 0 or len(train) == 0:
        s = df.sort_values("learn_date")
        k = int(len(s) * TIME_SPLIT_QUANTILE)
        train, test = s.iloc[:k], s.iloc[k:]
    return train.reset_index(drop=True), test.reset_index(drop=True), cut


# --------------------------------------------------------------------------- #
# 5. 输出
# --------------------------------------------------------------------------- #
def save(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False, encoding="utf-8-sig")


def pos_rate(df: pd.DataFrame) -> float:
    return round(float(df[TARGET].mean()) * 100, 2) if len(df) else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="构建课程完成率预测的候选数据集")
    parser.add_argument("--raw-dir", default="raw_data", help="原始 csv 所在目录")
    parser.add_argument("--out-dir", default="output_dataset", help="数据集输出目录")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] 读取原始数据：{raw_dir.resolve()}")
    df_user, df_beh = load_raw(raw_dir)

    print("[2/5] 数据清洗")
    df_user, df_beh, clean_stat = clean(df_user, df_beh)

    print("[3/5] 多源整合（主键 user_id）")
    merged, merge_stat = merge_sources(df_user, df_beh)
    clean_stat.update(merge_stat)
    print(f"      合并后样本 {len(merged)} 条，剔除无档案记录 {merge_stat['unmatched_dropped']} 条")

    print("[4/5] 生成候选数据集 A–E")
    records: list[dict] = []
    details: dict[str, dict] = {}

    # A：全量，含 education=unknown
    a_train, a_test = random_split(merged, "A")
    save(a_train, out_dir / "dataset_a_train.csv")
    save(a_test, out_dir / "dataset_a_test.csv")
    records.append({"dataset": "A", "desc": "全量样本，含 unknown，未采样，随机 8:2",
                    "total": len(merged), "train": len(a_train), "test": len(a_test),
                    "pos_rate": pos_rate(merged)})
    details["A"] = {"rule": "all_samples", "split": "random_8_2"}

    # B：剔除 education=unknown
    b_all = merged[merged["education"] != "unknown"].reset_index(drop=True)
    b_train, b_test = random_split(b_all, "B")
    save(b_all, out_dir / "dataset_b.csv")
    save(b_train, out_dir / "dataset_b_train.csv")
    save(b_test, out_dir / "dataset_b_test.csv")
    records.append({"dataset": "B", "desc": "剔除 unknown，未采样，随机 8:2",
                    "total": len(b_all), "train": len(b_train), "test": len(b_test),
                    "pos_rate": pos_rate(b_all)})
    details["B"] = {"rule": "drop_unknown", "split": "random_8_2"}

    # C：B 基础上负样本欠采样
    c_all = undersample_negative(b_all)
    c_train, c_test = random_split(c_all, "C")
    save(c_train, out_dir / "dataset_c_train.csv")
    save(c_test, out_dir / "dataset_c_test.csv")
    records.append({"dataset": "C", "desc": "B + 负样本欠采样至 1:1，随机 8:2",
                    "total": len(c_all), "train": len(c_train), "test": len(c_test),
                    "pos_rate": pos_rate(c_all)})
    details["C"] = {"rule": "undersample_negative_1_1", "split": "random_8_2"}

    # D：B 基础上正样本 SMOTE
    d_all = smote_positive(b_all)
    if d_all is not None:
        d_train, d_test = random_split(d_all, "D")
        save(d_train, out_dir / "dataset_d_train.csv")
        save(d_test, out_dir / "dataset_d_test.csv")
        records.append({"dataset": "D", "desc": "B + SMOTE 正样本至 1:1，随机 8:2（无 learn_date）",
                        "total": len(d_all), "train": len(d_train), "test": len(d_test),
                        "pos_rate": pos_rate(d_all)})
        details["D"] = {"rule": "smote_positive_1_1", "split": "random_8_2",
                        "note": "合成样本无真实时间，输出不含 learn_date"}

    # E：B 按时间 8:2
    e_train, e_test, cut = time_split(b_all)
    save(e_train, out_dir / "dataset_e_train.csv")
    save(e_test, out_dir / "dataset_e_test.csv")
    records.append({"dataset": "E", "desc": "B + 按 learn_date 时间 8:2 切分",
                    "total": len(b_all), "train": len(e_train), "test": len(e_test),
                    "pos_rate": pos_rate(b_all)})
    details["E"] = {"rule": "time_split_8_2", "split_time": str(cut)}

    print("[5/5] 写出汇总文件")
    summary = pd.DataFrame(records)
    summary.to_csv(out_dir / "dataset_summary.csv", index=False, encoding="utf-8-sig")

    split_record = {
        "task": "predict_course_completion",
        "target": TARGET,
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "clean_stats": clean_stat,
        "datasets": records,
        "design": details,
    }
    with open(out_dir / "split_record.json", "w", encoding="utf-8") as f:
        json.dump(split_record, f, ensure_ascii=False, indent=2)

    print("\n完成，数据集已写入：", out_dir.resolve())
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
