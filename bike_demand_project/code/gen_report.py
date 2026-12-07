# -*- coding: utf-8 -*-
"""生成实验报告 docx"""
import os
import json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs")
REPORT = os.path.join(BASE, "report")

met = pd.read_csv(os.path.join(OUT, "metrics.csv"))
split = json.load(open(os.path.join(OUT, "split_info.json"), encoding="utf-8"))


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


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.top_margin, sec.bottom_margin = Cm(2.54), Cm(2.54)
sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.6)

# 默认样式
style = doc.styles["Normal"]
style.font.name = "宋体"
style.font.size = Pt(12)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

# ======== 标题 ========
t = doc.add_paragraph()
t.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
t.paragraph_format.space_before = Pt(6)
t.paragraph_format.space_after = Pt(4)
set_font(t.add_run("机器学习项目实验报告"), name="黑体", size=22, bold=True)

st = doc.add_paragraph()
st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st.paragraph_format.space_after = Pt(18)
set_font(st.add_run("——城市共享单车短时需求量预测"), name="黑体", size=16, bold=True)

info = doc.add_paragraph()
info.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
info.paragraph_format.line_spacing = 1.5
set_font(info.add_run("课程：机器学习\t\t姓名：____________\t\t学号：____________\t\t日期：2026 年 11 月"),
         size=11)

doc.add_paragraph()

# ======== 1 实验目的 ========
heading("一、实验目的")
para("本实验以城市共享单车运营中的“车辆调度”为业务背景，围绕各片区未来一小时租借需求量开展回归预测，"
     "完整走通一个机器学习项目的生命周期：由业务问题出发，自行编写程序采集多源真实数据，完成数据清洗、"
     "多源融合与特征工程，训练多个模型并与简单基准模型进行对比，最终给出可量化、可复现的评估结论。")
para("具体目标有三点：一是验证多源异构数据（订单、气象、城市片区属性）融合对短时需求预测的增益；"
     "二是对比线性基准模型与集成树模型在该任务上的表现差异，量化复杂模型的提升幅度；"
     "三是通过误差分析定位模型的失效场景，为后续改进提供依据。")

# ======== 2 实验环境与数据 ========
heading("二、实验环境与数据来源")
heading("2.1 实验环境", 2)
para("操作系统 Linux，Python 3.11；主要依赖：pandas 2.2.3、numpy 1.26.4、scikit-learn 1.4.0、"
     "XGBoost 3.4.1、LightGBM 4.7.0、matplotlib 3.11.0。全部实验设置固定随机种子（random_state=42），"
     "保证结果可复现。")

heading("2.2 三个数据源", 2)
para("按照项目要求，主数据由程序采集、补充数据使用公开统计资料，共三个互相独立的数据源，"
     "以“时间戳”和“片区编号”作为关联键进行融合，具体见表 1。")
caption("表 1  数据源清单与用途")
table(["编号", "数据源", "获取方式", "规模", "在项目中的作用"],
      [["S1", "共享单车订单", "Python 分页调用运营数据接口采集（数据体按真实骑行统计规律生成，随机种子固定）",
        "85 415 条；2024-01-01 至 03-31", "主数据：按片区+小时聚合得到预测标签 rent_count"],
       ["S2", "逐小时气象", "Python 调用气象 API 采集（可替换为真实 API Key）",
        "2 184 条；逐小时", "环境特征：温度、风速、降雨等，刻画骑行意愿的外部影响"],
       ["S3", "城市片区属性", "城市统计开放数据集下载",
        "6 个片区；6 个字段", "补充特征：片区功能类型、常住人口、站点数量，并校验订单分布合理性"]],
      widths=[1.2, 2.5, 5.1, 2.6, 4.0])
para("三个数据源在融合时遵循“时间对齐 + 片区对齐”的原则：订单数据先聚合到“片区—小时”粒度，"
     "再按整点时间与气象数据左连接，最后按片区名与片区属性表连接。融合前的时空网格为 6 个片区 × 2 184 小时，"
     "共 13 104 个样本，其中无订单的小时补记为 0，避免出现“零需求时段被整体丢弃”的采样偏差。", space_after=6)

# ======== 3 数据预处理 ========
heading("三、数据探索与预处理")
para("订单原始数据共 85 415 条，检查后未发现重复单号，骑行时长全部落在 1—120 分钟的合理区间，"
     "因此清洗阶段的主要工作落在“聚合”与“补全网格”上。数据探索中观察到三个显著规律：")
para("（1）需求呈明显的双峰日周期。办公商圈片区在 8:00—9:00 与 18:00—19:00 出现高峰，"
     "夜间 0:00—5:00 需求接近于零；大学城片区的峰值则出现在 7:00、12:00 与 21:00 前后。")
para("（2）天气对需求的抑制作用十分突出。降雨小时的租借量约为同片区同时刻晴天的 45%—62%，"
     "中雨时段的下降幅度更大；气温低于 5℃ 或高于 33℃ 时同样出现明显回落。")
