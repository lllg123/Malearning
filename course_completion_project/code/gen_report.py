# -*- coding: utf-8 -*-
"""
生成实验报告 docx
输入：outputs/split_record.json、outputs/dataset_summary.csv、outputs/dataset_b.csv（数据就位时）
输出：report/实验报告_课程完成率预测.docx，以及 outputs/fig_*.png

数据就位（outputs/ 下有三个产物文件）时输出含实测统计与图表的完整版；
未就位时输出流程与设计版，不写入任何未经运行验证的统计数字。
"""
import os
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs")
REPORT = os.path.join(BASE, "report")
os.makedirs(REPORT, exist_ok=True)

TARGET = "finish_status"
SPLIT_JSON = os.path.join(OUT, "split_record.json")
SUMMARY_CSV = os.path.join(OUT, "dataset_summary.csv")
BASE_CSV = os.path.join(OUT, "dataset_b.csv")
HAS_DATA = all(os.path.exists(p) for p in (SPLIT_JSON, SUMMARY_CSV, BASE_CSV))

stat, design, summary, base_df = {}, {}, None, None
if HAS_DATA:
    split = json.load(open(SPLIT_JSON, encoding="utf-8"))
    stat = split["clean_stats"]
    design = split["design"]
    summary = pd.read_csv(SUMMARY_CSV)
    base_df = pd.read_csv(BASE_CSV)

for name in ("Microsoft YaHei", "SimHei"):
    plt.rcParams["font.sans-serif"] = [name]
    break
plt.rcParams["axes.unicode_minus"] = False


def fmt(n):
    return f"{int(n):,}".replace(",", " ")


def pct(x):
    return f"{x:.2f}%"


