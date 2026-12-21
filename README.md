# Malearning · 机器学习项目实战代码仓库

课程「机器学习」四次实战项目的完整代码、产物与文档。四次实践是同一套项目（在线课程学习完成率预测）的四个阶段：
选题与采集 → 数据集构建 → 建模实验 → 软件交付；另外保留了第一个实验（共享单车短时需求量预测）。

仓库地址：https://github.com/lllg123/Malearning

## 一、仓库结构

```
Malearning/
├── 01-选题与采集/           # 选题说明、同构数据生成（user_info / course_behavior）
├── 02-数据集构建/           # 清洗、多源融合、A—E 五套候选数据集、实验报告
├── 03-建模实验/             # 九环节建模评估、模型文件、建模实验报告
├── 04-软件交付/             # 「学习预警助手」桌面应用源码、安装程序、项目报告
└── bike_demand_project/     # 实验一：城市共享单车短时需求量预测
```

## 二、四阶段一览

| 阶段 | 主要工作 | 关键产物 |
| --- | --- | --- |
| 01 选题与采集 | 确定“学习预警”选题，重建两份同构数据并注入六类脏数据 | `data/user_info.csv`（20 120 行）、`data/course_behavior.csv`（44 252 行） |
| 02 数据集构建 | 清洗、按 `user_id` 融合、生成 A—E 五套候选数据集 | 43 642 条有效记录、完成率 29.80%、`split_record.json` |
| 03 建模实验 | 规则基线、六模型比较、调参、数据方案对比、阈值扫描、封存测试 | 随机森林 300 棵，封存测试集 F1 0.7834 / AUC 0.9367，阈值 0.41 |
| 04 软件交付 | tkinter 桌面应用、PyInstaller 打包、Inno Setup 安装程序 | 安装包 52.65 MB，四页签应用，`项目报告_学习预警助手.docx` |

## 三、运行环境

Python 3.10—3.12。各阶段依赖：

- 建模与分析：pandas 2.2.3、numpy 1.26.4、scikit-learn 1.4.0、imbalanced-learn 0.12.3、matplotlib 3.8.4、python-docx 1.1.2
- 打包：PyInstaller 6.11.1，**scipy 必须锁 1.11.4**（更高版本与 PyInstaller 6.11 的 hook 不兼容），Inno Setup 6
- 桌面应用运行：numpy + scipy + scikit-learn + joblib，不依赖 pandas 与 matplotlib

## 四、快速开始

```powershell
git clone https://github.com/lllg123/Malearning.git
cd Malearning

# 01 生成同构数据
python 01-选题与采集\代码\gen_data.py

# 02 清洗与切分（输出 dataset_a~e 与 split_record.json）
python 02-数据集构建\代码\preprocess.py

# 03 建模评估（约 100 秒，输出模型与 metrics.json）
python 03-建模实验\代码\train_eval.py

# 04 打包与安装（先装依赖与 PyInstaller，详见该目录 README）
cd 04-软件交付\代码
powershell -ExecutionPolicy Bypass -File build\build_exe.ps1
powershell -ExecutionPolicy Bypass -File build\build_installer.ps1
```

## 五、数据与复现说明

- 课程方的两份原始数据未下发，`01-选题与采集\代码\gen_data.py` 按原始字段、规模与统计规律重建同构数据并注入脏数据，使整条流水线无需外部数据即可跑通；若有真实数据，覆盖 `01-选题与采集\data\` 下同名文件即可。
- 所有随机过程固定种子 42，重复运行结果一致；报告中引用的每个数字都来自 `03-建模实验\outputs\metrics.json`，脚本内不硬编码指标。
- 原始数据与体量较大的中间数据集（`dataset_*.csv`、`predictions_test.csv`）不入库，可由脚本重新生成。
- 实验一（`bike_demand_project`）的内容与说明见该目录下的 README。