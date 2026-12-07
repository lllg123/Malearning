# 在线课程学习完成率预测 · 数据集构建（机器学习项目实战二）

## 一、项目简介

以在线教育平台的“学习预警”为业务背景，融合**用户档案**与**课程学习行为**两类数据源，
构建用于预测学员是否完成课程（`finish_status`：1 完成 / 0 未完成）的候选数据集，
完成数据盘点、质量清洗、多源整合与五套候选数据集的生成，为后续建模提供口径清晰、可复现的实验数据。

- 任务类型：表格数据 + 二分类
- 数据来源：`user_info.csv`（用户档案）+ `course_behavior.csv`（课程行为），主键 `user_id`
- 候选数据集：A—E 五套，分别对应“含噪声全量 / 去低质量 / 欠采样 / SMOTE 过采样 / 时序切分”
- 交付产物：各数据集 train/test 划分、`dataset_summary.csv`、`split_record.json`

## 二、目录结构

```
course_completion_project/
├── code/
│   ├── preprocess.py            # 清洗、多源整合、生成候选数据集 A—E
│   └── gen_report.py            # 绘制图表、生成实验报告 docx
├── data/                        # 原始数据（课程方提供，不入库）
│   ├── user_info.csv
│   └── course_behavior.csv
├── outputs/                     # 全部生成结果（不入库，可随时重跑）
│   ├── dataset_a~e_train/test.csv
│   ├── dataset_b.csv
│   ├── dataset_summary.csv      # 各数据集样本量与正样本占比汇总
│   └── split_record.json        # 清洗统计、划分方式、时间切分点
├── report/
│   └── 实验报告_课程完成率预测.docx
├── requirements.txt
├── .gitignore
└── README.md
```

## 三、运行方式

```bash
pip install -r requirements.txt

python code/preprocess.py      # 1. 读取 + 清洗 + 整合 -> outputs/
python code/gen_report.py      # 2. 出图 + 生成报告 -> outputs/fig_*.png、report/*.docx
```

脚本按“读取 → 清洗 → 合并 → 生成 A—E → 写汇总”五步执行，结束时在终端打印各数据集样本量与正样本占比。
两个路径参数可选，默认取项目内目录，不写也能跑：

```bash
python code/preprocess.py --raw-dir data --out-dir outputs
```

全部随机过程固定 `random_state=42`、`test_size=0.2`，重复运行结果完全一致。
`requirements.txt` 中 `imbalanced-learn` 仅用于生成 Dataset-D（SMOTE），未安装时脚本打印提示并跳过 D，A/B/C/E 正常生成。

## 四、方法要点

1. **两源整合**：行为表左连接用户档案，以 `gender`、`age` 为空判定“行为记录无对应档案”（游客、测试账号），整条剔除，避免用填补值污染特征。
2. **缺失分流处理**：`age` 缺失直接删行（重要特征，无法可靠填补）；`education` 缺失填 `unknown` 并保留，另设 Dataset-B 做敏感性对照，让“删”与“留”的差异可以被实验检验，而不是凭主观决定。
3. **五套候选数据集**：同一份清洗结果派生五种口径，把“数据质量”和“类别不平衡”两个变量拆开控制，见表 1。
4. **时序切分**：Dataset-E 以 `learn_date` 的 80% 分位点为界，前 80% 训练、后 20% 测试，模拟“用历史预测未来”，检验时间漂移下的泛化能力；其余数据集随机分层划分。
5. **合成样本不冒充真实记录**：SMOTE 生成的样本既无真实用户也无真实时间，Dataset-D 因此不输出 `user_id`、`learn_date`；`course_id` 属标识而非可插值变量，按特征空间最近的真实样本回填，使 D 与 B 的列结构保持可比。

表 1  五套候选数据集的设计口径

| 数据集 | 构造方式 | 设计意图 |
| --- | --- | --- |
| A | 全量样本，保留 `education=unknown`，不采样，随机 8:2 | 基线参照，保留全部噪声 |
| B | 剔除 `education=unknown`，不采样，随机 8:2 | 去低质量样本后的基础集 |
| C | B 上对负样本随机欠采样至 1:1，随机 8:2 | 消除类别不平衡，代价是丢样本 |
| D | B 上对正样本 SMOTE 至 1:1，随机 8:2 | 保留全部负样本，合成正样本 |
| E | B 按 `learn_date` 时间 8:2 切分（前 80% 训练） | 模拟线上预测，检验时序漂移 |

主用数据集为 B 与 E：B 用于模型基础性能对比，E 用于抗时间漂移验证；C、D 作为不平衡处理的对照组。

## 五、输出文件

| 文件 | 内容 |
| --- | --- |
| `dataset_a_train.csv` / `dataset_a_test.csv` | Dataset-A 划分结果 |
| `dataset_b.csv` | Dataset-B 全量 |
| `dataset_b_train.csv` / `dataset_b_test.csv` | Dataset-B 划分结果 |
| `dataset_c_train.csv` / `dataset_c_test.csv` | Dataset-C 划分结果 |
| `dataset_d_train.csv` / `dataset_d_test.csv` | Dataset-D 划分结果（无 `user_id`、`learn_date`） |
| `dataset_e_train.csv` / `dataset_e_test.csv` | Dataset-E 按时间切分 |
| `dataset_summary.csv` | 汇总表，含各集样本量、训练/测试条数与正样本占比，可直接贴进实验报告 |
| `split_record.json` | 清洗统计、数据集定义、划分方式与时间切分点 |
| `fig_1 ~ fig_5 *.png` | 实验图表：数据集规模、正样本占比、学历/设备完成率、逐月完成率趋势 |
| `report/实验报告_课程完成率预测.docx` | 实验报告，正文数字与图表均由 `outputs/` 产物生成 |

所有 csv 以 `utf-8-sig` 写出，Excel 直接双击不乱码；类别列保持原始字符串，编码方式留给建模阶段决定。

## 六、数据说明

- 字段清单见表 2。字段缺失或命名不符时脚本启动即报错并列出缺少哪几列，不会静默产出空表。
- `data/*.csv` 为课程方提供的教学数据，受使用范围限制，**不入库**；克隆仓库后需自行放入 `data/` 目录，目录结构与字段保持不变即可复现全部输出。
- 清洗各环节的处理条数写入 `outputs/split_record.json` 的 `clean_stats`，报告中的数字均以此为准。

表 2  原始数据字段说明

| 文件 | 字段 | 说明 |
| --- | --- | --- |
| `user_info.csv` | `user_id` | 用户唯一标识，与行为表关联 |
| | `gender` | 性别 |
| | `age` | 年龄，缺失即删除该用户 |
| | `education` | 学历，缺失填 `unknown` |
| | `register_time` | 注册时间 |
| | `device_type` | 主要学习设备 |
| `course_behavior.csv` | `user_id` | 用户标识，外键 |
| | `course_id` | 课程标识 |
| | `watch_duration` | 累计观看时长，负值视为采集异常置 0 |
| | `submit_homework` | 是否提交作业（0/1） |
| | `join_discuss` | 是否参与讨论（0/1） |
| | `finish_status` | 目标标签：1 完成，0 未完成 |
| | `learn_date` | 学习日期，用于 Dataset-E 时序切分 |