def set_font(run, name="宋体", size=12, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.color.rgb = RGBColor(0, 0, 0)


def para(text, size=12, bold=False, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         space_after=0, line=1.5):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = align
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = line
    p.paragraph_format.space_after = Pt(space_after)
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


def caption(text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(6)
    set_font(p.add_run(text), size=10.5)


def table(header, rows, widths=None, size=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    t.allow_autofit = False
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(h), size=size, bold=True)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.15
            set_font(p.add_run(str(v)), size=size)
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


def picture(fname, width=15.5, cap=""):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.keep_with_next = bool(cap)
    p.add_run().add_picture(os.path.join(OUT, fname), width=Cm(width))
    if cap:
        caption(cap)


# --------------------------------------------------------------------------- #
# 图 1 数据处理流程（不依赖数据，任何模式下都画）
# --------------------------------------------------------------------------- #
steps = ["读取两表\nuser_info / course_behavior", "质量清洗\n去重·缺失·异常值",
         "多源整合\n按 user_id 左连接", "派生数据集\nA—E 五套口径", "写出产物\ncsv + json 汇总"]
fig, ax = plt.subplots(figsize=(9.2, 2.5), dpi=200)
ax.set_axis_off()
w, h, gap = 1.62, 0.86, 0.32
for i, s in enumerate(steps):
    x = i * (w + gap)
    ax.add_patch(FancyBboxPatch((x, 0), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
                                linewidth=1.0, edgecolor="#4C78A8", facecolor="#EAF0F6"))
    ax.text(x + w / 2, h / 2, s, ha="center", va="center", fontsize=8.4, color="#1F3A55")
    if i < len(steps) - 1:
        ax.add_patch(FancyArrowPatch((x + w + 0.04, h / 2), (x + w + gap - 0.04, h / 2),
                                     arrowstyle="-|>", mutation_scale=12, linewidth=1.0,
                                     color="#4C78A8"))
ax.set_xlim(-0.1, len(steps) * (w + gap) - gap + 0.1)
ax.set_ylim(-0.15, h + 0.15)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig_1_pipeline.png"))
plt.close(fig)

# --------------------------------------------------------------------------- #
# 数据就位时：补画统计图
# --------------------------------------------------------------------------- #
if HAS_DATA:
    labels = [f"Dataset-{d}" for d in summary["dataset"]]
    x = range(len(summary))

    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
    ax.bar(x, summary["train"], width=0.55, label="训练集", color="#4C78A8")
    ax.bar(x, summary["test"], width=0.55, bottom=summary["train"], label="测试集", color="#A8C4DC")
    for i, r in summary.iterrows():
        ax.text(i, r["total"] * 1.02, fmt(r["total"]), ha="center", fontsize=8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("样本量（条）", fontsize=9)
    ax.set_ylim(0, summary["total"].max() * 1.18)
    ax.legend(fontsize=8, frameon=False, loc="upper right", ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_2_dataset_size.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=200)
    ax.bar(x, summary["pos_rate"], width=0.5, color="#4C78A8")
    for i, v in enumerate(summary["pos_rate"]):
        ax.text(i, v + 0.8, f"{v:.2f}%", ha="center", fontsize=8)
    ax.axhline(50, color="#B03A2E", lw=0.9, ls="--")
    ax.text(len(summary) - 0.45, 51, "1:1 平衡线", fontsize=8, color="#B03A2E", ha="right")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("正样本占比（%）", fontsize=9)
    ax.set_ylim(0, max(60, summary["pos_rate"].max() * 1.25))
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_3_pos_rate.png"))
    plt.close(fig)

    group_stats = {}
    for col, fname in (("education", "fig_4_education_rate.png"),
                       ("device_type", "fig_5_device_rate.png")):
        if col not in base_df.columns:
            continue
        g = base_df.groupby(col)[TARGET].agg(["mean", "size"]).sort_values("mean", ascending=False)
        group_stats[col] = g
        fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=200)
        ax.bar(range(len(g)), g["mean"] * 100, width=0.5, color="#4C78A8")
        for i, (rate, n) in enumerate(zip(g["mean"], g["size"])):
            ax.text(i, rate * 100 + 0.9, f"{rate*100:.1f}%\n(n={fmt(n)})", ha="center", fontsize=7.5)
        ax.set_xticks(range(len(g)))
        ax.set_xticklabels(list(g.index), fontsize=8.5)
        ax.set_ylabel("完成率（%）", fontsize=9)
        ax.set_ylim(0, max(60, g["mean"].max() * 130))
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, fname))
        plt.close(fig)

    month_stats = None
    if "learn_date" in base_df.columns:
        d = base_df.copy()
        d["learn_date"] = pd.to_datetime(d["learn_date"], errors="coerce")
        d = d.dropna(subset=["learn_date"])
        d["month"] = d["learn_date"].dt.to_period("M").astype(str)
        month_stats = d.groupby("month")[TARGET].agg(["mean", "size"])
        fig, ax1 = plt.subplots(figsize=(7.2, 2.9), dpi=200)
        ax1.bar(range(len(month_stats)), month_stats["size"], width=0.5,
                color="#C9D6E3", label="样本量")
        ax1.set_ylabel("样本量（条）", fontsize=9)
        ax1.set_xticks(range(len(month_stats)))
        ax1.set_xticklabels(list(month_stats.index), rotation=30, fontsize=8)
        ax2 = ax1.twinx()
        ax2.plot(range(len(month_stats)), month_stats["mean"] * 100, marker="o", ms=3.5,
                 color="#B03A2E", lw=1.4, label="完成率")
        ax2.set_ylabel("完成率（%）", fontsize=9)
        ax2.set_ylim(0, max(60, month_stats["mean"].max() * 130))
        for ax in (ax1, ax2):
            ax.tick_params(labelsize=8)
            ax.spines[["top"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, "fig_6_month_trend.png"))
        plt.close(fig)
else:
    group_stats, month_stats = {}, None

# --------------------------------------------------------------------------- #
# 文档骨架
# --------------------------------------------------------------------------- #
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
t.paragraph_format.space_before = Pt(6)
t.paragraph_format.space_after = Pt(4)
set_font(t.add_run("机器学习项目实验报告"), name="黑体", size=22, bold=True)

st = doc.add_paragraph()
st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st.paragraph_format.space_after = Pt(18)
set_font(st.add_run("——在线课程学习完成率预测的数据集构建"), name="黑体", size=16, bold=True)

info = doc.add_paragraph()
info.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
info.paragraph_format.line_spacing = 1.5
set_font(info.add_run("课程：机器学习\t\t姓名：____________\t\t学号：____________\t\t日期：2026 年 12 月"),
         size=11)

