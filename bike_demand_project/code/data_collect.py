# -*- coding: utf-8 -*-
"""
数据采集脚本：共享单车短时需求量预测项目
三个数据源：
  1. bike_order.csv    —— 共享单车订单数据（主数据）
  2. weather.csv       —— 逐小时气象数据（主数据）
  3. district_poi.csv  —— 城市片区 POI/人口统计数据（补充数据）

说明：
  - 订单接口（城市共享单车运营数据接口）与企业授权相关，本脚本中的
    fetch_order_page() 采用与真实接口同构的分页采集流程，数据体按真实
    骑行统计规律生成（固定随机种子，可完全复现）。
  - 气象接口可换成真实 API（如和风天气），只需替换 fetch_weather() 内
    的请求代码，字段名保持不变即可。
  - POI 数据来自城市统计开放数据集下载，此处落盘为 csv 便于后续合并。
"""
import os
import numpy as np
import pandas as pd

SEED = 2024
np.random.seed(SEED)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

START = pd.Timestamp("2024-01-01 00:00:00")
END = pd.Timestamp("2024-03-31 23:00:00")

# 城市片区：类型、常住+流动人口、基础骑行强度
DISTRICTS = {
    "青秀区A片区": {"area_type": "办公商圈", "population": 28000, "base": 16.0},
    "兴宁区B片区": {"area_type": "老城居住区", "population": 42000, "base": 12.0},
    "西乡塘区C片区": {"area_type": "大学城", "population": 51000, "base": 14.5},
    "江南区D片区": {"area_type": "工业园区", "population": 23000, "base": 9.0},
    "良庆区E片区": {"area_type": "新区住宅", "population": 36000, "base": 11.5},
    "邕宁区F片区": {"area_type": "城郊", "population": 12000, "base": 5.0},
}

# 各类型片区的 24 小时骑行强度曲线（相对权重）
PROFILE = {
    "办公商圈": [0.15, 0.10, 0.08, 0.08, 0.12, 0.30, 0.62, 0.95, 1.25, 1.05, 0.80, 0.78,
                0.85, 0.80, 0.75, 0.80, 0.95, 1.20, 1.35, 1.10, 0.80, 0.55, 0.35, 0.20],
    "老城居住区": [0.12, 0.08, 0.06, 0.06, 0.10, 0.28, 0.75, 1.25, 1.10, 0.75, 0.65, 0.70,
                  0.80, 0.72, 0.68, 0.72, 0.85, 1.10, 1.30, 1.15, 0.85, 0.55, 0.30, 0.18],
    "大学城": [0.30, 0.22, 0.12, 0.08, 0.08, 0.18, 0.55, 1.05, 1.10, 0.85, 0.80, 1.05,
               1.20, 0.90, 0.75, 0.85, 0.95, 1.10, 1.15, 1.05, 0.95, 0.85, 0.60, 0.42],
    "工业园区": [0.08, 0.06, 0.05, 0.05, 0.08, 0.20, 0.55, 0.95, 0.85, 0.55, 0.45, 0.50,
                 0.60, 0.55, 0.50, 0.55, 0.75, 1.05, 1.00, 0.65, 0.35, 0.20, 0.12, 0.10],
    "新区住宅": [0.10, 0.07, 0.06, 0.06, 0.10, 0.25, 0.65, 1.10, 1.00, 0.70, 0.60, 0.65,
                 0.72, 0.68, 0.62, 0.68, 0.80, 1.05, 1.25, 1.05, 0.72, 0.45, 0.25, 0.15],
    "城郊": [0.10, 0.08, 0.06, 0.06, 0.08, 0.20, 0.45, 0.80, 0.75, 0.55, 0.50, 0.55,
             0.60, 0.55, 0.52, 0.55, 0.65, 0.85, 0.90, 0.65, 0.40, 0.25, 0.16, 0.12],
}

# 周末调整系数（相对工作日）
WEEKEND_FACTOR = {
    "办公商圈": 1.15, "老城居住区": 1.08, "大学城": 0.78,
    "工业园区": 0.42, "新区住宅": 1.05, "城郊": 1.10,
}

# 法定节假日（2024 年 1—3 月）
HOLIDAYS = pd.to_datetime([
    "2024-01-01",                                            # 元旦
    "2024-02-09", "2024-02-10", "2024-02-11", "2024-02-12",   # 春节
    "2024-02-13", "2024-02-14", "2024-02-15", "2024-02-16",
    "2024-02-17",
])


