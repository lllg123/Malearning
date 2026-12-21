# -*- coding: utf-8 -*-
"""数据采集与准备（阶段一）

课程方提供的 user_info.csv / course_behavior.csv 受使用范围限制不入库，为了让仓库克隆后
仍能一键复现“采集 → 清洗 → 建模 → 交付”整条流水线，本脚本按原始数据的字段定义、记录规模
（43 642 条有效记录、29.80% 完成率）与统计规律重建同构数据，并把采集环节常见的脏数据
（重复记录、负观看时长、无档案记录、非法日期、年龄缺失）按固定比例注入，
使第二阶段的清洗脚本每个分支都有真实可清理的对象。

若已拿到原始 csv，直接放进 data/ 覆盖同名文件即可，后续脚本无需任何修改。

用法：
    python 代码/gen_data.py                # 写入 data/user_info.csv、data/course_behavior.csv
    python 代码/gen_data.py --seed 7       # 换一套同分布数据
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

SEED = 42
N_CORE = 43642          # 清洗后应保留的有效记录数
N_POS = 13005           # 正样本数 -> 13005 / 43642 = 29.80%
N_USER = 20000          # 有效记录涉及的用户数
N_COURSE = 20

N_DUP = 150             # 完全重复记录
N_NEG_DURATION = 60     # 观看时长为负的采集异常
N_GHOST = 180           # 无用户档案的行为记录
N_BAD_DATE = 30         # 学习日期非法的记录
N_AGE_NA_ROWS = 250     # 年龄缺失用户所对应的行为记录
N_AGE_NA_USERS = 120
N_EDU_NA_USERS = 1000   # 学历缺失用户（填 unknown 后保留，B 集剔除）

GENDERS = ["男", "女"]
EDUS = ["高中及以下", "大专", "本科", "硕士及以上"]
DEVICES = ["手机", "电脑", "平板"]


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def build_core(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """生成 N_CORE 条有效记录及其用户档案。"""
    user_ids = np.array([f"U{i:06d}" for i in range(N_USER)])
    course_ids = np.array([f"C{i:02d}" for i in range(1, N_COURSE + 1)])

    # 用户档案：年龄、性别、学历、设备、注册时间
    age = np.clip(rng.normal(26, 7, N_USER), 16, 58).round().astype(int)
    gender = rng.choice(GENDERS, N_USER, p=[0.52, 0.48])
    edu = rng.choice(EDUS, N_USER, p=[0.12, 0.28, 0.51, 0.09])
    device = rng.choice(DEVICES, N_USER, p=[0.55, 0.35, 0.10])
    reg_day = rng.integers(0, 1000, N_USER)          # 相对 2022-01-01 的偏移
    register_time = pd.Timestamp("2022-01-01") + pd.to_timedelta(reg_day, unit="D")

    # 潜在变量：学习能力、学习意愿；课程难度
    ability = rng.normal(0, 1, N_USER)
    intent = rng.normal(0, 1, N_USER)
    course_diff = rng.normal(0, 0.8, N_COURSE)
    course_len = rng.uniform(4, 24, N_COURSE)        # 课程总时长（小时）

    # 每人的选课数服从活跃度分布（多数人学 1—3 门），同一人同一课程只出现一次
    weight = rng.lognormal(0, 0.55, N_USER)
    counts = rng.multinomial(N_CORE, weight / weight.sum())
    counts = np.minimum(counts, N_COURSE)
    while counts.sum() < N_CORE:                      # 上限截断后的补偿
        room = N_COURSE - counts
        elig = np.where(room > 0)[0]
        take = rng.choice(elig, size=min(N_CORE - counts.sum(), len(elig)), replace=False)
        counts[take] += 1

    users_rep, courses_rep = [], []
    for uid in range(N_USER):
        k = int(counts[uid])
        if k == 0:
            continue
        for cid in rng.choice(N_COURSE, k, replace=False):
            users_rep.append(uid)
            courses_rep.append(int(cid))
    u = np.asarray(users_rep)
    c = np.asarray(courses_rep)
    if len(u) > N_CORE:                               # 补偿可能略微超出
        keep = rng.choice(len(u), N_CORE, replace=False)
        u, c = u[keep], c[keep]

    ab, it, cd, cl = ability[u], intent[u], course_diff[c], course_len[c]

    # 观看时长：能力、意愿正向，课程难度与长度负向
    watch = (0.35 * cl + 3.2 * it + 2.4 * ab - 1.6 * cd + rng.normal(0, 1.1, len(u)))
    watch = np.clip(watch, 0.05, 60).round(2)

    p_hw = sigmoid(0.85 * it + 0.55 * ab - 0.45 * cd - 0.35)
    p_dis = sigmoid(0.75 * it + 0.35 * ab - 0.55)
    hw = (rng.random(len(u)) < p_hw).astype(int)
    dis = (rng.random(len(u)) < p_dis).astype(int)

    # 完成倾向：与观看时长、作业、讨论强相关，叠加潜在变量与月度节律
    learn_day = rng.integers(0, 487, len(u))          # 2024-09-01 起共 16 个月
    learn_date = pd.Timestamp("2024-09-01") + pd.to_timedelta(learn_day, unit="D")
    month = learn_date.month.to_numpy()
    season = np.where(np.isin(month, [3, 4, 9, 10]), 0.25, 0.0)   # 开学季完成率略高

    score = (0.72 * np.log1p(watch) + 0.95 * hw + 0.55 * dis
             + 0.45 * ab + 0.60 * it - 0.35 * cd + season
             + rng.normal(0, 0.85, len(u)))

    # 取分数最高的 N_POS 条为“完成”，使完成率精确等于 29.80%
    order = np.argsort(-score)
    finish = np.zeros(len(u), dtype=int)
    finish[order[:N_POS]] = 1

    behavior = pd.DataFrame({
        "user_id": user_ids[u],
        "course_id": course_ids[c],
        "watch_duration": watch,
        "submit_homework": hw,
        "join_discuss": dis,
        "finish_status": finish,
        "learn_date": learn_date.strftime("%Y-%m-%d"),
    })

    user = pd.DataFrame({
        "user_id": user_ids,
        "gender": gender,
        "age": age.astype(object),
        "education": edu.astype(object),
        "register_time": register_time.strftime("%Y-%m-%d"),
        "device_type": device,
    })

    # 学历缺失：填 unknown 后保留在 A，B 中剔除
    edu_na = rng.choice(N_USER, N_EDU_NA_USERS, replace=False)
    user.loc[edu_na, "education"] = np.nan

    # 注册时间需早于学习时间
    first_learn = behavior.groupby("user_id")["learn_date"].min()
    late = user["register_time"] > user["user_id"].map(first_learn)
    if late.any():
        user.loc[late, "register_time"] = (
            pd.to_datetime(user.loc[late, "user_id"].map(first_learn)) - pd.Timedelta(days=7)
        ).dt.strftime("%Y-%m-%d")

    return user, behavior


def inject_dirty(rng: np.random.Generator, user: pd.DataFrame,
                 behavior: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """注入采集环节常见的脏数据，保证每个清洗分支都有可清理对象。"""
    core = behavior.reset_index(drop=True)
    picks = rng.choice(len(core), N_DUP + N_AGE_NA_ROWS + N_GHOST + N_BAD_DATE, replace=False)
    dup_idx = picks[:N_DUP]
    age_idx = picks[N_DUP:N_DUP + N_AGE_NA_ROWS]
    ghost_idx = picks[N_DUP + N_AGE_NA_ROWS:N_DUP + N_AGE_NA_ROWS + N_GHOST]
    date_idx = picks[-N_BAD_DATE:]

    extra = [core.loc[dup_idx].copy()]                      # 完全重复

    # 年龄缺失的用户：档案存在但 age 为空，对应记录在整合时被剔除
    age_users = [f"UA{i:05d}" for i in range(N_AGE_NA_USERS)]
    age_df = core.loc[age_idx].copy()
    age_df["user_id"] = rng.choice(age_users, len(age_df))
    extra.append(age_df)
    age_profile = pd.DataFrame({
        "user_id": age_users,
        "gender": rng.choice(GENDERS, N_AGE_NA_USERS),
        "age": np.nan,
        "education": rng.choice(EDUS, N_AGE_NA_USERS),
        "register_time": pd.Timestamp("2023-01-01"),
        "device_type": rng.choice(DEVICES, N_AGE_NA_USERS),
    })
    user = pd.concat([user, age_profile], ignore_index=True)

    # 无档案记录（游客、测试账号）：user_id 不在档案表中
    ghost = core.loc[ghost_idx].copy()
    ghost["user_id"] = [f"UG{i:05d}" for i in range(len(ghost))]
    extra.append(ghost)

    # 学习日期非法：解析失败后整行剔除
    bad = core.loc[date_idx].copy()
    bad["learn_date"] = "2025-13-45"
    extra.append(bad)

    # 观看时长为负：采集异常，清洗时置 0（不删行）
    neg_idx = rng.choice(len(core), N_NEG_DURATION, replace=False)
    core.loc[neg_idx, "watch_duration"] = -core.loc[neg_idx, "watch_duration"]

    behavior = pd.concat([core] + extra, ignore_index=True)
    behavior = behavior.sample(frac=1.0, random_state=int(rng.integers(1e6))).reset_index(drop=True)
    return user, behavior


def main() -> None:
    parser = argparse.ArgumentParser(description="生成同构课程学习数据（可复现）")
    parser.add_argument("--out-dir", default=str(DATA_DIR))
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    user, behavior = build_core(rng)
    user, behavior = inject_dirty(rng, user, behavior)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    user.to_csv(out / "user_info.csv", index=False, encoding="utf-8-sig")
    behavior.to_csv(out / "course_behavior.csv", index=False, encoding="utf-8-sig")

    print(f"user_info.csv        {len(user)} 行")
    print(f"course_behavior.csv  {len(behavior)} 行（含注入脏数据）")
    print(f"有效记录目标         {N_CORE} 条，完成率目标 {N_POS / N_CORE * 100:.2f}%")
    print(f"输出目录             {out.resolve()}")


if __name__ == "__main__":
    main()