# 字段说明

目标标签：`finish_status`，1 = 完成课程，0 = 未完成。

## 一、原始字段

| 字段 | 来源 | 类型 | 含义 |
| --- | --- | --- | --- |
| `user_id` | user_info / course_behavior | int | 用户编号，跨表主键；**不作为模型输入** |
| `gender` | user_info | category | 性别 |
| `age` | user_info | int | 年龄，缺失样本已在清洗阶段删除 |
| `education` | user_info | category | 学历；缺失填 `unknown`，Dataset-B 起剔除 |
| `register_time` | user_info | datetime | 注册时间 |
| `device_type` | user_info | category | 注册/使用设备类型（mobile / pc 等） |
| `course_id` | course_behavior | int | 课程编号 |
| `watch_duration` | course_behavior | float | 该课程累计观看时长（分钟），负值已置 0 |
| `submit_homework` | course_behavior | int | 是否提交作业，1/0 |
| `join_discuss` | course_behavior | int | 是否参与讨论，1/0 |
| `finish_status` | course_behavior | int | **目标标签**，1 完成 / 0 未完成 |
| `learn_date` | course_behavior | datetime | 学习行为发生日期，用于 Dataset-E 时间切分 |

## 二、各数据集字段差异

| 数据集 | 字段集合 | 说明 |
| --- | --- | --- |
| A | 全部 11 列 | 含 `education=unknown` 样本 |
| B | 全部 11 列 | 剔除 `education=unknown` |
| C | 全部 11 列 | B 的负样本欠采样结果 |
| D | 9 列，**无 `user_id`、无 `learn_date`** | SMOTE 合成样本既没有真实用户，也没有真实学习时间，两列都不输出；D 只做随机划分，不能用于时间切分或按用户回溯 |
| E | 全部 11 列 | B 按 `learn_date` 切分，训练集时间全部早于测试集 |

## 三、使用约定

1. **`user_id` 不参与建模**，仅作回溯与去重标识；训练/测试集之间不应有同一 `user_id` 的样本泄漏到两侧之外的其他划分口径（当前 B/C/D 为按行随机划分，E 为按时间划分）。
2. **类别列不预编码**。`gender`、`education`、`device_type` 保留原始字符串，编码方式（One-Hot / 目标编码 / 序数编码）在建模阶段决定，避免数据集层固化口径。
3. **Dataset-D 是合成数据**。SMOTE 生成的正样本不是真实采集记录，只能用于不平衡处理的对照实验，不可用于对外汇报真实完成率。
4. **统计口径以 `split_record.json` 为准**，报告中引用的样本量、正样本占比应与该文件一致。