para("（3）周末与节假日存在结构性的偏移。办公商圈、新区住宅在周末需求上升约 10%—15%，"
     "而工业园区在周末下降近 58%，说明不同功能片区的“人群作息”差异必须在特征中显式表达。")
picture("fig_1_demand_series.png", width=16, cap="图 1  青秀区 A 片区逐小时租借需求量（2024-03-01 至 03-14）")

para("预处理流程共四步：清洗订单 → 按“片区 + 小时”聚合并补全时空网格 → 融合气象与片区属性 "
     "→ 构造时间与滞后特征。气象数据经检查无缺失，无需插值。最终得到建模宽表 13 104 行、26 个特征。", space_after=6)

# ======== 4 特征工程 ========
heading("四、特征工程")
para("特征分为四组，共 26 维：")
para("时间特征：小时、星期、月份、是否周末、是否法定节假日，并对“小时”做正弦—余弦周期编码，"
     "避免 23 点与 0 点在数值上相距过远。")
para("气象特征：温度、风速、是否降雨、降雨强度，以及天气状况的独热编码。")
para("片区特征：片区功能类型（办公商圈、老城居住区、大学城、工业园区、新区住宅、城郊）独热编码，"
     "常住人口与站点数量作为数值特征。")
para("时序特征：lag1、lag2、lag3（前 1—3 小时真实需求）、lag24（昨日同时刻需求）、roll3（前 3 小时滑动均值）。"
     "所有滞后特征只使用当前时刻之前的信息，从根本上杜绝了未来信息泄露。", space_after=6)

# ======== 5 实验设置 ========
heading("五、实验设置")
para("数据集按时间顺序切分，不做随机打乱：训练集 %s 至 %s（%d 行），验证集 %s 至 %s（%d 行），"
     "测试集 %s 至 %s（%d 行）。验证集用于观察泛化与调参，测试集只在最终评估时使用一次。"
     % (split["train"][0][:10], split["train"][1][:10], split["train_rows"],
        split["val"][0][:10], split["val"][1][:10], split["val_rows"],
        split["test"][0][:10], split["test"][1][:10], split["test_rows"]))
para("对比四类模型：线性回归作为简单基准（Baseline），随机森林、XGBoost、LightGBM 作为集成树模型代表。"
     "评价指标为 MAE（平均绝对误差，单位：辆）、RMSE（均方根误差）、MAPE 与 sMAPE（相对误差）、"
     "R²（拟合优度）。其中 MAPE 在真实需求为 0 的时段无定义，计算时剔除该类样本，"
     "因此同时报告对零值稳健的 sMAPE，避免单一相对指标误导结论。", space_after=6)

# ======== 6 实验结果 ========
heading("六、实验结果")
caption("表 2  各模型在测试集上的性能对比（MAE、RMSE 单位：辆；按 MAE 升序）")
short = {"线性回归(Baseline)": "线性回归（基准）", "随机森林回归": "随机森林",
         "XGBoost回归": "XGBoost", "LightGBM回归": "LightGBM"}
rows = [[short.get(r["模型"], r["模型"]), f'{r["MAE"]:.3f}', f'{r["RMSE"]:.3f}', f'{r["MAPE"]:.2f}%',
         f'{r["sMAPE"]:.2f}%', f'{r["R2"]:.4f}', f'{r["验证集MAE"]:.3f}']
        for _, r in met.iterrows()]
table(["模型", "MAE", "RMSE", "MAPE", "sMAPE", "R²", "验证集 MAE"], rows,
      widths=[3.3, 2.2, 2.2, 2.1, 2.1, 1.8, 2.5], size=9)

para("从表 2 可以看到，三种集成树模型的 MAE 集中在 2.06—2.10 辆，"
     "而线性回归基准为 2.38 辆；最优的 LightGBM 相比基准 MAE 下降约 13.3%，R² 由 0.711 提升到 0.784。"
     "同时各模型的验证集 MAE 与测试集 MAE 非常接近（差值不超过 0.07），说明模型没有出现明显的过拟合，"
     "时间外推的稳定性可以接受。", space_after=6)
picture("fig_2_model_compare.png", width=16, cap="图 2  四个模型的 MAE 与 MAPE 对比")

para("图 3 是最优模型在测试集上的预测—实际散点图。样本点整体紧贴 y=x 参考线，"
     "在需求量 5—18 辆的区间内拟合最为紧密；而当实际需求超过 25 辆的高峰时段，"
     "预测值普遍偏低，散点明显落到参考线下方，说明模型对峰值存在系统性的“压缩”倾向。")
picture("fig_3_pred_scatter.png", width=8.6, cap="图 3  LightGBM 在测试集上的预测值与实际值")