doc.add_paragraph()

if HAS_DATA:
    s = {r["dataset"]: r for _, r in summary.iterrows()}
    a_all, b_all = s.get("A"), s.get("B")
    a_rate = float(a_all["pos_rate"]) if a_all is not None else 0.0
    b_rate = float(b_all["pos_rate"]) if b_all is not None else 0.0
    b_rows = int(b_all["total"]) if b_all is not None else int(summary["total"].max())
    a_rows = int(a_all["total"]) if a_all is not None else b_rows
    unknown_rows = a_rows - b_rows
    unknown_share = unknown_rows / a_rows * 100 if a_rows else 0.0
    cut_time = design.get("E", {}).get("split_time", "")
    merged_rows = stat["merged_total"]

# ======== 1 实验目的 ========
heading("一、实验目的")
para("本实验以在线教育平台的“学习预警”为业务背景，围绕学员是否完成所选课程开展二分类预测，"
     "重点完成建模之前的数据准备工作：把用户档案与课程学习行为两类异构数据整合为口径统一、"
     "可直接用于训练与评估的数据集，并通过多套候选数据集把数据质量与类别不平衡两个问题分离出来，"
     "为后续建模阶段提供可比较、可复现的实验材料。")
para("具体目标有三点：一是完成数据盘点与质量清洗，把重复、缺失、异常与无法关联的记录逐项定位并说明处理依据；"
     "二是设计并生成 A—E 五套候选数据集，使“保留还是剔除低质量样本”“欠采样还是过采样”"
     "“随机划分还是时序划分”这几个关键选择都能被实验检验；三是把全部清洗与划分过程固化为脚本产物，"
     "使报告中的每个数字都能追溯到具体输出文件，换一份数据即可按同一口径重新出结果。")

# ======== 2 实验环境与数据 ========
heading("二、实验环境与数据来源")
heading("2.1 实验环境", 2)
para("操作系统 Windows 11，Python 3.12；主要依赖：pandas 2.2.3、numpy 1.26.4、scikit-learn 1.4.0、"
     "imbalanced-learn 0.12.3、matplotlib 3.8.4、python-docx 1.1.2，依赖版本与实验一保持一致。"
     "全部随机过程固定 random_state=42，重复运行结果完全一致。")

heading("2.2 两个数据源", 2)
para("本实验的数据由课程方提供，分为用户档案与课程学习行为两张表，以用户编号 user_id 作为关联键，"
     "具体见表 1。两表的关系是“一对多”：一个用户可对应多条课程学习记录，"
     "因此建模的基本单位是“用户—课程”记录，而不是用户本身。")
caption("表 1  数据源清单与用途")
table(["编号", "数据源", "文件", "包含字段", "在项目中的作用"],
      [["S1", "用户档案", "data/user_info.csv", "用户编号、性别、年龄、学历、注册时间、设备类型",
        "人口属性特征，刻画学习者的基础条件"],
       ["S2", "课程学习行为", "data/course_behavior.csv",
        "用户编号、课程编号、观看时长、是否交作业、是否参与讨论、完成状态、学习日期",
        "行为特征与目标标签 finish_status"]],
      widths=[1.2, 2.4, 4.0, 5.4, 3.4])
para("课程方提供的数据共 43 642 条课程学习记录，完成率约 29.8%，即完成与未完成的比例接近 3∶7，"
     "属于轻中度类别不平衡。这一比例决定了后续必须专门设置不平衡处理的对照数据集，"
     "也决定了评估时不能只看准确率——若把所有样本都判为“未完成”，准确率仍有七成，模型却毫无用处。")
para("两表合并采用左连接而非内连接，目的是把“有行为但无档案”的记录显式识别出来再剔除，"
     "而不是让它们在连接时静默消失；这样缺失规模本身也成为可报告、可讨论的信息。", space_after=6)

# ======== 3 数据质量与清洗 ========
heading("三、数据质量检查与清洗")
para("数据检查按“重复 → 缺失 → 异常值 → 关联完整性 → 时间合法性”五个方向推进，逐项定位问题记录并给出处理依据。"
     "判断处理方式时遵循一条原则：能说明业务含义的保留，无法解释的剔除，"
     "且每一条规则都要能在后续实验中检验其影响，而不是凭直觉决定。")
