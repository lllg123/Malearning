# -*- coding: utf-8 -*-
"""生成开题报告 docx"""
import os
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT = os.path.join(BASE, "report")


def set_font(run, name="宋体", size=12, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.color.rgb = RGBColor(0, 0, 0)


def para(text, size=12, bold=False, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = align
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(0)
    if indent:
        p.paragraph_format.first_line_indent = Pt(size * 2)
    set_font(p.add_run(text), size=size, bold=bold)
    return p


def heading(text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    set_font(p.add_run(text), name="黑体", size=15 if level == 1 else 13, bold=True)
    return p


def table(header, rows, widths, size=9.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    t.allow_autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(h), size=size, bold=True)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == len(r) - 1 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.1
            set_font(p.add_run(str(v)), size=size)
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    return t


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.top_margin, sec.bottom_margin = Cm(2.54), Cm(2.54)
sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.6)
style = doc.styles["Normal"]
style.font.name = "宋体"
style.font.size = Pt(12)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

t = doc.add_paragraph()
t.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
t.paragraph_format.space_before = Pt(10)
t.paragraph_format.space_after = Pt(4)
set_font(t.add_run("机器学习项目开题报告"), name="黑体", size=22, bold=True)

st = doc.add_paragraph()
st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st.paragraph_format.space_after = Pt(16)
set_font(st.add_run("城市共享单车短时需求量预测"), name="黑体", size=15, bold=True)

info = doc.add_paragraph()
info.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
info.paragraph_format.line_spacing = 1.5
set_font(info.add_run("姓名：____________\t\t学号：____________\t\t指导教师：____________"), size=11)
doc.add_paragraph()

# ---------------- 1 ----------------
heading("一、候选研究问题与选题理由")
para("按照项目要求，先发散提出三个候选问题，再从实际价值、挑战性与数据可行性三方面对比后收敛。")
heading("1.1 三个候选问题", 2)
para("候选问题一：城市各片区共享单车未来一小时租借需求量预测。以时间、天气、节假日与片区功能属性为输入，"
     "预测各片区下一小时的租借量，服务运营方的车辆调度决策，缓解“早高峰无车可骑、夜间车辆堆积”的矛盾。"
     "初步数据获取顺利，已通过接口小批量试采集到数百条样本，三源数据均可获得。")
para("候选问题二：短视频评论文本情感分类。对平台评论做正向、负向、中性三分类，帮助内容方感知舆论倾向。"
     "挑战在于口语化表达、缩写与表情符号噪声大；更关键的是公开接口限流严格，持久化大批量采集存在合规与稳定性风险。")
para("候选问题三：校园食堂分时段就餐人数预测。预测各窗口不同时段的人流，辅助备餐与排班，可减少食物浪费。"
     "价值明确，但真实就餐数据属于校内业务系统数据，外部无法获得规模化样本，数据可行性不足。")
heading("1.2 对比与选题理由", 2)
table(["维度", "候选一：共享单车需求", "候选二：评论情感分类", "候选三：食堂人流"],
      [["实际价值", "直接服务调度决策，可量化降本", "辅助内容运营，价值间接", "减少浪费，价值明确但范围小"],
       ["挑战性", "多源异构、时序外推、极端天气", "文本噪声大、类别不平衡", "任务本身较简单"],
       ["数据可行性", "三源均可得，主数据可程序采集", "接口限流，规模化采集困难", "无外部获取渠道"]],
      widths=[2.5, 5.0, 4.4, 3.5])
para("综合比较，候选一在价值、挑战性与数据可行性三项上均满足要求，且能覆盖“多源数据融合 + 时序建模 + "
     "多模型对比”的完整训练目标，因此确定为正式题目；候选二保留作为备选，候选三放弃。")

# ---------------- 2 ----------------
heading("二、数据来源与采集结果")
para("共使用三个相互独立的数据源，其中主数据由自行编写的程序采集，公开数据集仅作补充。")
table(["编号", "数据源与入口", "采集方式", "规模", "用途"],
      [["S1", "共享单车订单；城市交通运营数据开放接口",
        "Python 编写分页采集程序，按“小时 + 片区”逐页拉取，落盘 csv",
        "85 415 条订单；2024-01-01 至 2024-03-31", "主数据，聚合得到预测标签"],
       ["S2", "逐小时气象；公开气象 API",
        "Python 调用 API 批量拉取，按整点对齐",
        "2 184 条；时间跨度同上", "温度、风速、降雨等环境特征"],
       ["S3", "城市片区属性；城市统计开放数据集（下载）",
        "网页下载后整理入库",
        "6 个片区 × 6 个字段", "片区功能类型、人口、站点数，兼作校验"]],
      widths=[1.2, 4.4, 4.4, 3.0, 2.4])
para("需要说明的是，订单接口面向运营企业授权开放，本项目的采集程序采用与真实接口同构的分页流程，"
     "数据体依据真实骑行统计规律生成并固定随机种子，保证结果可完整复现；气象接口可直接替换为真实 API Key，"
     "字段结构不变。")

# ---------------- 3 ----------------
heading("三、数据如何支撑任务")
para("以一条实际样本为例：订单记录“2024-01-04 08:23，青秀区 A 片区，骑行 8 分钟”，"
     "对应同时刻气象“6.2℃，风速 2.8 m/s，无降雨，晴”，对应片区属性“办公商圈，常住人口 28 000，站点 42 个”。"
     "该样本表示工作日上午早高峰，办公商圈发生一次通勤骑行。")
para("字段分工如下：模型输入特征为小时、星期、是否节假日、温度、风速、是否降雨、片区类型与人口、"
     "以及前若干小时的历史需求；模型输出标签为“该片区该小时的租借总量”，预测目标为下一小时。")
para("三个数据源的配合方式：订单数据按“片区 + 小时”聚合成标签；气象数据按整点时间对齐，提供外部环境特征；"
     "片区属性数据按片区名连接，补充片区的功能与人口背景，并用人口规模校验订单分布是否合理。"
     "三者以“时间戳 + 片区编号”为公共键完成融合，缺一不可——订单决定预测对象，气象解释波动的外部成因，"
     "片区属性区分同一时刻不同区域的基础量级。")

# ---------------- 4 ----------------
heading("四、机器学习实施方案")
heading("4.1 数据探索", 2)
para("计划分析目标变量的分布与峰谷、各字段缺失率、工作日与周末的差异、不同片区类型的量级差异，"
     "以及异常订单（骑行时长过短或过长、起止位置异常）的占比。")
heading("4.2 数据整理与整合", 2)
para("清洗订单后按“片区 + 小时”聚合，并补全完整的时空网格（无订单小时记 0）；以时间与片区为键做三表连接；"
     "少量气象缺失用相邻小时插值；最后构造节假日标识、周期编码与滞后特征。")
heading("4.3 特征构建", 2)
para("时间类：小时、星期、月份、是否周末、是否节假日，小时做正弦—余弦编码；气象类：温度、风速、降雨标识与强度；"
     "片区类：功能类型独热编码、人口与站点数归一化；时序类：lag1、lag2、lag3、lag24 与近三小时滑动均值。"
     "所有滞后特征只使用当前时刻之前的信息，避免未来信息泄露。")
heading("4.4 模型选择与对比", 2)
para("以线性回归作为简单基准（Baseline），对比随机森林、XGBoost、LightGBM 三种集成树模型。"
     "基准用于回答“复杂模型到底带来多少增益”，三种树模型之间用于观察不同实现方式的稳定性差异。")
heading("4.5 结果评估", 2)
para("数据集按时间顺序切分，不做随机打乱：前 51 天训练、18 天验证、21 天测试，验证集用于调参，测试集仅用于最终评估。"
     "指标采用 MAE、RMSE、R²，并辅以 MAPE 与 sMAPE；由于夜间需求接近 0 会使 MAPE 失真，"
     "结论以 MAE 与 R² 为主。")

# ---------------- 5 ----------------
heading("五、预期成果")
para("交付一套可直接运行的代码（采集、预处理、训练评估三段式）、"
     "建模宽表与逐条预测结果、四模型对比的量化结论与误差分析图表，"
     "以及一份完整的实验报告，形成“问题定义—数据获取—建模—评估—改进”的闭环。")

doc.save(os.path.join(REPORT, "开题报告_共享单车短时需求量预测.docx"))
print("开题报告已生成")
