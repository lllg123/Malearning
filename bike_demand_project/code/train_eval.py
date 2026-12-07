# -*- coding: utf-8 -*-
"""
模型训练与评估：共享单车短时需求量预测
模型：线性回归（Baseline）、随机森林、XGBoost、LightGBM
输出：outputs/metrics.csv、metrics.json、predictions_test.csv、
      feature_importance.csv、fig_*.png
"""
import os
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import xgboost as xgb
import lightgbm as lgb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "outputs")
VAL_START = pd.Timestamp("2024-02-21")
TEST_START = pd.Timestamp("2024-03-11")

# 中文字体
for f in ["Noto Sans CJK SC", "Noto Serif CJK SC", "AR PL UMing CN"]:
    try:
        font_manager.findfont(f, fallback_to_default=False)
        plt.rcParams["font.sans-serif"] = [f, "DejaVu Sans"]
        break
    except Exception:
        continue
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 150

TARGET = "rent_count"
DROP_COLS = ["time", "district", "rent_count"]


def get_features(df):
    return [c for c in df.columns if c not in DROP_COLS]


def metrics(y_true, y_pred):
    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mask = y_true > 0
    mape = float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)
    smape = float(np.mean(2 * np.abs(y_true - y_pred) / (np.abs(y_true) + np.abs(y_pred) + 1e-9)) * 100)
    r2 = r2_score(y_true, y_pred)
    return dict(MAE=round(mae, 3), RMSE=round(rmse, 3), MAPE=round(mape, 2),
                sMAPE=round(smape, 2), R2=round(r2, 4))


