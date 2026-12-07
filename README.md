# Malearning · 机器学习项目实战代码仓库

课程「机器学习」两个实验的完整代码与运行说明。两个实验共用同一套依赖版本（见表 1），
各自独立成目录，克隆后按各自 `README.md` 即可复现全部结果。

## 一、仓库结构

```
Malearning/
├── bike_demand_project/          # 实验一：城市共享单车短时需求量预测
│   ├── code/                     # 采集、预处理、建模评估、报告生成
│   ├── data/                     # 三份原始数据（订单 / 气象 / 片区）
│   ├── outputs/                  # 指标、预测结果、5 张实验图
│   ├── report/                   # 开题报告、实验报告
│   ├── requirements.txt
│   └── README.md
└── course_completion_project/    # 实验二：在线课程学习完成率预测（数据集构建）
    ├── code/                     # 清洗、多源整合、生成候选数据集 A—E
    ├── data/                     # 原始数据（课程方提供，不入库）
    ├── outputs/                  # 各数据集划分与汇总（不入库，可重跑）
    ├── report/                   # 实验报告
    ├── requirements.txt
    └── README.md
```

## 二、两个实验的分工

表 1  实验一览

| 项目 | 实验一 | 实验二 |
| --- | --- | --- |
| 业务背景 | 共享单车车辆调度 | 在线学习预警 |
| 任务类型 | 时序回归（预测片区未来一小时租借量） | 二分类（预测学员是否完成课程） |
| 数据来源 | 订单、气象、片区属性三源，按“时间 + 片区”融合 | 用户档案、课程行为两源，按 `user_id` 融合 |
| 主要工作 | 数据采集、特征工程、四模型对比与误差分析 | 数据清洗、缺失分流、五套候选数据集生成 |
| 入口脚本 | `code/data_collect.py` → `code/preprocess.py` → `code/train_eval.py` → `code/gen_report.py` | `code/preprocess.py` → `code/gen_report.py` |
| 核心产物 | 测试集 MAE 2.061 辆、R² 0.784（LightGBM） | `outputs/dataset_summary.csv`、`split_record.json`、实验报告 docx |

## 三、运行环境

两个实验的 `requirements.txt` 保持一致：pandas 2.2.3、numpy 1.26.4、scikit-learn 1.4.0、
matplotlib 3.8.4、python-docx 1.1.2；实验一另需 XGBoost 3.4.1 与 LightGBM 4.7.0，
实验二另需 imbalanced-learn 0.12.3（仅用于 SMOTE）。Python 3.10—3.12 均可。

## 四、快速开始

```bash
git clone https://github.com/lllg123/Malearning.git
cd Malearning

# 实验一
cd bike_demand_project
pip install -r requirements.txt
python code/data_collect.py
python code/preprocess.py
python code/train_eval.py

# 实验二
cd ../course_completion_project
pip install -r requirements.txt
# 将课程提供的 user_info.csv、course_behavior.csv 放入 data/
python code/preprocess.py
python code/gen_report.py
```

## 五、数据与复现说明

- 实验一的三份原始数据随仓库提供，`data_collect.py` 内置固定随机种子，数据可完全重建。
- 实验二的原始数据由课程方提供，受使用范围限制不入库，放入 `data/` 后运行脚本即可生成全部数据集。
- 两个实验的随机种子均固定为 42，重复运行结果一致；报告中引用的数字均来自 `outputs/` 下的产物文件。