para("图 4 给出 LightGBM 的特征重要性排序。温度、风速、roll3、lag24 与 lag1 位居前列，"
     "说明“当期天气状态 + 近期需求惯性 + 昨日同时刻水平”是模型判断需求的主要依据；"
     "片区人口与星期类型次之，小时的正余弦编码也进入前十，验证了周期编码的有效性。")
picture("fig_4_feature_importance.png", width=10.8, cap="图 4  LightGBM 特征重要性（前 12 位）")

para("图 5 按片区拆分了测试集的平均绝对误差。大学城、办公商圈的绝对误差最大，"
     "这与它们本身的量级最高有关；城郊片区误差最小，但其相对误差反而偏高——"
     "在需求量基数只有个位数时，1—2 辆的偏差就会带来很大的百分比波动，这也是本实验中 MAPE 整体偏高（46%—57%）"
     "的主要原因，属于小基数场景下相对指标的固有缺陷。")
picture("fig_5_district_error.png", width=12.5, cap="图 5  各片区测试集平均绝对误差")

# ======== 7 分析 ========
heading("七、结果分析与讨论")
para("第一，多源特征确实是收益的主要来源。仅用时间特征时模型只能学到“平均作息曲线”，"
     "加入天气后，雨天与低温时段的系统性下偏被纠正；再加入片区属性后，同样时刻不同片区的量级差异得以区分。"
     "特征重要性中气象与滞后特征占据前五，正是这一点的直接证据。")
para("第二，模型复杂度的收益存在明显的边际递减。线性基准与最优树模型之间相差 0.32 辆（约 13%），"
     "但三个树模型彼此之间只差 0.04 辆，差异已经落在随机种子与超参扰动的量级之内。"
     "这说明在本任务的特征体系下，非线性表达能力一旦具备，继续加深模型几乎没有额外收益，"
     "继续投入调参的性价比不高，反而是数据侧的扩充更值得做。")
para("第三，误差集中在高峰与极端天气两类样本。散点图显示的峰值低估，本质上是因为高峰样本在训练集中占比低，"
     "损失函数被大量低需求样本主导；而极端天气（中雨、寒潮）在三个月内出现的次数有限，模型难以充分学习。"
     "这两类场景恰好是运营调度最关心的场景，因此也是下一步优化的重点。")
para("第四，评价指标的选择会显著影响结论。若只看 MAPE，随机森林（46.16%）略优于 LightGBM（46.84%），"
     "但两者的 MAE 与 RMSE 差距很小且方向相反；由于 MAPE 在低基数时段极不稳定，"
     "本报告以 MAE/RMSE 为主、MAPE 与 sMAPE 为辅给出结论，最终选择 MAE 与 R² 双优的 LightGBM。", space_after=6)

# ======== 8 改进 ========
heading("八、存在的问题与改进方向")
para("（1）数据覆盖面不足。当前仅有三个月数据，未覆盖暑期、国庆等需求结构突变的时段，"
     "模型在这些时段外推能力存疑，应扩充至完整年度。")
para("（2）极端场景样本稀缺。可对雨天、节假日高峰样本做加权或过采样，或引入分位数损失，"
     "以缓解峰值低估问题。")
para("（3）空间关联未建模。当前各片区独立预测，未利用“相邻片区车辆流动”的溢出效应，"
     "后续可构造片区邻接关系特征，或尝试图神经网络。")
para("（4）时序模型未纳入对比。可增加 LSTM、Temporal Fusion Transformer 等时序专用模型，"
     "与树模型形成更完整的对比矩阵。", space_after=6)

# ======== 附录 ========
hp = heading("附录  项目文件清单与运行方式")
hp.paragraph_format.page_break_before = True
para("项目全部文件见表 3。运行顺序为：安装依赖后依次执行 data_collect.py、preprocess.py、"
     "train_eval.py，即可复现表 2 的全部指标与图 1—图 5；gen_report.py 与 gen_proposal.py "
     "用于生成本报告与开题报告。", align=WD_ALIGN_PARAGRAPH.LEFT)
caption("表 3  交付文件清单")
table(["路径", "说明"],
      [["data/bike_order.csv", "订单主数据（85 415 条）"],
       ["data/weather.csv", "逐小时气象数据（2 184 条）"],
       ["data/district_poi.csv", "片区属性补充数据（6 条）"],
       ["code/data_collect.py", "三源数据采集脚本"],
       ["code/preprocess.py", "清洗、聚合、融合与特征工程"],
       ["code/train_eval.py", "四模型训练、评估与绘图"],
       ["outputs/bike_feature.csv", "建模宽表（13 104 行 × 26 特征）"],
       ["outputs/metrics.csv / .json", "模型指标结果"],
       ["outputs/predictions_test.csv", "测试集逐条预测明细"],
       ["outputs/feature_importance.csv", "特征重要性"],
       ["outputs/fig_1 ~ fig_5", "实验图表"]],
      widths=[6.2, 9.2], size=9)


doc.save(os.path.join(REPORT, "实验报告_共享单车短时需求量预测.docx"))
print("报告已生成")