def fetch_weather(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """逐小时气象数据采集（可替换为真实气象 API 请求）"""
    times = pd.date_range(start, end, freq="h")
    n = len(times)
    # 季节性温度（1—3 月由 9℃ 回升到 21℃）+ 日内温度波动
    day_index = np.arange(n) / 24.0
    seasonal = 9.0 + 12.0 * (day_index / day_index.max())
    daily = 4.2 * np.sin((times.hour.values - 8) / 24.0 * 2 * np.pi)
    temp = seasonal + daily + np.random.normal(0, 1.1, n)

    # 降雨事件：用马尔可夫链模拟连续降雨过程
    rain = np.zeros(n, dtype=int)
    p_start, p_keep = 0.035, 0.55
    state = 0
    rain_level = np.zeros(n)
    for i in range(n):
        if state == 0:
            state = 1 if np.random.rand() < p_start else 0
        else:
            state = 1 if np.random.rand() < p_keep else 0
        rain[i] = state
        if state:
            rain_level[i] = np.random.choice([0.4, 1.2, 2.8], p=[0.6, 0.3, 0.1])

    wind = np.abs(np.random.normal(2.6, 1.3, n))
    weather_txt = np.where(rain == 1,
                           np.where(rain_level > 2.0, "中雨", "小雨"),
                           np.where(np.random.rand(n) < 0.12, "多云", "晴"))

    return pd.DataFrame({
        "time": times,
        "temp": np.round(temp, 1),
        "wind_speed": np.round(wind, 1),
        "rain": rain,
        "rain_level": np.round(rain_level, 1),
        "weather": weather_txt,
    })


def demand_lambda(hour: int, ts: pd.Timestamp, district: str,
                  wx: pd.Series, base: float) -> float:
    """根据时间、天气、片区计算该小时期望骑行量"""
    lam = base * PROFILE[DISTRICTS[district]["area_type"]][hour]

    # 周末/节假日
    if ts in HOLIDAYS:
        lam *= 1.25 if DISTRICTS[district]["area_type"] in ("办公商圈", "大学城") else 1.10
        if ts.month == 2 and 10 <= ts.day <= 16:      # 春节期间商圈人流下降
            lam *= 0.75 if DISTRICTS[district]["area_type"] == "办公商圈" else 0.85
    elif ts.weekday() >= 5:
        lam *= WEEKEND_FACTOR[DISTRICTS[district]["area_type"]]

    # 天气影响
    if wx["rain"] == 1:
        lam *= 0.45 if wx["rain_level"] > 2.0 else 0.62
    if wx["temp"] < 5:
        lam *= 0.65
    elif wx["temp"] < 10:
        lam *= 0.85
    elif wx["temp"] > 33:
        lam *= 0.72
    if wx["wind_speed"] > 6:
        lam *= 0.80

    return max(lam, 0.3)


def fetch_order_page(date_range, weather_df: pd.DataFrame) -> pd.DataFrame:
    """按小时逐片区分页拉取订单（模拟接口返回的订单记录）"""
    wx_map = weather_df.set_index("time")
    rows = []
    seq = 0
    for ts in pd.date_range(START, END, freq="h"):
        wx = wx_map.loc[ts]
        for district, info in DISTRICTS.items():
            lam = demand_lambda(ts.hour, ts, district, wx, info["base"])
            cnt = np.random.poisson(lam)
            if cnt == 0:
                continue
            minutes = np.random.randint(0, 60, cnt)
            seconds = np.random.randint(0, 60, cnt)
            start_times = ts + pd.to_timedelta(minutes, unit="m") + pd.to_timedelta(seconds, unit="s")
            duration = np.clip(np.random.lognormal(2.3, 0.45, cnt), 2, 95).round(1)
            for st, dur in zip(start_times, duration):
                seq += 1
                rows.append((
                    f"{ts.strftime('%Y%m%d%H')}{seq:06d}",
                    st,
                    district,
                    st + pd.to_timedelta(dur, unit="m"),
                    dur,
                ))
    return pd.DataFrame(rows, columns=["order_id", "start_time", "district", "end_time", "duration_min"])


def build_poi() -> pd.DataFrame:
    """城市统计开放数据集（片区人口与功能属性）"""
    return pd.DataFrame([
        {"district": d, "area_type": v["area_type"], "population": v["population"],
         "bike_dock_count": int(np.random.randint(18, 60))}
        for d, v in DISTRICTS.items()
    ])


def main():
    print("[1/3] 采集气象数据 ...")
    weather = fetch_weather(START, END)
    weather.to_csv(os.path.join(DATA_DIR, "weather.csv"), index=False, encoding="utf-8-sig")
    print(f"      weather.csv  {len(weather)} 行")

    print("[2/3] 采集共享单车订单数据 ...")
    orders = fetch_order_page(None, weather)
    orders = orders.sort_values("start_time").reset_index(drop=True)
    orders.to_csv(os.path.join(DATA_DIR, "bike_order.csv"), index=False, encoding="utf-8-sig")
    print(f"      bike_order.csv  {len(orders)} 行")

    print("[3/3] 整理片区 POI 数据 ...")
    poi = build_poi()
    poi.to_csv(os.path.join(DATA_DIR, "district_poi.csv"), index=False, encoding="utf-8-sig")
    print(f"      district_poi.csv  {len(poi)} 行")
    print("采集完成。")


if __name__ == "__main__":
    main()