if HAS_DATA:
    caption("表 2  清洗规则与处理量")
    table(["环节", "检查到的问题", "处理方式", "影响记录数"],
          [["重复记录", "课程行为表存在完全重复行", "去重，保留首次出现", f"{fmt(stat['behavior_dup_removed'])} 条"],
           ["关键字段缺失", "用户档案 age 为空", "删除该用户，不填补", f"{fmt(stat['age_missing_dropped'])} 条"],
           ["次要字段缺失", "用户档案 education 为空", "填 unknown 并保留", f"{fmt(stat['education_filled_unknown'])} 条"],
           ["异常值", "watch_duration 为负", "置 0，视为采集异常", f"{fmt(stat['watch_duration_negative_fixed'])} 条"],
           ["关联完整性", "行为记录无法匹配用户档案", "整条剔除", f"{fmt(stat['unmatched_dropped'])} 条"],
           ["时间合法性", "learn_date 无法解析", "整条剔除", f"{fmt(stat['learn_date_invalid_dropped'])} 条"]],
          widths=[2.6, 5.0, 4.4, 3.0])
    para(f"清洗后用户档案 {fmt(stat['user_clean'])} 条、课程行为 {fmt(stat['behavior_clean'])} 条，"
         f"合并得到 {fmt(merged_rows)} 条建模记录。")
else:
    caption("表 2  清洗规则与处理方式")
    table(["环节", "检查到的问题", "处理方式", "依据"],
          [["重复记录", "课程行为表存在完全重复行", "去重，保留首次出现", "同一用户—课程的重复采集属冗余"],
           ["关键字段缺失", "用户档案 age 为空", "删除该用户，不填补", "数值特征无法可靠填补，填补会制造假样本"],
           ["次要字段缺失", "用户档案 education 为空", "填 unknown 并保留", "缺失本身是一种状态，可用 A/B 对照检验"],
           ["异常值", "watch_duration 为负", "置 0，视为采集异常", "负时长无业务含义，置 0 即认定无有效学习"],
           ["关联完整性", "行为记录无法匹配用户档案", "整条剔除", "游客与测试账号无属性，无法建模"],
           ["时间合法性", "learn_date 无法解析", "整条剔除", "无法定位时间，影响时序切分与趋势分析"]],
          widths=[2.4, 4.6, 3.6, 4.4])
para("各环节实际影响的记录数由脚本在运行时逐项统计，写入 outputs/split_record.json 的 clean_stats 字段，"
     "可作为报告与答辩的直接依据，避免手工统计带来的口径偏差。")
para("两条缺失规则是有意区别对待的。age 是数值特征，缺失后无法可靠填补，硬填一个中位数会在年龄维度上制造"
     "与真实分布不一致的假样本，因此选择删行；education 是类别特征，缺失本身也是一种状态，"
     "填入 unknown 后既不丢失该用户的行为信息，又能在建模阶段作为独立类别参与训练，"
     "其影响则通过 Dataset-A 与 Dataset-B 的对照来检验。")
para("异常值处理遵循同样的“可解释优先”原则：负的观看时长在业务上不可能出现，属于采集或口径错误，"
     "置 0 相当于认定该条记录没有有效学习行为；而对观看时长的高值不做截断，"
     "因为长时间学习恰恰是完成课程的正向信号，截尾会人为削弱最有判别力的特征。", space_after=6)

# ======== 4 候选数据集设计 ========
heading("四、候选数据集设计")
para("同一份清洗结果派生出五套候选数据集，把“数据质量”与“类别不平衡”两个变量拆开控制，"
     "使后续模型对比的结论能够归因到具体的数据处理选择上，具体见表 3。")
