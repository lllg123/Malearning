# 机器学习实战（二）· 课程完成率预测数据集构建

基于用户档案与课程行为数据，构建用于预测**在线课程学习完成率**（`finish_status`：1 完成 / 0 未完成）的候选数据集，完成数据盘点、质量清洗、多源整合、EDA 支撑与多套候选数据集生成。

本仓库只托管**数据处理代码与运行说明**，原始数据与生成结果均不入库（见 `.gitignore`）。

## 一、目录结构

```
ml-course-completion/
├── data_process/
│   ├── make_dataset.py      # 数据清洗、多源整合、生成候选数据集 A–E
│   └── fields_desc.md       # 字段说明与数据集定义
├── raw_data/                # 原始数据（自行放置，不入库）
│   ├── user_info.csv
│   └── course_behavior.csv
├── output_dataset/          # 脚本输出（不入库，可随时重新生成）
├── requirements.txt
├── .gitignore
└── README.md
```

## 二、环境依赖

Python 3.9 及以上。

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

`requirements.txt` 中 `imbalanced-learn` 仅用于生成 Dataset-D（SMOTE）。未安装时脚本会自动跳过 D，其余数据集正常生成。

## 三、原始数据要求

把两份 csv 放到 `raw_data/` 目录：

| 文件 | 必需字段 | 说明 |
| --- | --- | --- |
| `user_info.csv` | `user_id, gender, age, education, register_time, device_type` | 用户档案，`user_id` 唯一 |
| `course_behavior.csv` | `user_id, course_id, watch_duration, submit_homework, join_discuss, finish_status, learn_date` | 课程行为，含目标标签 |

字段缺失会在启动时直接报错并列出缺哪几列，不会静默产出空表。

## 四、运行

```bash
python data_process/make_dataset.py
```

可选参数：

```bash
python data_process/make_dataset.py --raw-dir raw_data --out-dir output_dataset
```

脚本按 `读取 → 清洗 → 合并 → 生成 A–E → 写汇总` 五步执行，结束时在终端打印各数据集样本量与正样本占比。

## 五、清洗规则

| 问题 | 处理 | 依据 |
| --- | --- | --- |
| `course_behavior` 完全重复记录 | 去重 | 同一 user-course 重复采集属冗余 |
| `user_info.age` 缺失 | 删除该用户 | age 为重要特征，无法可靠填补 |
| `user_info.education` 缺失 | 填 `unknown` | 保留样本，另设 Dataset-B 做敏感性对照 |
| `watch_duration` 为负 | 置 0 | 采集异常，负时长无业务含义 |
| 行为表 `user_id` 在用户表不存在 | 剔除 | 游客/测试账号无用户属性，无法建模 |
| 时间字段 | 统一转 `datetime` | 供 Dataset-E 时间切分 |

每个环节的处理条数都会写入 `output_dataset/split_record.json` 的 `clean_stats`，可直接引用到报告。

## 六、候选数据集设计

| 数据集 | 构造方式 | 设计意图 |
| --- | --- | --- |
| A | 全量样本，保留 `education=unknown`，不采样，随机 8:2 | 基线参照，含全部噪声 |
| B | 剔除 `education=unknown`，不采样，随机 8:2 | 去低质量样本后的基础集 |
| C | B 上对负样本随机欠采样至 1:1，随机 8:2 | 消除类别不平衡，代价是丢样本 |
| D | B 上对正样本 SMOTE 至 1:1，随机 8:2 | 保留全部负样本，合成正样本 |
| E | B 按 `learn_date` 时间 8:2 切分（前 80% 训练） | 模拟线上预测，检验时序漂移下的泛化 |

随机划分统一 `random_state=42`、`test_size=0.2`、按标签分层。

**主用数据集为 B 与 E**：B 用于模型基础性能对比，E 用于抗时间漂移验证。C、D 作为不平衡处理的对照实验。

## 七、输出文件

| 文件 | 内容 |
| --- | --- |
| `dataset_a_train.csv` / `dataset_a_test.csv` | Dataset-A 划分结果 |
| `dataset_b.csv` | Dataset-B 全量 |
| `dataset_b_train.csv` / `dataset_b_test.csv` | Dataset-B 划分结果 |
| `dataset_c_train.csv` / `dataset_c_test.csv` | Dataset-C 划分结果 |
| `dataset_d_train.csv` / `dataset_d_test.csv` | Dataset-D 划分结果（无 `user_id`、`learn_date`） |
| `dataset_e_train.csv` / `dataset_e_test.csv` | Dataset-E 按时间切分 |
| `split_record.json` | 清洗统计、样本量、正样本占比、划分方式与切分时间点 |
| `dataset_summary.csv` | 汇总表，可直接贴进实验报告 |

所有 csv 以 `utf-8-sig` 写出，Excel 直接双击不乱码。

## 八、复现步骤

```bash
git clone <本仓库地址>
cd ml-course-completion
pip install -r requirements.txt
# 将 user_info.csv、course_behavior.csv 放入 raw_data/
python data_process/make_dataset.py
```

输出目录中的 `dataset_summary.csv` 应能复现报告中各数据集的样本量与正样本占比；若数字不一致，先核对原始数据版本与清洗统计。

## 九、读取示例

```python
import pandas as pd

train = pd.read_csv("output_dataset/dataset_b_train.csv")
test = pd.read_csv("output_dataset/dataset_b_test.csv")

X_train = train.drop(columns=["user_id", "learn_date", "finish_status"])
y_train = train["finish_status"]
```

类别列（`gender`、`education`、`device_type`）保持原始字符串，编码方式留给建模阶段决定，避免在数据集层固化编码口径。
