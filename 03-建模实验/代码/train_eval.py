# -*- coding: utf-8 -*-
"""建模实验（阶段三）

九个环节：
  1  建模任务与评价方式
  2  规则基线
  3  六种模型默认参数比较
  4  随机森林参数调整（6 组）
  5  数据方案比较（A—E，固定模型参数）
  6  案例分析
  7  三项改进（balanced_subsample / 阈值调整 / 软投票）
  8  稳定性检验（5 个随机种子）
  9  最终测试（B 封存测试集 + E 时序测试集）并导出部署模型

评价口径：Dataset-B 的测试集全程封存，第 2—8 步只在 B 的训练集内部再切 8:2
（fit / valid）上比较，第 9 步才用封存测试集报一次最终指标。

用法：
    python 代码/train_eval.py
输出：
    outputs/metrics.json、outputs/metrics.csv、outputs/*.csv
    models/final_model.joblib、models/deploy_model.joblib、models/model_meta.json
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (AdaBoostClassifier, HistGradientBoostingClassifier,
                              RandomForestClassifier, VotingClassifier)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                            f1_score, precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent.parent          # 03-建模实验
OUT_DIR = BASE_DIR / "outputs"
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR.parent / "02-数据集构建" / "outputs"

SEED = 42
VALID_SIZE = 0.2
N_JOBS = 4
TARGET = "finish_status"
NUM_COLS = ["age", "watch_duration", "submit_homework", "join_discuss"]
CAT_COLS = ["gender", "education", "device_type", "course_id"]
FEATURES = NUM_COLS + CAT_COLS
THRESHOLDS = np.arange(0.05, 0.951, 0.01)

OUT_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------------- 工具
def read_csv(name: str) -> pd.DataFrame:
    path = DATA_DIR / name
    if not path.exists():
        sys.exit(f"缺少数据文件 {path}，请先运行 02-数据集构建/代码/preprocess.py")
    return pd.read_csv(path).sort_index()


def metrics(y_true, y_prob, thr: float = 0.5) -> dict:
    y_pred = (y_prob >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "threshold": round(float(thr), 3),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def make_preprocessor(categories: dict | None = None, scale: bool = True) -> ColumnTransformer:
    """数值列标准化 + 类别列独热编码，统一输出稠密矩阵。"""
    num_steps = [("scaler", StandardScaler())] if scale else [("pass", "passthrough")]
    if categories is None:
        encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    else:
        encoder = OneHotEncoder(categories=[categories[c] for c in CAT_COLS],
                                handle_unknown="infrequent_if_exist",
                                min_frequency=None,
                                sparse_output=False)
    return ColumnTransformer(
        [("num", Pipeline(num_steps), NUM_COLS),
         ("cat", encoder, CAT_COLS)],
        sparse_threshold=0.0,
        verbose_feature_names_out=False,
    )


def build(model, categories=None, scale=True) -> Pipeline:
    return Pipeline([("prep", make_preprocessor(categories, scale)), ("model", model)])


def xy(df: pd.DataFrame):
    X = df[FEATURES].copy()
    for c in CAT_COLS:
        X[c] = X[c].astype(str)
    y = df[TARGET].astype(int).to_numpy()
    return X, y


def scan_threshold(y_true, y_prob) -> tuple[float, float]:
    best_thr, best_f1 = 0.5, -1.0
    for thr in THRESHOLDS:
        f1 = f1_score(y_true, (y_prob >= thr).astype(int), zero_division=0)
        if f1 > best_f1:
            best_thr, best_f1 = float(thr), float(f1)
    return round(best_thr, 2), round(float(best_f1), 4)


def pick_rows(df: pd.DataFrame, keys: pd.DataFrame, key_cols: list[str]):
    """按对齐键取行，返回与 keys 顺序一致的数据与命中掩码。

    A/B/C 保留 user_id + course_id，直接按业务主键对齐；D 是 SMOTE 结果，
    user_id 已被去掉，改用 8 个特征加标签构成的向量作键——合成样本是插值
    产物，几乎不会与真实样本逐位相同，因此真实行仍能被准确取出。
    同一键可能对应多行，保留首条。
    """
    idx = df.drop_duplicates(subset=key_cols).set_index(key_cols)
    want = pd.MultiIndex.from_frame(keys[key_cols])
    hit = want.isin(idx.index)
    return idx.reindex(want[hit]).reset_index(), hit


def log(msg: str) -> None:
    print(msg, flush=True)


# ----------------------------------------------------------------------------- 主流程
def main() -> None:
    t0 = time.time()
    result: dict = {}

    # ---------------- 1 建模任务与评价方式
    b_train_full = read_csv("dataset_b_train.csv")
    b_test = read_csv("dataset_b_test.csv")            # 全程封存
    X_tr, y_tr = xy(b_train_full)
    X_te, y_te = xy(b_test)

    X_fit, X_val, y_fit, y_val = train_test_split(
        X_tr, y_tr, test_size=VALID_SIZE, random_state=SEED, stratify=y_tr)

    result["task"] = {
        "target": TARGET,
        "features": FEATURES,
        "n_train_full": int(len(y_tr)),
        "n_fit": int(len(y_fit)),
        "n_valid": int(len(y_val)),
        "n_test_sealed": int(len(y_te)),
        "pos_rate_train": round(float(y_tr.mean()) * 100, 2),
        "pos_rate_test": round(float(y_te.mean()) * 100, 2),
    }
    log(f"[1] B 训练集 {len(y_tr)} 条（fit {len(y_fit)} / valid {len(y_val)}），"
        f"封存测试集 {len(y_te)} 条")

    # ---------------- 2 规则基线
    med = float(b_train_full.loc[b_train_full[TARGET] == 1, "watch_duration"].median())
    rule_prob = ((b_train_full.loc[X_val.index, "watch_duration"] >= med) &
                 (b_train_full.loc[X_val.index, "submit_homework"] == 1)).astype(float).to_numpy()
    result["rule"] = {"median_duration_finish": round(med, 2),
                      **metrics(y_val, rule_prob, 0.5)}
    result["rule"].pop("threshold")
    log(f"[2] 规则基线 F1 {result['rule']['f1']}  AUC {result['rule']['auc']}")

    # ---------------- 3 默认参数模型比较
    models = {
        "逻辑回归": LogisticRegression(max_iter=1000, random_state=SEED),
        "KNN": KNeighborsClassifier(n_neighbors=15),
        "决策树": DecisionTreeClassifier(random_state=SEED),
        "随机森林": RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=N_JOBS),
        "直方图梯度提升": HistGradientBoostingClassifier(random_state=SEED),
        "AdaBoost": AdaBoostClassifier(n_estimators=200, random_state=SEED),
    }
    compare = []
    for name, est in models.items():
        pipe = build(est).fit(X_fit, y_fit)
        prob = pipe.predict_proba(X_val)[:, 1]
        m = metrics(y_val, prob)
        m["model"] = name
        compare.append(m)
        log(f"[3] {name:<8} F1 {m['f1']:.4f}  AUC {m['auc']:.4f}")
    result["default_models"] = compare

    # ---------------- 4 随机森林参数调整
    grid = [
        {"n_estimators": 300, "max_depth": None, "min_samples_leaf": 1},
        {"n_estimators": 100, "max_depth": 8, "min_samples_leaf": 1},
        {"n_estimators": 300, "max_depth": 8, "min_samples_leaf": 1},
        {"n_estimators": 300, "max_depth": None, "min_samples_leaf": 5},
        {"n_estimators": 500, "max_depth": 12, "min_samples_leaf": 3},
        {"n_estimators": 300, "max_depth": 16, "min_samples_leaf": 10},
    ]
    tuning = []
    for cfg in grid:
        pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS, **cfg)).fit(X_fit, y_fit)
        prob = pipe.predict_proba(X_val)[:, 1]
        m = metrics(y_val, prob)
        m.update(cfg)
        m["label"] = f"{cfg['n_estimators']}/{cfg['max_depth'] or '不限'}/{cfg['min_samples_leaf']}"
        tuning.append(m)
        log(f"[4] {m['label']:<14} F1 {m['f1']:.4f}  AUC {m['auc']:.4f}")
    best_cfg = max(tuning, key=lambda d: d["f1"])
    result["tuning"] = tuning
    result["best_params"] = {k: best_cfg[k] for k in ("n_estimators", "max_depth", "min_samples_leaf")}
    best_cfg_clean = dict(result["best_params"])
    log(f"[4] 入选参数 {result['best_params']}  valid F1 {best_cfg['f1']}")

    # ---------------- 5 数据方案比较
    # A—D 均为随机切分，口径统一为“各自训练集拟合 → 在 B 的验证集上比较”，
    # 只保留该方案训练集中确实存在的行（C 欠采样、D 合成后行集不同），封存测试集不动；
    # E 为时间切分，它与 B 的随机切分不兼容，用 E 自己的时序测试集评价。
    schemes = [
        ("A 全量含 unknown", "dataset_a_train.csv", None),
        ("B 剔除 unknown", "dataset_b_train.csv", None),
        ("C 负样本欠采样 1:1", "dataset_c_train.csv", None),
        ("D SMOTE 正样本 1:1", "dataset_d_train.csv", None),
        ("E 时间切分", "dataset_e_train.csv", "dataset_e_test.csv"),
    ]
    scheme_rows = []
    keys_fit = b_train_full.loc[X_fit.index].reset_index(drop=True)
    keys_val = b_train_full.loc[X_val.index].reset_index(drop=True)
    for label, tr_name, te_name in schemes:
        tr = read_csv(tr_name)
        if te_name is None:
            key_cols = (["user_id", "course_id"] if "user_id" in tr.columns
                        else FEATURES + [TARGET])
            fit_df, _ = pick_rows(tr, keys_fit, key_cols)
            val_df, hit = pick_rows(tr, keys_val, key_cols)
            Xa, ya = xy(fit_df)
            pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                                **best_cfg_clean)).fit(Xa, ya)
            Xb, _ = xy(val_df)
            m = metrics(y_val[hit], pipe.predict_proba(Xb)[:, 1])
            m["eval_rows"] = int(hit.sum())
            m["fit_rows"] = int(len(fit_df))
        else:
            te = read_csv(te_name)
            Xa, ya = xy(tr)
            Xb, yb = xy(te)
            pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                                **best_cfg_clean)).fit(Xa, ya)
            m = metrics(yb, pipe.predict_proba(Xb)[:, 1])
            m["eval_rows"] = int(len(yb))
            m["fit_rows"] = int(len(tr))
        m["scheme"] = label
        scheme_rows.append(m)
        log(f"[5] {label:<18} F1 {m['f1']:.4f}  AUC {m['auc']:.4f}  评价 {m['eval_rows']} 条")
    result["schemes"] = scheme_rows

    # 主模型：B + 入选参数，只在本环节的 fit 子集上训练，valid 上评价
    base_pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                             **best_cfg_clean)).fit(X_fit, y_fit)
    prob_val = base_pipe.predict_proba(X_val)[:, 1]
    result["base_on_valid"] = metrics(y_val, prob_val)
    thr, best_f1 = scan_threshold(y_val, prob_val)
    result["threshold_scan"] = {"best_thr": thr, "best_f1": best_f1,
                                "default_f1": result["base_on_valid"]["f1"]}
    log(f"[5] 阈值搜索：{thr} 时 valid F1 {best_f1}（0.5 时 {result['base_on_valid']['f1']}）")

    # ---------------- 6 案例分析
    prob_val_s = pd.Series(base_pipe.predict_proba(X_val)[:, 1], index=X_val.index)
    val_df = b_train_full.loc[X_val.index, FEATURES + [TARGET]].copy()
    val_df["prob"] = prob_val_s
    cases = []

    def pick(cond, note):
        hit = val_df[cond].sort_values("prob")
        if hit.empty:
            return None
        row = hit.iloc[0]
        return {
            "user_id": str(row.get("user_id", b_train_full.loc[row.name, "user_id"])),
            "course_id": str(row["course_id"]),
            "age": int(row["age"]),
            "gender": str(row["gender"]),
            "education": str(row["education"]),
            "device_type": str(row["device_type"]),
            "watch_duration": float(row["watch_duration"]),
            "submit_homework": int(row["submit_homework"]),
            "join_discuss": int(row["join_discuss"]),
            "y_true": int(row[TARGET]),
            "prob": round(float(row["prob"]), 4),
            "note": note,
        }

    c1 = pick((val_df[TARGET] == 1) & (val_df["prob"].between(0.38, thr)),
              "临界漏判：真实完成，但概率落在阈值下方，不会被预警")
    c2 = pick((val_df[TARGET] == 0) & (val_df["prob"] >= 0.90)
              & (val_df["submit_homework"] == 1) & (val_df["join_discuss"] == 1),
              "高置信误判：作业与讨论都参与，却没有完成")
    c3 = pick((val_df[TARGET] == 1) & (val_df["prob"].between(thr, 0.58)),
              "临界命中：概率刚过阈值，预警成立但余量很小")
    for c in (c1, c2, c3):
        if c:
            cases.append(c)
    result["cases"] = cases
    log(f"[6] 代表案例 {len(cases)} 个")

    # ---------------- 7 改进
    improve = {}

    rf_bal = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                          class_weight="balanced_subsample",
                                          **best_cfg_clean)).fit(X_fit, y_fit)
    p_bal = rf_bal.predict_proba(X_val)[:, 1]
    # 该改进关注漏判，阈值取 0.5
    imp1 = metrics(y_val, p_bal, 0.5)
    imp1["miss_high_duration"] = int(
        ((y_val == 1) & (val_df["watch_duration"].to_numpy() > np.percentile(
            b_train_full["watch_duration"], 75)) & ((p_bal >= 0.5) == 0)).sum())
    improve["balanced"] = imp1
    log(f"[7] 改进一 balanced_subsample F1 {imp1['f1']}  召回 {imp1['recall']}")

    improve["threshold"] = {**metrics(y_val, prob_val, thr), "candidates": len(THRESHOLDS)}

    vote = VotingClassifier(
        estimators=[("rf", RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS, **best_cfg_clean)),
                    ("hgb", HistGradientBoostingClassifier(random_state=SEED)),
                    ("lr", LogisticRegression(max_iter=1000, random_state=SEED))],
        voting="soft", n_jobs=N_JOBS)
    vote_pipe = build(vote).fit(X_fit, y_fit)
    p_vote = vote_pipe.predict_proba(X_val)[:, 1]
    improve["voting"] = metrics(y_val, p_vote, 0.5)
    improve["voting_thr"] = metrics(y_val, p_vote, thr)
    log(f"[7] 改进二 阈值 {thr} F1 {improve['threshold']['f1']}；"
        f"改进三 软投票 F1 {improve['voting']['f1']}")

    # 阈值曲线（供报告作图）
    curve = []
    for t in np.arange(0.1, 0.901, 0.02):
        pr = (prob_val >= t).astype(int)
        curve.append({"thr": round(float(t), 2),
                      "precision": round(float(precision_score(y_val, pr, zero_division=0)), 4),
                      "recall": round(float(recall_score(y_val, pr, zero_division=0)), 4),
                      "f1": round(float(f1_score(y_val, pr, zero_division=0)), 4)})
    result["threshold_curve"] = curve
    result["improve"] = improve
    result["selected"] = {"params": best_cfg_clean, "threshold": thr,
                          "class_weight": None, "note": "B 训练集 + 入选参数 + 阈值调整"}

    # ---------------- 8 稳定性检验
    # 同一份 fit 子集训练，只在 valid 上评价，避免训练集自评
    seeds = [42, 7, 2024, 1234, 8888]
    stab = []
    for s in seeds:
        p0 = build(RandomForestClassifier(n_estimators=300, random_state=s, n_jobs=N_JOBS)
                   ).fit(X_fit, y_fit).predict_proba(X_val)[:, 1]
        p1 = build(RandomForestClassifier(random_state=s, n_jobs=N_JOBS, **best_cfg_clean)
                   ).fit(X_fit, y_fit).predict_proba(X_val)[:, 1]
        m0 = metrics(y_val, p0, 0.5)["f1"]
        m1 = metrics(y_val, p1, thr)["f1"]
        stab.append({"seed": s, "initial_f1": m0, "final_f1": m1})
        log(f"[8] seed {s:<5} 初始 {m0:.4f}  最终 {m1:.4f}")
    init = np.array([d["initial_f1"] for d in stab])
    fin = np.array([d["final_f1"] for d in stab])
    result["stability"] = {"rows": stab,
                           "initial_mean": round(float(init.mean()), 4),
                           "initial_std": round(float(init.std()), 4),
                           "final_mean": round(float(fin.mean()), 4),
                           "final_std": round(float(fin.std()), 4)}

    # ---------------- 9 最终测试
    final_pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                              **best_cfg_clean)).fit(X_tr, y_tr)
    p_te = final_pipe.predict_proba(X_te)[:, 1]
    result["final_test_b"] = metrics(y_te, p_te, thr)
    result["final_test_b_default"] = metrics(y_te, p_te, 0.5)

    e_tr, e_te = read_csv("dataset_e_train.csv"), read_csv("dataset_e_test.csv")
    Xe_tr, ye_tr = xy(e_tr)
    Xe_te, ye_te = xy(e_te)
    e_pipe = build(RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                          **best_cfg_clean)).fit(Xe_tr, ye_tr)
    result["final_test_e"] = metrics(ye_te, e_pipe.predict_proba(Xe_te)[:, 1], thr)
    log(f"[9] 封存测试集 F1 {result['final_test_b']['f1']}  AUC {result['final_test_b']['auc']}；"
        f"E 时序测试 F1 {result['final_test_e']['f1']}")

    # 测试集预测明细与特征重要性
    pred_df = b_test[["user_id", "course_id", TARGET] + FEATURES].copy()
    pred_df["prob"] = np.round(p_te, 4)
    pred_df["pred"] = (p_te >= thr).astype(int)
    pred_df.to_csv(OUT_DIR / "predictions_test.csv", index=False, encoding="utf-8-sig")

    ohe = final_pipe.named_steps["prep"].named_transformers_["cat"]
    cat_names = list(ohe.get_feature_names_out(CAT_COLS))
    names = NUM_COLS + cat_names
    imp = pd.DataFrame({"feature": names,
                        "importance": np.round(final_pipe.named_steps["model"].feature_importances_, 6)}
                       ).sort_values("importance", ascending=False)
    imp.to_csv(OUT_DIR / "feature_importance.csv", index=False, encoding="utf-8-sig")
    result["feature_importance"] = imp.head(12).to_dict("records")

    pd.DataFrame(compare).to_csv(OUT_DIR / "metrics.csv", index=False, encoding="utf-8-sig")
    joblib.dump(final_pipe, MODEL_DIR / "final_model.joblib", compress=9)

    # 部署模型：类别固定、按列序号取列，推理时只需 numpy 数组，应用端不必装 pandas
    cats = {c: sorted(b_train_full[c].astype(str).unique().tolist()) for c in CAT_COLS}
    num_idx = list(range(len(NUM_COLS)))
    cat_idx = list(range(len(NUM_COLS), len(FEATURES)))
    prep = ColumnTransformer(
        [("num", Pipeline([("scaler", StandardScaler())]), num_idx),
         ("cat", OneHotEncoder(categories=[cats[c] for c in CAT_COLS],
                               handle_unknown="infrequent_if_exist",
                               sparse_output=False), cat_idx)],
        sparse_threshold=0.0, verbose_feature_names_out=False)
    deploy = Pipeline([("prep", prep),
                       ("model", RandomForestClassifier(random_state=SEED, n_jobs=N_JOBS,
                                                        **best_cfg_clean))])
    deploy.fit(X_tr[FEATURES].to_numpy(dtype=object), y_tr)
    p_deploy = deploy.predict_proba(X_te[FEATURES].to_numpy(dtype=object))[:, 1]
    result["deploy_parity"] = {
        "max_abs_diff_vs_final": round(float(np.abs(p_deploy - p_te).max()), 8),
        "f1": metrics(y_te, p_deploy, thr)["f1"],
    }
    log(f"[9] 部署模型与训练模型最大概率偏差 {result['deploy_parity']['max_abs_diff_vs_final']}")
    joblib.dump(deploy, MODEL_DIR / "deploy_model.joblib", compress=9)
    meta = {
        "features": FEATURES,
        "num_cols": NUM_COLS,
        "cat_cols": CAT_COLS,
        "categories": cats,
        "threshold": thr,
        "target": TARGET,
        "params": best_cfg_clean,
        "metrics_b": result["final_test_b"],
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(MODEL_DIR / "model_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    result["artifacts"] = {
        "final_model_mb": round((MODEL_DIR / "final_model.joblib").stat().st_size / 1024 / 1024, 2),
        "deploy_model_mb": round((MODEL_DIR / "deploy_model.joblib").stat().st_size / 1024 / 1024, 2),
    }
    result["elapsed_sec"] = round(time.time() - t0, 1)
    with open(OUT_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    log(f"\n完成，用时 {result['elapsed_sec']} 秒；模型 "
        f"{result['artifacts']['final_model_mb']} MB / 部署模型 "
        f"{result['artifacts']['deploy_model_mb']} MB")


if __name__ == "__main__":
    main()