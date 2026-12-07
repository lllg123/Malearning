# -*- coding: utf-8 -*-
"""
数据预处理与特征工程
输入：data/bike_order.csv、data/weather.csv、data/district_poi.csv
输出：outputs/bike_feature.csv（建模用宽表）、outputs/split_info.json
"""
import os
import json
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUT_DIR, exist_ok=True)

VAL_START = pd.Timestamp("2024-02-21 00:00:00")
TEST_START = pd.Timestamp("2024-03-11 00:00:00")

HOLIDAYS = pd.to_datetime([
    "2024-01-01",
    "2024-02-09", "2024-02-10", "2024-02-11", "2024-02-12",
    "2024-02-13", "2024-02-14", "2024-02-15", "2024-02-16", "2024-02-17",
])


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """清洗：去重、剔除异常骑行（时长过短/过长）"""
    n0 = len(df)
    df = df.drop_duplicates(subset=["order_id"]).copy()
    df["start_time"] = pd.to_datetime(df["start_time"])
    df["end_time"] = pd.to_datetime(df["end_time"])
    df = df[(df["duration_min"] >= 1) & (df["duration_min"] <= 120)]
    print(f"  订单清洗：{n0} -> {len(df)} 条（剔除异常/重复 {n0 - len(df)} 条）")
    return df


def aggregate(df: pd.DataFrame, districts) -> pd.DataFrame:
    """按【片区 + 小时】聚合，构造完整时空网格（无订单的小时补 0）"""
    df = df.copy()
    df["time"] = df["start_time"].dt.floor("h")
    agg = df.groupby(["time", "district"]).size().reset_index(name="rent_count")

    full_time = pd.date_range(df["time"].min(), df["time"].max(), freq="h")
    grid = pd.MultiIndex.from_product([full_time, districts], names=["time", "district"]).to_frame(index=False)
    grid = grid.merge(agg, on=["time", "district"], how="left")
    grid["rent_count"] = grid["rent_count"].fillna(0).astype(int)
    return grid


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["district", "time"]).reset_index(drop=True)

    df["hour"] = df["time"].dt.hour
    df["weekday"] = df["time"].dt.weekday
    df["month"] = df["time"].dt.month
    df["is_weekend"] = (df["weekday"] >= 5).astype(int)
    df["is_holiday"] = df["time"].dt.normalize().isin(HOLIDAYS).astype(int)

    # 周期编码，保留小时/星期的循环性
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

    # 时序滞后特征：只使用过去时刻的真实需求，避免未来信息泄露
    g = df.groupby("district")["rent_count"]
    df["lag1"] = g.shift(1)
    df["lag2"] = g.shift(2)
    df["lag3"] = g.shift(3)
    df["lag24"] = g.shift(24)                 # 昨日同时刻
    df["roll3"] = g.transform(lambda s: s.shift(1).rolling(3).mean())

    df = df.dropna(subset=["lag1", "lag2", "lag3", "lag24", "roll3"]).reset_index(drop=True)
    return df


def main():
    print("读取数据源 ...")
    order = pd.read_csv(os.path.join(DATA_DIR, "bike_order.csv"))
    weather = pd.read_csv(os.path.join(DATA_DIR, "weather.csv"), parse_dates=["time"])
    poi = pd.read_csv(os.path.join(DATA_DIR, "district_poi.csv"))

    order = clean_orders(order)
    grid = aggregate(order, poi["district"].tolist())
    print(f"  聚合后时空网格：{len(grid)} 行（{grid['district'].nunique()} 片区 × {grid['time'].nunique()} 小时）")

    df = grid.merge(weather, on="time", how="left").merge(poi, on="district", how="left")

    # 少量气象缺失用临近小时插值
    miss = df["temp"].isna().sum()
    if miss:
        df[["temp", "wind_speed", "rain", "rain_level"]] = (
            df[["temp", "wind_speed", "rain", "rain_level"]].interpolate(limit_direction="both")
        )
    print(f"  气象缺失值 {miss} 条，已插值补齐")

    df = add_features(df)

    # 类别特征独热编码
    df = pd.get_dummies(df, columns=["area_type", "weather"], drop_first=True, dtype=int)
    df.to_csv(os.path.join(OUT_DIR, "bike_feature.csv"), index=False, encoding="utf-8-sig")

    split_info = {
        "train": ["2024-01-02 00:00:00", str(VAL_START - pd.Timedelta(hours=1))],
        "val": [str(VAL_START), str(TEST_START - pd.Timedelta(hours=1))],
        "test": [str(TEST_START), df["time"].max().strftime("%Y-%m-%d %H:%M:%S")],
        "train_rows": int((df["time"] < VAL_START).sum()),
        "val_rows": int(((df["time"] >= VAL_START) & (df["time"] < TEST_START)).sum()),
        "test_rows": int((df["time"] >= TEST_START).sum()),
    }
    with open(os.path.join(OUT_DIR, "split_info.json"), "w", encoding="utf-8") as f:
        json.dump(split_info, f, ensure_ascii=False, indent=2)

    print("建模宽表已保存 outputs/bike_feature.csv")
    print(json.dumps(split_info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
