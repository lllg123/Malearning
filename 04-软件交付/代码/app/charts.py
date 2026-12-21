# -*- coding: utf-8 -*-
"""图表绘制：直接用 tkinter Canvas 画坐标轴、网格与柱形。

不引入 matplotlib，安装包体积可以压到一百兆以内；四张图都带标题、
坐标轴名称、刻度与数值标注，满足“注明图例、单位或坐标含义”的要求。
"""

from __future__ import annotations

import tkinter as tk

BG = "#FFFFFF"
AXIS = "#8A94A6"
GRID = "#E6EAF0"
TEXT = "#34405A"
BAR = "#3E7BDB"
BAR_DARK = "#C0392B"
BAR_MID = "#E0A33E"
BAR_LOW = "#3E9E6E"
FONT = "Microsoft YaHei UI"


def nice_step(raw: float) -> float:
    """把刻度间隔规整到 1/2/2.5/5×10^k，避免出现 0、2、4、6、9、11 这种跳动。"""
    import math

    if raw <= 0:
        return 1.0
    exp = math.floor(math.log10(raw))
    base = raw / (10 ** exp)
    for cand in (1, 2, 2.5, 5, 10):
        if base <= cand:
            base = cand
            break
    return base * (10 ** exp)


class ChartCanvas(tk.Canvas):
    """一个会随窗口缩放自动重绘的图表面板。"""

    def __init__(self, master, **kw):
        super().__init__(master, bg=BG, highlightthickness=0, **kw)
        self._renderer = None
        self._args: tuple = ()
        self._kwargs: dict = {}
        self.bind("<Configure>", self._on_resize)

    # ------------------------------------------------------------------ 接口
    def show(self, renderer, *args, **kwargs) -> None:
        self._renderer = renderer
        self._args = args
        self._kwargs = kwargs
        self.redraw()

    def redraw(self) -> None:
        if self._renderer is None:
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        self._renderer(self, w, h, *self._args, **self._kwargs)

    def _on_resize(self, _event=None) -> None:
        self.redraw()

    # ------------------------------------------------------------------ 公共绘制
    def frame(self, w: int, h: int, title: str, xlabel: str, ylabel: str,
              left: int = 66, right: int = 28, top: int = 52, bottom: int = 62):
        self.create_text(left - 46, 22, text=title, anchor="w",
                         font=(FONT, 12, "bold"), fill=TEXT)
        self.create_line(left, h - bottom, w - right, h - bottom, fill=AXIS, width=1)
        self.create_line(left, top, left, h - bottom, fill=AXIS, width=1)
        self.create_text((left + w - right) / 2, h - 20, text=xlabel,
                         font=(FONT, 9), fill=TEXT)
        self.create_text(16, (top + h - bottom) / 2, text=ylabel, angle=90,
                         font=(FONT, 9), fill=TEXT)
        return left, top, w - right, h - bottom

    def y_axis(self, box, raw_max: float, ticks: int = 5, fmt: str = "{:.0f}"):
        left, top, right, bottom = box
        step = nice_step(raw_max / ticks)
        vmax = step * ticks
        for i in range(ticks + 1):
            val = step * i
            y = bottom - (bottom - top) * (val / vmax)
            self.create_line(left, y, right, y, fill=GRID, dash=(2, 4))
            self.create_text(left - 8, y, text=fmt.format(val), anchor="e",
                             font=(FONT, 8), fill=AXIS)
        return lambda v: bottom - (bottom - top) * (min(v, vmax) / vmax)


def bar_chart(canvas: ChartCanvas, w: int, h: int, labels: list[str], values: list[float],
              title: str, xlabel: str, ylabel: str, unit: str = "",
              colors: list[str] | None = None, fmt: str = "{:.0f}",
              value_unit: str = "") -> None:
    box = canvas.frame(w, h, title, xlabel, ylabel)
    left, top, right, bottom = box
    raw = max(values) * 1.02 if values and max(values) > 0 else 1
    ypos = canvas.y_axis(box, raw, fmt=fmt)
    n = max(1, len(labels))
    slot = (right - left) / n
    bar_w = min(64.0, slot * 0.56)
    for i, (lab, val) in enumerate(zip(labels, values)):
        cx = left + slot * (i + 0.5)
        y = ypos(val)
        color = colors[i] if colors and i < len(colors) else BAR
        canvas.create_rectangle(cx - bar_w / 2, y, cx + bar_w / 2, bottom,
                               fill=color, outline="")
        canvas.create_text(cx, y - 10, text=f"{val:.2f}".rstrip("0").rstrip(".")
                           if isinstance(val, float) and val % 1 else f"{val:.0f}",
                           font=(FONT, 9, "bold"), fill=TEXT)
        canvas.create_text(cx, bottom + 16, text=lab, font=(FONT, 9), fill=TEXT)
    if value_unit:
        canvas.create_text(right - 4, top + 4, text=value_unit, anchor="ne",
                           font=(FONT, 8), fill=AXIS)


def histogram(canvas: ChartCanvas, w: int, h: int, values: list[float], bins: int,
              title: str, xlabel: str, ylabel: str) -> None:
    counts = [0] * bins
    for v in values:
        idx = min(bins - 1, max(0, int(v * bins)))
        counts[idx] += 1
    box = canvas.frame(w, h, title, xlabel, ylabel)
    left, top, right, bottom = box
    raw = max(counts) * 1.02 if counts and max(counts) > 0 else 1
    ypos = canvas.y_axis(box, raw, fmt="{:.0f}")
    slot = (right - left) / bins
    for i, c in enumerate(counts):
        x0 = left + slot * i + 3
        x1 = left + slot * (i + 1) - 3
        y = ypos(c)
        canvas.create_rectangle(x0, y, x1, bottom, fill=BAR, outline="")
        if c:
            canvas.create_text((x0 + x1) / 2, y - 9, text=str(c),
                               font=(FONT, 8), fill=TEXT)
    for i in range(0, bins + 1, 2):
        x = left + slot * i
        canvas.create_text(x, bottom + 14, text=f"{i / bins:.1f}",
                           font=(FONT, 8), fill=AXIS)


def line_chart(canvas: ChartCanvas, w: int, h: int, xs: list[float], ys: list[float],
               title: str, xlabel: str, ylabel: str, xfmt: str = "{:.0f}") -> None:
    box = canvas.frame(w, h, title, xlabel, ylabel)
    left, top, right, bottom = box
    ymax = max(ys) * 1.05 if ys and max(ys) > 0 else 1
    ypos = canvas.y_axis(box, ymax, fmt="{:.2f}")
    n = len(xs)
    span = (right - left) / max(1, n - 1)
    pts = []
    for i, (x, y) in enumerate(zip(xs, ys)):
        px = left + span * i
        pts += [px, ypos(y)]
        canvas.create_text(px, bottom + 14, text=xfmt.format(x), font=(FONT, 8), fill=AXIS)
    if len(pts) >= 4:
        canvas.create_line(*pts, fill=BAR, width=2, smooth=False)
    for i in range(0, len(pts), 2):
        canvas.create_oval(pts[i] - 3, pts[i + 1] - 3, pts[i] + 3, pts[i + 1] + 3,
                           fill=BAR, outline="")


def empty_hint(canvas: ChartCanvas, w: int, h: int, text: str) -> None:
    canvas.create_text(w / 2, h / 2, text=text, font=(FONT, 11), fill=AXIS,
                       justify="center")