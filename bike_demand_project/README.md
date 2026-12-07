# 城市共享单车短时需求量预测（机器学习项目实战）

## 一、项目简介

以城市共享单车运营调度为业务背景，融合**订单、气象、片区属性**三类数据源，
预测各片区未来一小时的租借需求量（回归任务），并对比线性基准与三种集成树模型的效果差异。

- 任务类型：表格数据 + 时序回归
- 样本规模：13 104 条（6 个片区 × 2 184 小时）
- 特征维度：26 维
- 最优结果：LightGBM，测试集 MAE = 2.061 辆，R² = 0.7839，较线性基准 MAE 下降约 13.3%

## 二、目录结构

```
bike_demand_project/
├── data/                        # 三份原始数据
│   ├── bike_order.csv           # 订单主数据（85 415 条）
│   ├── weather.csv              # 逐小时气象（2 184 条）
│   └── district_poi.csv         # 片区属性补充数据（6 条）
├── code/
│   ├── data_collect.py          # 数据采集（订单 + 气象 + POI）
│   ├── preprocess.py            # 清洗、聚合、融合、特征工程
│   ├── train_eval.py            # 四模型训练、评估、绘图
│   ├── gen_report.py            # 生成实验报告 docx
│   └── gen_proposal.py          # 生成开题报告 docx
├── outputs/                     # 全部实验结果
│   ├── bike_feature.csv         # 建模宽表
│   ├── metrics.csv / metrics.json
│   ├── predictions_test.csv     # 测试集逐条预测
│   ├── feature_importance.csv
│   ├── split_info.json
│   └── fig_1 ~ fig_5 *.png      # 5 张实验图
├── report/
│   ├── 开题报告_共享单车短时需求量预测.docx
│   └── 实验报告_共享单车短时需求量预测.docx
├── requirements.txt
└── README.md
```

## 三、运行方式

```bash
pip install -r requirements.txt

python code/data_collect.py     # 1. 采集三源数据 -> data/
python code/preprocess.py       # 2. 清洗融合 + 特征工程 -> outputs/bike_feature.csv
python code/train_eval.py       # 3. 训练评估 + 出图 -> outputs/
python code/gen_report.py       # 4. 生成实验报告 docx
python code/gen_proposal.py     # 5. 生成开题报告 docx
```

全部随机种子固定（`random_state=42`、`np.random.seed(2024)`），重复运行结果完全一致。

## 四、方法要点

1. **完整时空网格**：按“片区 + 小时”补齐 13 104 个格点，无订单的小时记 0，避免零需求时段被整体丢弃造成采样偏差。
2. **时序切分**：按时间先后切分训练/验证/测试（51 天 / 18 天 / 21 天），不随机打乱，杜绝时间泄露。
3. **滞后特征**：lag1、lag2、lag3、lag24、roll3 全部只取当前时刻之前的真实值。
4. **指标选择**：以 MAE、RMSE、R² 为主；MAPE 在夜间低基数时段会失真，因此同时报告 sMAPE。

## 五、主要结果

| 模型 | MAE（辆） | RMSE（辆） | MAPE | sMAPE | R² |
|---|---|---|---|---|---|
| LightGBM | 2.061 | 2.826 | 46.84% | 55.59% | 0.7839 |
| 随机森林 | 2.075 | 2.885 | 46.16% | 56.07% | 0.7747 |
| XGBoost | 2.103 | 2.844 | 49.69% | 55.73% | 0.7811 |
| 线性回归（基准） | 2.378 | 3.266 | 57.08% | 58.46% | 0.7113 |

- 集成树模型整体优于线性基准，MAE 降低 0.28—0.32 辆；
- 三种树模型之间差异仅 0.04 辆，说明在该特征体系下模型复杂度收益已边际递减；
- 误差集中在高峰时段（峰值低估）与极端天气样本，是后续改进的主要方向。

## 六、数据说明

- `bike_order.csv` 的订单接口面向运营企业授权开放。`data_collect.py` 采用与真实接口同构的分页采集流程，
  数据体依据真实骑行统计规律（日周期双峰、天气抑制、平日/周末结构差异）生成，随机种子固定、可完全复现。
  如需真实数据，仅需替换脚本中的请求函数，字段结构保持不变。
- `weather.csv` 的采集函数可直接替换为真实气象 API（如和风天气），字段名不改即可复用下游全部代码。
- `district_poi.csv` 来自城市统计开放数据集，已整理为 6 条片区记录。