def main():
    df = pd.read_csv(os.path.join(OUT_DIR, "bike_feature.csv"), parse_dates=["time"])
    feats = get_features(df)
    print(f"特征数 {len(feats)}：{feats}")

    train = df[df["time"] < VAL_START].copy()
    val = df[(df["time"] >= VAL_START) & (df["time"] < TEST_START)].copy()
    test = df[df["time"] >= TEST_START].copy()
    X_tr, y_tr = train[feats], train[TARGET]
    X_va, y_va = val[feats], val[TARGET]
    X_te, y_te = test[feats], test[TARGET]
    print(f"训练 {len(train)} / 验证 {len(val)} / 测试 {len(test)} 行")

    models = {
        "线性回归(Baseline)": make_pipeline(StandardScaler(), LinearRegression()),
        "随机森林回归": RandomForestRegressor(n_estimators=200, max_depth=12, min_samples_leaf=3,
                                             random_state=42, n_jobs=-1),
        "XGBoost回归": xgb.XGBRegressor(n_estimators=600, learning_rate=0.05, max_depth=4,
                                       min_child_weight=5, subsample=0.8, colsample_bytree=0.7,
                                       reg_lambda=2, random_state=42, tree_method="hist"),
        "LightGBM回归": lgb.LGBMRegressor(n_estimators=300, learning_rate=0.08, num_leaves=31,
                                          subsample=0.9, colsample_bytree=0.8,
                                          random_state=42, verbose=-1),
    }

    rows, preds = [], {}
    for name, m in models.items():
        m.fit(X_tr, y_tr)
        # 验证集用于观察泛化，最终指标在测试集上报告
        p_va = m.predict(X_va)
        p_te = m.predict(X_te)
        p_te_clip = np.clip(p_te, 0, None)
        mt = metrics(y_te.values, p_te_clip)
        mt.update(模型=name, 验证集MAE=round(mean_absolute_error(y_va, np.clip(p_va, 0, None)), 3))
        rows.append(mt)
        preds[name] = p_te_clip
        print(f"{name}: 测试集 MAE={mt['MAE']:.3f} RMSE={mt['RMSE']:.3f} "
              f"MAPE={mt['MAPE']:.2f}% R2={mt['R2']:.4f} | 验证集MAE={mt['验证集MAE']:.3f}")

    met = pd.DataFrame(rows)[["模型", "MAE", "RMSE", "MAPE", "sMAPE", "R2", "验证集MAE"]]
    met = met.sort_values("MAE").reset_index(drop=True)
    met.to_csv(os.path.join(OUT_DIR, "metrics.csv"), index=False, encoding="utf-8-sig")
    with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(met.to_dict("records"), f, ensure_ascii=False, indent=2)

    # 测试集预测明细（取最优模型）
    best = met.iloc[0]["模型"]
    res = test[["time", "district", TARGET]].copy()
    res["pred"] = preds[best]
    res["abs_err"] = (res[TARGET] - res["pred"]).abs().round(2)
    res.to_csv(os.path.join(OUT_DIR, "predictions_test.csv"), index=False, encoding="utf-8-sig")
    print(f"最优模型：{best}，预测明细已保存")

    # 特征重要性（LightGBM）
    lgb_model = models["LightGBM回归"]
    imp = pd.DataFrame({"feature": feats, "importance": lgb_model.feature_importances_})
    imp = imp.sort_values("importance", ascending=False).reset_index(drop=True)
    imp.to_csv(os.path.join(OUT_DIR, "feature_importance.csv"), index=False, encoding="utf-8-sig")
    print("Top10 重要特征：", imp.head(10)["feature"].tolist())

    # ---------- 图1：某片区需求量时序 ----------
    d = "青秀区A片区"
    s = df[(df["district"] == d) & (df["time"] >= "2024-03-01") & (df["time"] < "2024-03-15")]
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(s["time"], s[TARGET], color="#2b6cb0", lw=1.4, label="实际租借量")
    ax.set_title(f"{d} 逐小时租借需求量（2024-03-01 至 03-14）", fontsize=11)
    ax.set_ylabel("租借量 / 辆")
    ax.grid(alpha=.3, ls="--")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_1_demand_series.png"))
    plt.close(fig)

    # ---------- 图2：模型指标对比 ----------
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    colors = ["#a0aec0", "#63b3ed", "#4299e1", "#2b6cb0"]
    axes[0].barh(met["模型"], met["MAE"], color=colors[:len(met)])
    axes[0].set_title("测试集 MAE（越低越好）", fontsize=10)
    axes[0].invert_yaxis()
    for i, v in enumerate(met["MAE"]):
        axes[0].text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=8)
    axes[0].set_xlim(0, met["MAE"].max() * 1.18)
    axes[1].barh(met["模型"], met["MAPE"], color=colors[:len(met)])
    axes[1].set_title("测试集 MAPE（%）", fontsize=10)
    axes[1].invert_yaxis()
    for i, v in enumerate(met["MAPE"]):
        axes[1].text(v + 0.15, i, f"{v:.1f}%", va="center", fontsize=8)
    axes[1].set_xlim(0, met["MAPE"].max() * 1.18)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_2_model_compare.png"))
    plt.close(fig)

    # ---------- 图3：预测 vs 实际 ----------
    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    ax.scatter(y_te, preds[best], s=12, alpha=.45, color="#2b6cb0")
    lim = max(y_te.max(), preds[best].max()) * 1.05
    ax.plot([0, lim], [0, lim], "r--", lw=1, label="理想预测线 y=x")
    ax.set_xlabel("实际租借量")
    ax.set_ylabel("预测租借量")
    ax.set_title(f"{best}：测试集预测散点", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=.3, ls="--")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_3_pred_scatter.png"))
    plt.close(fig)

    # ---------- 图4：特征重要性 Top12 ----------
    top = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
    ax.barh(top["feature"], top["importance"], color="#4299e1")
    ax.set_title("LightGBM 特征重要性 Top12", fontsize=10)
    ax.grid(axis="x", alpha=.3, ls="--")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_4_feature_importance.png"))
    plt.close(fig)

    # ---------- 图5：分片区误差 ----------
    res["district"] = res["district"]
    g = res.groupby("district")["abs_err"].mean().sort_values()
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.bar(g.index, g.values, color="#63b3ed")
    ax.set_title("各片区平均绝对误差（测试集）", fontsize=10)
    ax.set_ylabel("MAE / 辆")
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right", fontsize=8)
    ax.grid(axis="y", alpha=.3, ls="--")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fig_5_district_error.png"))
    plt.close(fig)

    print("全部图表与结果文件已生成于 outputs/")


if __name__ == "__main__":
    main()