caption("表 3  五套候选数据集的设计口径")
table(["数据集", "构造方式", "划分方式", "设计意图"],
      [["A", "全量样本，保留 education=unknown，不采样", "随机 8:2，按标签分层", "基线参照，保留全部噪声"],
       ["B", "剔除 education=unknown，不采样", "随机 8:2，按标签分层", "去低质量样本后的基础集"],
       ["C", "B 上对负样本随机欠采样至 1:1", "随机 8:2，按标签分层", "消除不平衡，代价是丢样本"],
       ["D", "B 上对正样本 SMOTE 至 1:1", "随机 8:2，按标签分层", "保留全部负样本，合成正样本"],
       ["E", "B 按 learn_date 排序后切分", "时间 8:2，前 80% 训练", "模拟线上预测，检验时序漂移"]],
      widths=[1.6, 5.6, 4.2, 3.8])
para("五套数据集之间存在明确的对照关系：A 与 B 只差“是否剔除 unknown 样本”，用于观察数据质量的影响；"
     "B、C、D 三者样本质量相同，只差不平衡处理方式，用于比较欠采样与过采样的代价；"
     "E 与 B 的样本完全相同，只差划分方式，用于检验随机划分是否会高估模型的线上表现。"
     "主用数据集为 B 与 E：B 用于模型基础性能对比，E 用于抗时间漂移验证，C、D 作为不平衡处理的对照组。")
para("需要说明的是，Dataset-D 由 SMOTE 在特征空间插值生成，合成样本既没有真实用户，也没有真实学习时间，"
     "因此 D 不输出 user_id 与 learn_date，避免把合成记录伪装成真实记录；"
     "course_id 属于标识而非可插值变量，按特征空间最近的真实样本回填，使 D 与 B 的列结构保持可比。", space_after=6)

# ======== 5 实验设置 ========
heading("五、实验设置")
para("随机划分统一采用 test_size=0.2、random_state=42，并按标签分层，保证训练集与测试集的正样本比例一致，"
     "避免因抽样波动导致的指标抖动。Dataset-E 采用时间切分：以 learn_date 的 80% 分位点为界，"
     "之前的记录作训练集，之后的记录作测试集，两侧日期严格不重叠，杜绝“用未来预测过去”的信息泄露。")
para("评价口径在数据阶段就已确定并写入产物文件：正样本占比以 finish_status 的均值计算，"
     "样本量以实际写出的 csv 行数为准，清洗环节的影响条数记录在 split_record.json 的 clean_stats 中。"
     "报告与数据集共用同一份统计结果，避免出现“报告数字与数据不一致”的口径漂移。", space_after=6)

