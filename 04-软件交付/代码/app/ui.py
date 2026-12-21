# -*- coding: utf-8 -*-
"""主界面：数据导入、模型预测、可视化、说明四页。"""

from __future__ import annotations

import csv
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from . import charts
from .io_tools import FIELD_LABELS, DataError, ImportResult, load_sample, parse_table, read_csv_file
from .model_service import ModelService, Prediction
from .paths import APP_NAME, APP_VERSION

FONT = "Microsoft YaHei UI"
BG = "#F3F5F9"
CARD = "#FFFFFF"
INK = "#26324A"
SUB = "#6B7891"
ACCENT = "#2F5FA8"
ACCENT_LIGHT = "#E8EFFA"
DANGER = "#C0392B"
WARN = "#C77C13"
OK = "#1E8449"

LEVEL_COLOR = {"高风险": DANGER, "需关注": WARN, "低风险": OK}
LEVEL_BG = {"高风险": "#FBE9E7", "需关注": "#FDF3E2", "低风险": "#E8F5EC"}


class StatCard(tk.Frame):
    """顶部指标卡。"""

    def __init__(self, master, caption: str, value: str = "—", color: str = INK):
        super().__init__(master, bg=CARD, highlightbackground="#DDE3EE",
                         highlightthickness=1)
        self.value_var = tk.StringVar(value=value)
        self.caption = caption
        self.color = color
        tk.Label(self, textvariable=self.value_var, bg=CARD, fg=color,
                 font=(FONT, 20, "bold")).pack(pady=(12, 0))
        tk.Label(self, text=caption, bg=CARD, fg=SUB, font=(FONT, 9)).pack(pady=(2, 12))

    def set(self, value: str, color: str | None = None) -> None:
        self.value_var.set(value)
        if color:
            self.color = color
            for child in self.winfo_children():
                if isinstance(child, tk.Label) and child.cget("font")[1] == 20:
                    child.configure(fg=color)


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1240x820")
        self.minsize(1120, 740)
        self.configure(bg=BG)
        self._set_icon()

        self.model = ModelService()
        self.records: list[dict] = []
        self.preds: list[Prediction] = []
        self.threshold = tk.DoubleVar(value=0.5)
        self.status_var = tk.StringVar(value="正在加载模型…")

        self._init_style()
        self._build_header()
        self._build_body()
        self._build_status()

        if self.model.load():
            self.threshold.set(self.model.default_threshold)
            self.thr_label_var.set(f"{self.model.default_threshold:.2f}")
            self.model_badge_var.set(
                f"模型：随机森林 {self.model.meta.get('params', {}).get('n_estimators', 300)} 棵"
                f" · 阈值 {self.model.default_threshold:.2f}")
            self.set_status("模型已就绪，可加载样例数据或导入 CSV")
        else:
            self.model_badge_var.set("模型未加载")
            messagebox.showerror("模型加载失败",
                                 (self.model.error or "") +
                                 "\n\n请确认安装目录下的 models 文件夹完整。")

    # ------------------------------------------------------------------ 外观
    def _set_icon(self) -> None:
        try:
            from .paths import ICON_PATH

            if ICON_PATH().exists():
                self.iconbitmap(str(ICON_PATH()))
        except Exception:                                     # noqa: BLE001
            pass

    def _init_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        base = tkfont.Font(family=FONT, size=10)
        self.option_add("*Font", base)
        style.configure(".", font=base, background=BG)
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=INK, font=(FONT, 10))
        style.configure("Card.TLabel", background=CARD, foreground=INK)
        style.configure("Sub.TLabel", background=BG, foreground=SUB, font=(FONT, 9))
        style.configure("H1.TLabel", background=ACCENT, foreground="#FFFFFF",
                        font=(FONT, 15, "bold"))
        style.configure("H2.TLabel", background=BG, foreground=INK, font=(FONT, 11, "bold"))
        style.configure("TButton", font=(FONT, 10), padding=(14, 6), background="#FFFFFF",
                        foreground=INK, borderwidth=1, focusthickness=0)
        style.map("TButton",
                  background=[("active", ACCENT_LIGHT), ("pressed", "#D7E3F7")])
        style.configure("Primary.TButton", background=ACCENT, foreground="#FFFFFF",
                        font=(FONT, 10, "bold"), padding=(18, 7))
        style.map("Primary.TButton", background=[("active", "#3B70C0")])
        style.configure("TLabelframe", background=BG, bordercolor="#DDE3EE")
        style.configure("TLabelframe.Label", background=BG, foreground=INK,
                        font=(FONT, 10, "bold"))
        style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(8, 8, 8, 0))
        style.configure("TNotebook.Tab", font=(FONT, 10), padding=(20, 9),
                        background="#E4E9F2", foreground=SUB)
        style.map("TNotebook.Tab",
                  background=[("selected", CARD)],
                  foreground=[("selected", ACCENT)])
        style.configure("Treeview", font=(FONT, 9), rowheight=27, background=CARD,
                        fieldbackground=CARD, borderwidth=0)
        style.configure("Treeview.Heading", font=(FONT, 9, "bold"),
                        background="#E9EEF7", foreground=INK, relief="flat")
        style.map("Treeview", background=[("selected", "#D9E6FA")],
                  foreground=[("selected", INK)])
        style.configure("TRadiobutton", background=BG, font=(FONT, 10))
        style.configure("TCheckbutton", background=BG, font=(FONT, 10))
        style.configure("TEntry", fieldbackground="#FFFFFF", padding=4)
        style.configure("TCombobox", fieldbackground="#FFFFFF", padding=3)
        style.configure("Horizontal.TScale", background=BG)

    def _build_header(self) -> None:
        head = tk.Frame(self, bg=ACCENT, height=74)
        head.pack(fill="x")
        head.pack_propagate(False)
        left = tk.Frame(head, bg=ACCENT)
        left.pack(side="left", padx=22, pady=12)
        tk.Label(left, text=f"{APP_NAME}", bg=ACCENT, fg="#FFFFFF",
                 font=(FONT, 16, "bold")).pack(anchor="w")
        tk.Label(left, text="在线课程学习完成率预警 · 桌面版",
                 bg=ACCENT, fg="#D5E2F7", font=(FONT, 9)).pack(anchor="w", pady=(2, 0))
        self.model_badge_var = tk.StringVar(value="模型加载中…")
        tk.Label(head, textvariable=self.model_badge_var, bg="#3D6EB8", fg="#EAF1FC",
                 font=(FONT, 9), padx=12, pady=6).pack(side="right", padx=22)

    def _build_status(self) -> None:
        bar = tk.Frame(self, bg="#E7ECF5", height=30)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        tk.Label(bar, textvariable=self.status_var, bg="#E7ECF5", fg=SUB,
                 font=(FONT, 9)).pack(side="left", padx=16)
        tk.Label(bar, text=f"v{APP_VERSION} · 模型与数据均在本机运行", bg="#E7ECF5",
                 fg="#8A94A6", font=(FONT, 9)).pack(side="right", padx=16)

    def _build_body(self) -> None:
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(12, 8))
        self.tab_input = ttk.Frame(self.nb, style="Card.TFrame")
        self.tab_predict = ttk.Frame(self.nb, style="Card.TFrame")
        self.tab_chart = ttk.Frame(self.nb, style="Card.TFrame")
        self.tab_about = ttk.Frame(self.nb, style="Card.TFrame")
        self.nb.add(self.tab_input, text="① 数据导入")
        self.nb.add(self.tab_predict, text="② 预测与结果")
        self.nb.add(self.tab_chart, text="③ 可视化")
        self.nb.add(self.tab_about, text="④ 模型与说明")
        self._build_input_tab()
        self._build_predict_tab()
        self._build_chart_tab()
        self._build_about_tab()
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._on_tab_changed())

    # ================================================================ 页签一
    def _build_input_tab(self) -> None:
        root = self.tab_input
        top = tk.Frame(root, bg=CARD)
        top.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(top, text="选择输入方式", bg=CARD, fg=INK,
                 font=(FONT, 11, "bold")).pack(side="left")

        self.mode = tk.StringVar(value="manual")
        modes = ttk.Frame(root, style="Card.TFrame")
        modes.pack(fill="x", padx=18)
        for val, text in (("manual", "手动录入一条记录"),
                          ("file", "导入本地 CSV 文件"),
                          ("paste", "粘贴表格文本")):
            ttk.Radiobutton(modes, text=text, value=val, variable=self.mode,
                            command=self._switch_mode).pack(side="left", padx=(0, 22))

        self.mode_box = tk.Frame(root, bg=CARD)
        self.mode_box.pack(fill="x", padx=18, pady=(10, 4))
        self.manual_frame = self._build_manual(self.mode_box)
        self.file_frame = self._build_file(self.mode_box)
        self.paste_frame = self._build_paste(self.mode_box)
        self._switch_mode()

        bottom = tk.Frame(root, bg=CARD)
        bottom.pack(fill="both", expand=True, padx=18, pady=(6, 14))
        head = tk.Frame(bottom, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="已载入记录", bg=CARD, fg=INK,
                 font=(FONT, 11, "bold")).pack(side="left")
        self.count_var = tk.StringVar(value="共 0 条")
        tk.Label(head, textvariable=self.count_var, bg=CARD, fg=SUB,
                 font=(FONT, 9)).pack(side="left", padx=10)

        btns = tk.Frame(head, bg=CARD)
        btns.pack(side="right")
        ttk.Button(btns, text="加载样例数据", command=self.on_sample).pack(side="left", padx=4)
        ttk.Button(btns, text="删除选中", command=self.on_delete_selected).pack(side="left", padx=4)
        ttk.Button(btns, text="清空全部", command=self.on_clear).pack(side="left", padx=4)
        ttk.Button(btns, text="开始预测 →", style="Primary.TButton",
                   command=self.on_predict_click).pack(side="left", padx=(10, 0))

        wrap = tk.Frame(bottom, bg=CARD)
        wrap.pack(fill="both", expand=True, pady=(8, 0))
        cols = ("#", "user_id", "course_id", "gender", "age", "education",
                "device_type", "watch_duration", "submit_homework", "join_discuss", "src")
        titles = {"#": "序号", "user_id": "学员编号", "course_id": "课程",
                  "gender": "性别", "age": "年龄", "education": "学历",
                  "device_type": "设备", "watch_duration": "时长(h)",
                  "submit_homework": "作业", "join_discuss": "讨论", "src": "来源"}
        widths = {"#": 52, "user_id": 110, "course_id": 72, "gender": 56, "age": 56,
                  "education": 92, "device_type": 66, "watch_duration": 76,
                  "submit_homework": 56, "join_discuss": 56, "src": 70}
        self.tree_in = self._make_tree(wrap, cols, titles, widths)

    def _make_tree(self, parent, cols, titles, widths) -> ttk.Treeview:
        wrap = tk.Frame(parent, bg=CARD)
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="extended")
        for c in cols:
            tree.heading(c, text=titles[c])
            tree.column(c, width=widths.get(c, 90), anchor="center", stretch=True)
        vs = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hs = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        return tree

    def _build_manual(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=CARD)
        cats = self.model.categories
        self.f_user = tk.StringVar(value="M0001")
        self.f_course = tk.StringVar(value=(cats.get("course_id") or ["C01"])[0])
        self.f_gender = tk.StringVar(value="男")
        self.f_age = tk.StringVar(value="25")
        self.f_edu = tk.StringVar(value="本科")
        self.f_dev = tk.StringVar(value="手机")
        self.f_dur = tk.StringVar(value="8.5")
        self.f_hw = tk.BooleanVar(value=True)
        self.f_dis = tk.BooleanVar(value=False)

        fields = [
            ("学员编号", ttk.Entry(frame, textvariable=self.f_user, width=18)),
            ("课程编号", ttk.Combobox(frame, textvariable=self.f_course, width=16,
                                  state="readonly", values=cats.get("course_id", []))),
            ("性别", ttk.Combobox(frame, textvariable=self.f_gender, width=16,
                                state="readonly",
                                values=cats.get("gender", ["男", "女"]))),
            ("年龄", ttk.Spinbox(frame, from_=12, to=80, textvariable=self.f_age, width=17)),
            ("学历", ttk.Combobox(frame, textvariable=self.f_edu, width=16,
                                state="readonly",
                                values=cats.get("education", []))),
            ("设备类型", ttk.Combobox(frame, textvariable=self.f_dev, width=16,
                                  state="readonly",
                                  values=cats.get("device_type", []))),
            ("观看时长（小时）", ttk.Entry(frame, textvariable=self.f_dur, width=18)),
        ]
        for i, (label, widget) in enumerate(fields):
            r, c = divmod(i, 2)
            tk.Label(frame, text=label, bg=CARD, fg=SUB, font=(FONT, 9)).grid(
                row=r * 2, column=c, sticky="w", padx=(0, 10), pady=(6, 0))
            widget.grid(row=r * 2 + 1, column=c, sticky="w", padx=(0, 30), pady=(0, 2))

        r = (len(fields) + 1) // 2 * 2
        tk.Label(frame, text="学习行为", bg=CARD, fg=SUB, font=(FONT, 9)).grid(
            row=r, column=0, sticky="w", pady=(6, 0))
        beh = tk.Frame(frame, bg=CARD)
        beh.grid(row=r + 1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(beh, text="已提交作业", variable=self.f_hw).pack(side="left", padx=(0, 18))
        ttk.Checkbutton(beh, text="参与过讨论", variable=self.f_dis).pack(side="left", padx=(0, 18))
        ttk.Button(beh, text="添加到列表", style="Primary.TButton",
                   command=self.on_add_manual).pack(side="left", padx=(6, 0))
        tk.Label(frame, text="年龄、观看时长按模型训练口径填写；课程编号、学历、设备类型来自模型支持范围。",
                 bg=CARD, fg="#98A2B5", font=(FONT, 8)).grid(
            row=r + 2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        return frame

    def _build_file(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=CARD)
        self.file_var = tk.StringVar(value="尚未选择文件")
        ttk.Button(frame, text="选择 CSV 文件…", command=self.on_pick_file).pack(
            side="left", pady=6)
        tk.Label(frame, textvariable=self.file_var, bg=CARD, fg=SUB,
                 font=(FONT, 9)).pack(side="left", padx=14)
        tk.Label(frame, text="表头需包含：课程编号、性别、年龄、学历、设备类型、观看时长、提交作业、参与讨论"
                            "（学员编号可选）；编码支持 UTF-8 与 GBK。",
                 bg=CARD, fg="#98A2B5", font=(FONT, 8)).pack(side="left", padx=8)
        return frame

    def _build_paste(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=CARD)
        tk.Label(frame, text="从 Excel 复制整块数据（含表头）直接粘贴到下面：", bg=CARD,
                 fg=SUB, font=(FONT, 9)).pack(anchor="w")
        box = tk.Frame(frame, bg=CARD)
        box.pack(fill="x", pady=6)
        self.paste_text = tk.Text(box, height=6, font=("Consolas", 9), bg="#FBFCFE",
                                  relief="solid", borderwidth=1, wrap="none")
        self.paste_text.pack(side="left", fill="x", expand=True)
        self.paste_text.insert("1.0", "学员编号,课程编号,性别,年龄,学历,设备类型,观看时长,提交作业,参与讨论\n"
                                      "S0001,C05,女,22,本科,手机,3.5,否,否\n")
        ttk.Button(box, text="解析并添加", style="Primary.TButton",
                   command=self.on_parse_paste).pack(side="left", padx=(10, 0), anchor="n")
        return frame

    def _switch_mode(self) -> None:
        for f in (self.manual_frame, self.file_frame, self.paste_frame):
            f.pack_forget()
        {"manual": self.manual_frame, "file": self.file_frame,
         "paste": self.paste_frame}[self.mode.get()].pack(fill="x")

    # ================================================================ 页签二
    def _build_predict_tab(self) -> None:
        root = self.tab_predict
        bar = tk.Frame(root, bg=CARD)
        bar.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(bar, text="预警阈值", bg=CARD, fg=INK, font=(FONT, 10, "bold")).pack(side="left")
        self.thr_label_var = tk.StringVar(value="0.50")
        tk.Label(bar, textvariable=self.thr_label_var, bg=CARD, fg=ACCENT,
                 font=(FONT, 11, "bold"), width=5).pack(side="left", padx=(8, 10))
        scale = ttk.Scale(bar, from_=0.05, to=0.95, variable=self.threshold,
                          orient="horizontal", length=260, command=self._on_thr_move)
        scale.pack(side="left")
        tk.Label(bar, text="概率 ≥ 阈值判为“预计完成”，低于阈值发出预警；调低阈值更保守。",
                 bg=CARD, fg="#98A2B5", font=(FONT, 8)).pack(side="left", padx=14)
        ttk.Button(bar, text="导出结果 CSV", command=self.on_export).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="重新计算", style="Primary.TButton",
                   command=self.recompute).pack(side="right")

        cards = tk.Frame(root, bg=CARD)
        cards.pack(fill="x", padx=18, pady=(10, 6))
        self.card_n = StatCard(cards, "记录数")
        self.card_rate = StatCard(cards, "平均完成概率")
        self.card_warn = StatCard(cards, "预警人数（低于阈值）")
        self.card_high = StatCard(cards, "其中高风险")
        for i, c in enumerate((self.card_n, self.card_rate, self.card_warn, self.card_high)):
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 10, 0))
            cards.columnconfigure(i, weight=1)

        wrap = tk.Frame(root, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=18, pady=(6, 6))
        cols = ("#", "user_id", "course_id", "watch_duration", "submit_homework",
                "join_discuss", "prob", "label", "level", "advice")
        titles = {"#": "序号", "user_id": "学员编号", "course_id": "课程",
                  "watch_duration": "时长(h)", "submit_homework": "作业",
                  "join_discuss": "讨论", "prob": "完成概率", "label": "预测结论",
                  "level": "风险等级", "advice": "干预建议"}
        widths = {"#": 52, "user_id": 108, "course_id": 66, "watch_duration": 70,
                  "submit_homework": 52, "join_discuss": 52, "prob": 86, "label": 96,
                  "level": 82, "advice": 560}
        self.tree_pred = self._make_tree(wrap, cols, titles, widths)
        for lv, color in LEVEL_BG.items():
            self.tree_pred.tag_configure(lv, background=color)

        tk.Label(root, text="“完成概率”是该学员按期完成课程的概率估计（0—1）；"
                            "“预计完成/预计未完成”按当前阈值给出；风险等级在阈值基础上分三档。",
                 bg=CARD, fg="#98A2B5", font=(FONT, 8)).pack(anchor="w", padx=20, pady=(0, 10))

    # ================================================================ 页签三
    def _build_chart_tab(self) -> None:
        root = self.tab_chart
        left = tk.Frame(root, bg=CARD, width=230)
        left.pack(side="left", fill="y", padx=(18, 10), pady=16)
        left.pack_propagate(False)
        tk.Label(left, text="图表选择", bg=CARD, fg=INK,
                 font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 8))
        self.chart_kind = tk.StringVar(value="prob")
        items = [("prob", "① 完成概率分布"),
                 ("level", "② 风险等级分布"),
                 ("duration", "③ 时长与完成概率"),
                 ("device", "④ 设备类型对比")]
        for val, text in items:
            ttk.Radiobutton(left, text=text, value=val, variable=self.chart_kind,
                            command=self.refresh_chart).pack(anchor="w", pady=3)
        tk.Frame(left, bg="#E6EBF3", height=1).pack(fill="x", pady=12)
        tk.Label(left, text="说明", bg=CARD, fg=SUB, font=(FONT, 9, "bold")).pack(anchor="w")
        self.chart_note = tk.StringVar(value="")
        tk.Label(left, textvariable=self.chart_note, bg=CARD, fg=SUB, font=(FONT, 8),
                 wraplength=200, justify="left").pack(anchor="w", pady=(4, 0))

        right = tk.Frame(root, bg=CARD, highlightbackground="#DDE3EE", highlightthickness=1)
        right.pack(side="left", fill="both", expand=True, padx=(0, 18), pady=16)
        self.canvas = charts.ChartCanvas(right)
        self.canvas.pack(fill="both", expand=True, padx=6, pady=6)
        self.canvas.show(charts.empty_hint, "载入数据并完成预测后，这里显示图表")

    # ================================================================ 页签四
    def _build_about_tab(self) -> None:
        wrap = tk.Frame(self.tab_about, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=20, pady=16)
        text = tk.Text(wrap, bg=CARD, fg=INK, font=(FONT, 10), relief="flat",
                       wrap="word", padx=6, pady=6, spacing1=2, spacing3=6)
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.tag_configure("h", font=(FONT, 11, "bold"), foreground=ACCENT, spacing1=8)
        text.tag_configure("b", font=(FONT, 10, "bold"))
        text.tag_configure("s", foreground=SUB, font=(FONT, 9))
        self.about_text = text
        self._fill_about()

    def _fill_about(self) -> None:
        t = self.about_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        meta = self.model.meta
        m = self.model.metrics
        t.insert("end", "用途\n", "h")
        t.insert("end", "面向课程运营与班主任，在开课中期根据学员的学习行为估计其按期完成课程的概率，"
                        "对可能掉队的学员提前给出预警和可执行的干预动作。\n")
        t.insert("end", "模型信息\n", "h")
        params = meta.get("params", {})
        info = [
            ("算法", "随机森林（scikit-learn Pipeline）"),
            ("树的数量 / 叶节点最小样本", f"{params.get('n_estimators', '—')} 棵 / "
                                    f"{params.get('min_samples_leaf', '—')}"),
            ("输入特征", "年龄、观看时长、是否提交作业、是否参与讨论、性别、学历、设备类型、课程编号"),
            ("决策阈值", f"{self.model.default_threshold:.2f}（阶段三在验证集上搜索得到）"),
            ("封存测试集表现", f"F1 {m.get('f1', '—')} · AUC {m.get('auc', '—')} · "
                          f"准确率 {m.get('accuracy', '—')}"),
            ("训练时间", meta.get("trained_at", "—")),
        ]
        for k, v in info:
            t.insert("end", f"{k}：", "b")
            t.insert("end", f"{v}\n")
        t.insert("end", "影响最大的因素\n", "h")
        for name, val in self.model.feature_importance(5):
            cn = FIELD_LABELS.get(name, name)
            t.insert("end", f"· {cn}：{val * 100:.1f}%\n")
        t.insert("end", "使用流程\n", "h")
        t.insert("end", "① 数据导入页选择手动录入、CSV 文件或粘贴文本；\n"
                        "② 记录进入列表后点“开始预测”；\n"
                        "③ 在预测页调整阈值观察预警变化，可导出 CSV；\n"
                        "④ 在可视化页查看概率分布、风险等级、时长与设备维度的对比。\n")
        t.insert("end", "数据与隐私\n", "h")
        t.insert("end", "所有计算在本机完成，不上传任何学员数据；程序不写入注册表以外的系统位置，"
                        "卸载后仅保留安装目录。\n")
        t.insert("end", f"\n{APP_NAME} {APP_VERSION} · 机器学习课程设计\n", "s")
        t.configure(state="disabled")

    # ================================================================ 交互
    def set_status(self, msg: str) -> None:
        self.status_var.set(msg)

    def _on_tab_changed(self) -> None:
        if self.nb.index(self.nb.select()) == 2:
            self.refresh_chart()

    def _add_records(self, result: ImportResult, src: str) -> None:
        for r in result.records:
            r["_src"] = src
        self.records.extend(result.records)
        self._refresh_input_tree()
        msg = f"已载入 {len(result.records)} 条记录"
        if result.skipped:
            msg += f"，跳过 {result.skipped} 条"
        self.set_status(msg)
        if result.messages:
            messagebox.showwarning("部分数据未能导入", "\n".join(result.messages))
        self.preds = []

    def _refresh_input_tree(self) -> None:
        self.tree_in.delete(*self.tree_in.get_children())
        for i, r in enumerate(self.records, start=1):
            self.tree_in.insert("", "end", values=(
                i, r.get("user_id", ""), r.get("course_id", ""), r.get("gender", ""),
                r.get("age", ""), r.get("education", ""), r.get("device_type", ""),
                f"{float(r.get('watch_duration', 0)):.2f}",
                "是" if r.get("submit_homework") else "否",
                "是" if r.get("join_discuss") else "否",
                r.get("_src", "")))
        self.count_var.set(f"共 {len(self.records)} 条")

    def on_sample(self) -> None:
        try:
            result = load_sample(self.model.categories)
        except DataError as exc:
            messagebox.showerror("样例数据读取失败", str(exc))
            return
        self._add_records(result, "样例")

    def on_pick_file(self) -> None:
        path = filedialog.askopenfilename(
            title="选择 CSV 文件",
            filetypes=[("CSV 文件", "*.csv"), ("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        self.file_var.set(path)
        try:
            result = read_csv_file(path, self.model.categories)
        except DataError as exc:
            messagebox.showerror("文件读取失败", str(exc))
            self.file_var.set("读取失败，请检查表头与编码")
            return
        self._add_records(result, "文件")

    def on_parse_paste(self) -> None:
        text = self.paste_text.get("1.0", "end")
        try:
            result = parse_table(text, self.model.categories)
        except DataError as exc:
            messagebox.showerror("解析失败", str(exc))
            return
        self._add_records(result, "粘贴")

    def on_add_manual(self) -> None:
        cells = {
            "学员编号": self.f_user.get(), "课程编号": self.f_course.get(),
            "性别": self.f_gender.get(), "年龄": self.f_age.get(),
            "学历": self.f_edu.get(), "设备类型": self.f_dev.get(),
            "观看时长（小时）": self.f_dur.get(),
            "提交作业": "是" if self.f_hw.get() else "否",
            "参与讨论": "是" if self.f_dis.get() else "否",
        }
        header = list(cells.keys())
        line = ",".join(str(cells[h]) for h in header)
        try:
            result = parse_table(",".join(header) + "\n" + line, self.model.categories)
        except DataError as exc:
            messagebox.showerror("这条记录无法通过校验", str(exc))
            return
        self.records.extend([{**r, "_src": "手动"} for r in result.records])
        self._refresh_input_tree()
        self.preds = []
        self.set_status(f"已手动添加 1 条记录，共 {len(self.records)} 条")
        if result.messages:
            messagebox.showwarning("提示", "\n".join(result.messages))

    def on_delete_selected(self) -> None:
        idxs = sorted((int(i) - 1 for i in
                       (self.tree_in.item(s, "values")[0] for s in self.tree_in.selection())),
                      reverse=True)
        if not idxs:
            messagebox.showinfo("提示", "请先在列表中选择要删除的记录")
            return
        for i in idxs:
            if 0 <= i < len(self.records):
                self.records.pop(i)
        self.preds = []
        self._refresh_input_tree()
        self.set_status(f"已删除 {len(idxs)} 条记录")

    def on_clear(self) -> None:
        if not self.records:
            return
        if not messagebox.askyesno("确认", f"确定清空已载入的 {len(self.records)} 条记录？"):
            return
        self.records.clear()
        self.preds.clear()
        self._refresh_input_tree()
        self.tree_pred.delete(*self.tree_pred.get_children())
        for c in (self.card_n, self.card_rate, self.card_warn, self.card_high):
            c.set("—")
        self.canvas.show(charts.empty_hint, "载入数据并完成预测后，这里显示图表")
        self.set_status("已清空")

    def on_predict_click(self) -> None:
        if not self.records:
            messagebox.showinfo("还没有数据", "请先手动录入、导入 CSV 或加载样例数据。")
            return
        self.recompute()
        self.nb.select(1)

    def _on_thr_move(self, _val=None) -> None:
        self.thr_label_var.set(f"{self.threshold.get():.2f}")
        if self.preds:
            self.recompute()

    def recompute(self) -> None:
        if not self.records:
            return
        try:
            self.preds = self.model.predict(self.records, self.threshold.get())
        except Exception as exc:                                  # noqa: BLE001
            messagebox.showerror("预测失败", f"{exc}")
            return
        self._refresh_predict_tree()
        self._refresh_cards()
        self.refresh_chart()
        n_warn = sum(1 for p in self.preds if p.label == "预计未完成")
        self.set_status(f"已计算 {len(self.preds)} 条记录，阈值 {self.threshold.get():.2f}，"
                        f"预警 {n_warn} 人")

    def _refresh_cards(self) -> None:
        if not self.preds:
            for c in (self.card_n, self.card_rate, self.card_warn, self.card_high):
                c.set("—")
            return
        n = len(self.preds)
        avg = sum(p.prob for p in self.preds) / n
        warn = sum(1 for p in self.preds if p.label == "预计未完成")
        high = sum(1 for p in self.preds if p.level == "高风险")
        self.card_n.set(f"{n}")
        self.card_rate.set(f"{avg * 100:.1f}%")
        self.card_warn.set(f"{warn}", DANGER if warn else OK)
        self.card_high.set(f"{high}", DANGER if high else OK)

    def _refresh_predict_tree(self) -> None:
        tree = self.tree_pred
        tree.delete(*tree.get_children())
        for i, (r, p) in enumerate(zip(self.records, self.preds), start=1):
            advice = "；".join(p.advice)
            tree.insert("", "end", values=(
                i, r.get("user_id", ""), r.get("course_id", ""),
                f"{float(r.get('watch_duration', 0)):.2f}",
                "是" if r.get("submit_homework") else "否",
                "是" if r.get("join_discuss") else "否",
                f"{p.prob:.3f}", p.label, p.level, advice),
                tags=(p.level,))
        limit_note = ""
        if len(self.preds) > 3000:
            limit_note = "（表格仅显示前 3000 条，导出 CSV 可见全部）"
        if limit_note and len(tree.get_children()) < len(self.preds):
            self.set_status(limit_note)

    def on_export(self) -> None:
        if not self.preds:
            messagebox.showinfo("没有可导出的结果", "请先完成一次预测。")
            return
        path = filedialog.asksaveasfilename(
            title="导出预测结果", defaultextension=".csv",
            initialfile="预测结果.csv",
            filetypes=[("CSV 文件", "*.csv")])
        if not path:
            return
        headers = ["序号", "学员编号", "课程编号", "性别", "年龄", "学历", "设备类型",
                   "观看时长", "提交作业", "参与讨论", "完成概率", "预测结论", "风险等级",
                   "干预建议"]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(headers)
                for i, (r, p) in enumerate(zip(self.records, self.preds), start=1):
                    w.writerow([i, r.get("user_id", ""), r.get("course_id", ""),
                                r.get("gender", ""), r.get("age", ""), r.get("education", ""),
                                r.get("device_type", ""), r.get("watch_duration", ""),
                                "是" if r.get("submit_homework") else "否",
                                "是" if r.get("join_discuss") else "否",
                                f"{p.prob:.4f}", p.label, p.level, "；".join(p.advice)])
        except OSError as exc:
            messagebox.showerror("导出失败", f"无法写入文件：{exc}")
            return
        self.set_status(f"已导出 {len(self.preds)} 条结果到 {path}")
        messagebox.showinfo("导出完成", f"已导出 {len(self.preds)} 条记录：\n{path}")

    # ================================================================ 图表
    def refresh_chart(self) -> None:
        if not self.preds:
            self.canvas.show(charts.empty_hint, "载入数据并完成预测后，这里显示图表")
            self.chart_note.set("")
            return
        kind = self.chart_kind.get()
        probs = [p.prob for p in self.preds]
        if kind == "prob":
            self.chart_note.set("横轴为预测完成概率区间，纵轴为落入该区间的记录数。"
                                f"颜色统一，阈值 {self.threshold.get():.2f} 左侧即为预警区。")
            self.canvas.show(charts.histogram, probs, 10,
                             "完成概率分布", "预测完成概率", "人次")
        elif kind == "level":
            counts = [sum(1 for p in self.preds if p.level == lv)
                      for lv in ("高风险", "需关注", "低风险")]
            self.chart_note.set("高=概率低于阈值 0.15 以上，掉队风险明显；"
                                "需关注=低于阈值但差距不大；低=不低于阈值，预计按时完成。")
            self.canvas.show(charts.bar_chart, ["高风险", "需关注", "低风险"], counts,
                             "风险等级分布", "风险等级", "人次", "人数",
                             [charts.BAR_DARK, charts.BAR_MID, charts.BAR_LOW])
        elif kind == "duration":
            edges = [0, 2, 5, 8, 12, 20, 999]
            labels, means = [], []
            for a, b in zip(edges[:-1], edges[1:]):
                sel = [p.prob for r, p in zip(self.records, self.preds)
                       if a <= float(r.get("watch_duration", 0)) < b]
                if sel:
                    labels.append(f"{a}—{b}" if b < 999 else f"≥{a}")
                    means.append(sum(sel) / len(sel))
            if not labels:
                self.canvas.show(charts.empty_hint, "没有可用于分箱的观看时长数据")
                return
            self.chart_note.set("横轴为观看时长区间（小时），纵轴为该区间学员的平均预测完成概率。")
            self.canvas.show(charts.bar_chart, labels, means,
                             "观看时长与平均完成概率", "观看时长（小时）", "平均完成概率",
                             "概率", fmt="{:.2f}")
        else:
            order = ["手机", "电脑", "平板"]
            labels, means, counts = [], [], []
            for dev in order:
                sel = [p.prob for r, p in zip(self.records, self.preds)
                       if str(r.get("device_type")) == dev]
                if sel:
                    labels.append(f"{dev}\n({len(sel)}人)")
                    means.append(sum(sel) / len(sel))
                    counts.append(len(sel))
            if not labels:
                self.canvas.show(charts.empty_hint, "没有可用于对比的设备类型数据")
                return
            self.chart_note.set("横轴为设备类型（括号内为人数），纵轴为平均预测完成概率。")
            self.canvas.show(charts.bar_chart, labels, means,
                             "不同设备类型的平均完成概率", "设备类型", "平均完成概率",
                             "概率", fmt="{:.2f}")


def main() -> None:
    app = App()
    app.mainloop()