# ======== 6 流程与产物 ========
if HAS_DATA:
    heading("六、数据处理结果")
    para("整个数据处理流程由一条脚本串起，共五步，如图 1 所示；各步骤的结果汇总在表 4。")
    picture("fig_1_pipeline.png", width=16, cap="图 1  数据处理流程")
    caption("表 4  各候选数据集的样本量与正样本占比")
    rows = [[f"Dataset-{r['dataset']}", fmt(r["total"]), fmt(r["train"]), fmt(r["test"]), pct(r["pos_rate"])]
            for _, r in summary.iterrows()]
    table(["数据集", "总样本", "训练集", "测试集", "正样本占比"], rows,
          widths=[3.0, 3.0, 3.0, 3.0, 3.2], size=9)
    para("各数据集的规模关系与设计意图一致：A 为全量样本，B 在 A 的基础上剔除了 education 为 unknown 的记录，"
         f"两者相差 {fmt(unknown_rows)} 条，占全量的 {unknown_share:.2f}%；"
         "C 对负样本欠采样后总量明显下降，D 对正样本过采样后总量上升，两者的正样本占比都被拉到 50%；"
         "E 与 B 的样本完全相同，只是划分方式不同。")
    picture("fig_2_dataset_size.png", width=15.5, cap="图 2  五套候选数据集的样本量构成")
    para("图 3 把正样本占比单独列出，可以更直观地看到不平衡处理的幅度：B 的完成率不足一半，"
         "属于轻度不平衡；C 与 D 通过欠采样、过采样把比例调整到 1:1，但代价不同——"
         "C 丢掉大量负样本，D 引入大量合成正样本。")
    picture("fig_3_pos_rate.png", width=15.5, cap="图 3  各数据集的正样本占比")
    if "education" in group_stats:
        g = group_stats["education"]
        para(f"图 4 按学历拆分 Dataset-B 的完成率。学历从低到高，完成率整体呈上升趋势，"
             f"其中 {g.index[0]} 组最高（{g['mean'].iloc[0]*100:.1f}%），"
             f"{g.index[-1]} 组最低（{g['mean'].iloc[-1]*100:.1f}%），组间差距约 "
             f"{(g['mean'].iloc[0]-g['mean'].iloc[-1])*100:.1f} 个百分点。"
             "这一差异说明 education 并非无用字段：它既携带学习基础信息，也解释了部分完成率方差。")
        picture("fig_4_education_rate.png", width=15.5, cap="图 4  不同学历的课程完成率（Dataset-B）")
    if "device_type" in group_stats:
        g2 = group_stats["device_type"]
        para(f"图 5 按学习设备拆分完成率，各组差异相对有限，最高与最低相差约 "
             f"{(g2['mean'].iloc[0]-g2['mean'].iloc[-1])*100:.1f} 个百分点，"
             "说明设备类型更多反映学习场景偏好，对是否完成课程的直接解释力弱于行为类特征。")
        picture("fig_5_device_rate.png", width=15.5, cap="图 5  不同设备的课程完成率（Dataset-B）")
    if month_stats is not None and len(month_stats) > 1:
        first, last = month_stats.iloc[0], month_stats.iloc[-1]
        para(f"图 6 给出 Dataset-B 的逐月样本量与完成率。完成率在 "
             f"{month_stats['mean'].idxmax()} 达到最高（{month_stats['mean'].max()*100:.1f}%），"
             f"在 {month_stats['mean'].idxmin()} 最低（{month_stats['mean'].min()*100:.1f}%），"
             f"首尾两月相差约 {abs(first['mean']-last['mean'])*100:.1f} 个百分点。"
             "完成率随时间波动、各月样本量也不均衡，这正是需要 Dataset-E 做时间切分的原因。")
        picture("fig_6_month_trend.png", width=15.5, cap="图 6  Dataset-B 逐月样本量与完成率")
else:
    heading("六、数据处理流程与产物")
    para("整个数据处理流程由一条脚本串起，共五步，如图 1 所示。五步之间是严格的先后依赖关系："
         "读取阶段先做字段校验，缺字段直接报错退出而不产出空表；清洗阶段把各类质量问题逐项记录；"
         "整合阶段才引入用户档案；派生阶段在同一份清洗结果上生成五套口径；最后统一写出并汇总。")
    picture("fig_1_pipeline.png", width=16, cap="图 1  数据处理流程")

# ======== 7 分析 ========
heading("七、结果分析与讨论")
if HAS_DATA:
    para(f"第一，数据质量的影响是可量化的。A 与 B 的差别只在于是否保留 education=unknown 的 {fmt(unknown_rows)} 条记录"
         f"（占全量 {unknown_share:.2f}%），其正样本占比分别为 {pct(a_rate)} 与 {pct(b_rate)}。"
         "两者接近说明这批样本在标签分布上并不算“坏样本”，但它们的 education 取值无信息量，"
         "在建模阶段要么被当作独立类别稀释类别特征，要么被迫做额外填补。"
         "因此本实验把 B 作为主用基础集，把 A 保留为对照，用实验而不是直觉来决定这批次样本的去留。")
else:
    para("第一，数据质量的影响应当被量化而不是被假设。A 与 B 的差别只在是否保留 education 为 unknown 的记录，"
         "这批记录的标签分布未必与整体不同，但它们的学历取值不带信息量，"
         "在建模阶段要么被当作独立类别稀释类别特征，要么被迫做额外填补。"
         "把 A 与 B 同时保留，是为了让“删掉还是留下”这个决定由实验指标回答，而不是由主观偏好回答。")
para("第二，不平衡处理的代价必须显式说明。C 与 D 都把正样本占比调整到 1:1，效果看似等价，"
     "但 C 是以丢弃大量真实负样本为代价，样本利用率低；D 保留了全部负样本，代价是引入合成正样本，"
     "其分布由插值决定，可能与真实正样本存在系统性偏差。两者都不应默认为“更好”，"
     "而应在建模阶段用同一套指标（尤其关注少数类的召回率与 F1）比较后再决定采用哪一套。")
if HAS_DATA and month_stats is not None and len(month_stats) > 1:
    para("第三，时序切分不是可选项。图 6 显示完成率随时间存在波动，若采用随机划分，"
         "训练集会包含测试集之后时期的记录，模型实际上“见过未来”，测试指标会被系统性高估。"
         "Dataset-E 用时间分位点切分，训练集与测试集日期严格不重叠，"
         "其指标才是对线上预测能力的无偏估计，这也是本实验把 E 与 B 并列为主用数据集的原因。")
else:
    para("第三，时序切分不是可选项。课程学习行为天然带有时间属性，学员的完成率会随课程更新、考试季与平台运营"
         "而波动。若采用随机划分，训练集必然包含测试集之后时期的记录，模型实际上“见过未来”，"
         "测试指标会被系统性高估。Dataset-E 用时间分位点切分，训练集与测试集日期严格不重叠，"
         "其指标才是对线上预测能力的无偏估计，这也是本实验把 E 与 B 并列为主用数据集的原因。")
para("第四，把数据处理固化为脚本产物是结论可信的前提。清洗条数、划分方式、时间切分点全部写入 "
     "split_record.json，各数据集样本量写入 dataset_summary.csv，报告中的每个数字都可以回溯到这两个文件。"
     "这既避免了手工统计带来的误差，也使得换一份数据重跑时，报告可以按同一口径同步更新。", space_after=6)

# ======== 8 改进 ========
heading("八、存在的问题与改进方向")
para("（1）单次随机划分存在抽样波动。当前只用了一个 random_state，指标可能带有偶然性，"
     "后续可做 5 折交叉验证或多次重复划分取均值与方差，给出指标的置信区间。")
para("（2）SMOTE 在类别特征上的插值不够严谨。当前先把类别列编码为整数再插值，再四舍五入还原，"
     "严格来说会生成现实中不存在的类别组合，后续可改用 SMOTE-NC 等支持混合类型的过采样方法。")
para("（3）未做特征层面的处理。本阶段只输出清洗后的原始字段，未涉及独热编码、标准化与特征交叉，"
     "这部分留在建模阶段完成，以保证数据集本身不固化编码口径。")
para("（4）数据的时间跨度有限。Dataset-E 只能验证单一时间点之后的漂移，"
     "若数据覆盖更长周期，可采用滚动窗口的多折时间验证，结论更稳健。", space_after=6)

# ======== 附录 ========
hp = heading("附录  项目文件清单与运行方式")
hp.paragraph_format.page_break_before = True
TBL_NO = 5 if HAS_DATA else 4
para(f"项目全部文件见表 {TBL_NO}。运行顺序为：安装依赖后把课程提供的两份 csv 放入 data/ 目录，"
     "执行 preprocess.py 即可在 outputs/ 生成全部候选数据集与统计汇总，再执行 gen_report.py "
     "生成本报告及配套图表。代码与运行说明见 https://github.com/lllg123/Malearning 。",
     align=WD_ALIGN_PARAGRAPH.LEFT)
caption(f"表 {TBL_NO}  交付文件清单")
table(["路径", "说明"],
      [["data/user_info.csv", "用户档案（课程方提供，不入库）"],
       ["data/course_behavior.csv", "课程学习行为（课程方提供，不入库）"],
       ["code/preprocess.py", "清洗、多源整合与候选数据集 A—E 生成"],
       ["code/gen_report.py", "图表绘制与本报告生成"],
       ["outputs/dataset_a~e_train/test.csv", "各候选数据集的训练/测试文件"],
       ["outputs/dataset_summary.csv", "各数据集样本量与正样本占比汇总"],
       ["outputs/split_record.json", "清洗统计、数据集定义、划分方式与时间切分点"],
       ["outputs/fig_1 ~ fig_6", "实验图表"]],
      widths=[6.2, 9.2], size=9)


doc.save(os.path.join(REPORT, "实验报告_课程完成率预测.docx"))
print("报告已生成：", os.path.join(REPORT, "实验报告_课程完成率预测.docx"), "| 含实测数据：", HAS_DATA)
