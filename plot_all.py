# -*- coding: utf-8 -*-
"""
太阳能电池综合绘图脚本
======================
只改 DATE 一行，一键生成 J-V / Box / EQE 三种图。

用法：
    1. 修改下方 DATE 变量
    2. python plot_all.py

前置：先运行 data_cleaner.py 完成数据清洗
输出：data/data-figure/jv/ 、 box/ 、 eqe/ 各自目录
"""

import os
import re

import numpy as np
import pandas as pd

# ---- matplotlib 后端设置 ----
if "MPLCONFIGDIR" not in os.environ and not os.access(os.path.expanduser("~/.matplotlib"), os.W_OK):
    mpl_config_dir = "C:/tmp/solar-cell-mplconfig"
    os.makedirs(mpl_config_dir, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = mpl_config_dir

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib import rcParams
from matplotlib.font_manager import fontManager


# ============================================================
# ★ 只需改这里 ★
# ============================================================
DATE = "1.1"
# ============================================================

# ---- 自动推导路径 ----
_mon, _day = DATE.replace(".", " ").split()[:2]
DATE_NODOT = f"{int(_mon):02d}{int(_day):02d}"
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_ROOT = os.path.join(PROJECT_ROOT, "data")
CLEAN_IV = os.path.join(DATA_ROOT, "clean-data", f"IV{DATE}")
CLEAN_EQE = os.path.join(DATA_ROOT, "clean-data", f"EQE{DATE}")
FIGURE = os.path.join(DATA_ROOT, "data-figure")

JV_INPUT = os.path.join(CLEAN_IV, f"{DATE_NODOT}-clean-IV.csv")
BOX_INPUT = os.path.join(CLEAN_IV, "box", f"{DATE_NODOT}-clean-ALL.csv")
EQE_INPUT = os.path.join(CLEAN_EQE, "all_eqe.csv")
COLOR_FILE = os.path.join(PROJECT_ROOT, "COLOR", "fishcolors.csv")


#标签配置  每次按需修改绘图标签
# ---- J-V curve plot config ----
JV_CHANNELS = None        # None = all channels; or [1,2,3,...]
# None = auto-extract from Name (e.g. single-channel 5 (2.CH_Ref(1)) -> 2)
JV_LABELS = []             # Optional legend names, e.g. ["Control", "Sample A"]
#JV_CHANNELS = [1, 2, 3, 4, 6, 8, 9, 10]  # manual channel example
#JV_LABELS = ["A", "B", "C", "D", "E", "F", "G", "H"]
JV_XMIN, JV_XMAX = 0, 1.4
JV_YMIN, JV_YMAX = -28, 0
JV_XTICKS = [0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4]
JV_YTICKS = [-28, -24, -20, -16, -12, -8, -4, 0]
JV_LINE_WIDTH = 3.0
JV_LINE_STYLE = "-"
JV_LEGEND_FONTSIZE = 16
# 所有单图使用相同画布、坐标框和留白；坐标框宽高比为 1.28:1。
SINGLE_FIG_WIDTH = 5.5
SINGLE_FIG_HEIGHT = SINGLE_FIG_WIDTH / 1.28
FRAME_WIDTH_HEIGHT_RATIO = 1.28
JV_FIG_WIDTH, JV_FIG_HEIGHT = SINGLE_FIG_WIDTH, SINGLE_FIG_HEIGHT


# ---- Box plot config ----
# Manual grouping: merge multiple Big_Substrate_ID into one column
BOX_GROUPS = None          # None = group by substrate ID; otherwise map group names to IDs
BOX_GROUP_ORDER = None
BOX_XLABELS = None  # None = use group name

# Each param: (col_name, ylabel, major_ytick_step, filename_prefix, ymin, ymax)
# 纵轴次刻度间隔自动设为主刻度步长的一半。
# ymin/ymax = None for auto-calculation
# Colors correspond to BOX_GROUP_ORDER and stay consistent across all parameters.
BOX_GROUP_COLORS = ["#E63946", "#1956AA", "#1BC648", "#DB7DDF", "#DFD636", "#7A44DD"]
BOX_PARAMS = [
    ("Voc (V)",       "Voc (V)",        0.1, "Voc",     0,   0.6),
    ("Jsc (mA/cm^2)", "Jsc (mA/cm²)",  1,    "Jsc",     0,  21),
    ("Rs (ohm)",      "Rs (ohm)",       30,   "Rs",      0,    300),
    ("FF (%)",        "FF (%)",         5,   "FF",      0,    70),
    ("PCE (%)",       "PCE (%)",        0.5,  "PCE",    0,    6.5),
    ("Rsh (ohm)",     "Rsh (ohm)",      3000,"Rsh",    0,     30000),

]



# ---- EQE curve plot config ----
EQE_CHANNELS = None   # None = all channels; or [1,2,3,...]
EQE_LABELS = {}           # Optional mapping: {channel_no: legend_name}
EQE_COLORS = {}       # {channel_no: "#hex"}, e.g. {1: "#1f77b4"}
EQE_LINE_WIDTH = 2.0
EQE_LINE_STYLE = "-"
EQE_LEGEND_FONTSIZE = JV_LEGEND_FONTSIZE
EQE_LEGEND_NCOL = 1
EQE_LEGEND_MAX = 18
EQE_FIG_WIDTH, EQE_FIG_HEIGHT = SINGLE_FIG_WIDTH, SINGLE_FIG_HEIGHT

# ============================================================
# 通用工具
# ============================================================

def setup_fonts():
    """配置英文字体，并为中文字符提供系统字体回退。"""
    available = [f.name for f in fontManager.ttflist]
    english_font = "Arial" if "Arial" in available else "DejaVu Sans"
    chinese_candidates = ["Songti SC", "STSong", "Heiti SC", "Arial Unicode MS"]
    chinese_font = next((name for name in chinese_candidates if name in available), None)

    rcParams["font.family"] = [english_font]
    rcParams["font.sans-serif"] = [english_font]
    rcParams["font.weight"] = "bold"
    rcParams["axes.labelweight"] = "bold"
    rcParams["axes.titleweight"] = "bold"
    rcParams["mathtext.fontset"] = "custom"
    rcParams["mathtext.rm"] = f"{english_font}:bold"
    rcParams["mathtext.it"] = f"{english_font}:bold:italic"
    rcParams["mathtext.bf"] = f"{english_font}:bold"
    if chinese_font:
        rcParams["font.family"] = [english_font, chinese_font]
        print(f"  [OK] {english_font} 已应用，中文字体回退到 {chinese_font}")
    else:
        print(f"  [!] 未找到中文字体，当前使用 {english_font}")
    rcParams["axes.unicode_minus"] = True


def apply_single_figure_layout(fig):
    """固定单图坐标框位置和物理尺寸，避免标签长短改变框大小。"""
    ax = fig.axes[0]
    ax.set_position([0.21, 0.22, 0.76, 0.73])
    ax.set_box_aspect(1 / FRAME_WIDTH_HEIGHT_RATIO)


def save_figure(fig, path, dpi=300):
    """保存为高质量 JPG。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if len(fig.axes) == 1:
        apply_single_figure_layout(fig)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.04, facecolor="white",
                dpi=dpi, format="jpeg", pil_kwargs={"quality": 95})
    plt.close(fig)
    print(f"  已保存: {path}")


def apply_frame_style(ax, lw=2):
    """全封闭黑色边框 + 内刻度。"""
    for spine in ax.spines.values():
        spine.set_linewidth(lw)
        spine.set_color("black")
        spine.set_visible(True)
    ax.set_box_aspect(1 / FRAME_WIDTH_HEIGHT_RATIO)
    ax.tick_params(which="both", direction="in", top=False, right=False,
                   bottom=True, left=True)
    ax.tick_params(which="major", length=5, width=2, labelsize=15)
    ax.tick_params(which="minor", length=3, width=1.2)
    if isinstance(ax.yaxis.get_minor_locator(), ticker.NullLocator):
        ax.yaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    ax.grid(True, axis="y", which="major", linestyle="--", alpha=0.3, linewidth=0.5)
    ax.grid(False, axis="x", which="both")
    # 英文统一为 Arial 加粗，中文沿用 setup_fonts 中配置的字体回退。
    x_font_family = list(rcParams["font.family"])
    for text in [*ax.get_xticklabels(), ax.xaxis.label, ax.xaxis.get_offset_text()]:
        text.set_fontfamily(x_font_family)
        text.set_fontsize(15)
        text.set_fontweight("bold")
    for text in [*ax.get_yticklabels(), ax.yaxis.label, ax.yaxis.get_offset_text()]:
        text.set_fontfamily(x_font_family)
        text.set_fontweight("bold")


def gen_colors(n, color_file=None):
    """生成颜色序列：优先 fishcolors.csv，不够用 hsv 补。"""
    colors = []
    if color_file and os.path.exists(color_file):
        try:
            df_c = pd.read_csv(color_file)
            for col_name in ["color", "Color", "hex", "#", "value"]:
                if col_name in df_c.columns:
                    colors.extend(df_c[col_name].dropna().astype(str).tolist())
                    break
        except Exception:
            pass
    colors = [c for c in colors if re.match(r"^#[0-9a-fA-F]{6}$", c)]
    if len(colors) < n:
        extra = n - len(colors)
        hsv = plt.get_cmap("hsv")
        for c in hsv(np.linspace(0, 1, extra + 1)[:-1]):
            hx = matplotlib.colors.to_hex(c)
            if hx not in colors:
                colors.append(hx)
    while len(colors) < n:
        colors.extend(colors)
    return colors[:n]


# ============================================================
# === 1. J-V 曲线绘图 ========================================
# ============================================================

def parse_jv_data(jv_df):
    """解析 headerless JV CSV，返回 {channel_no: {name, voltage, current_density}}。"""
    n_rows, n_cols = jv_df.shape
    header_row = jv_df.iloc[0].astype(str)

    channel_starts = []
    channel_numbers = []
    for col_idx in range(n_cols):
        cell = str(header_row.iloc[col_idx]).strip()
        if cell.startswith("No."):
            channel_starts.append(col_idx)
            try:
                ch_num = int(str(header_row.iloc[col_idx + 1]).strip())
            except ValueError:
                ch_num = len(channel_numbers) + 1
            channel_numbers.append(ch_num)

    jv_data = {}
    for ch_num, start_col in zip(channel_numbers, channel_starts):
        end_col = start_col + 5
        block = jv_df.iloc[1:, start_col:min(end_col, n_cols)]
        block.columns = ["Label", "Pad", "Volt_V", "Current_mA", "J_mA_cm2"]

        data_start_row = None
        for r_idx in range(len(block)):
            label_val = str(block.iloc[r_idx, 0]).strip()
            v = block.iloc[r_idx, 2] if block.shape[1] > 2 else None
            try:
                v = float(v)
                if -2 <= v <= 3:
                    data_start_row = r_idx
                    break
            except (ValueError, TypeError):
                continue

        if data_start_row is None:
            continue

        name_row = block.iloc[data_start_row - 1, 0] if data_start_row > 0 else ""
        name_str = str(name_row).strip()

        ch_name = f"CH{ch_num}"
        name_match = re.search(r"\((\d+)\.", name_str)
        if name_match:
            ch_name = name_match.group(1)

        collect_rows = []
        for r_idx in range(data_start_row, len(block)):
            row = block.iloc[r_idx].tolist()
            if str(row[0]).strip().lower() in ("name", "comment", "test mode", ""):
                continue
            try:
                vol = float(row[2]) if len(row) > 2 else None
                jval = float(row[4]) if len(row) > 4 else None
                if vol is None or jval is None:
                    continue
                if abs(vol) > 5:
                    continue
                collect_rows.append((vol, jval))
            except (ValueError, TypeError):
                continue

        if not collect_rows:
            continue

        df_ch = pd.DataFrame(collect_rows, columns=["Voltage_V", "J_mA_cm2"])
        jv_data[ch_num] = {"name": ch_name, "data": df_ch}

    return jv_data


def run_jv_plot():
    """绘制 J-V 曲线。"""
    print("\n" + "=" * 60)
    print("  [1/3] J-V 曲线绘图")
    print("=" * 60)

    if not os.path.exists(JV_INPUT):
        print(f"  [跳过] 文件不存在: {JV_INPUT}")
        return

    df = pd.read_csv(JV_INPUT, header=None)
    jv_data = parse_jv_data(df)
    if not jv_data:
        print("  [错误] 未能解析 JV 数据")
        return

    channels = JV_CHANNELS if JV_CHANNELS else sorted(jv_data.keys())
    channels = [c for c in channels if c in jv_data]
    if not channels:
        print("  [错误] 没有可绘制的通道")
        return

    colors = gen_colors(len(channels), COLOR_FILE)

    fig, ax = plt.subplots(figsize=(JV_FIG_WIDTH, JV_FIG_HEIGHT))
    for idx, ch in enumerate(channels):
        ch_data = jv_data[ch]["data"]
        label = JV_LABELS[idx] if JV_LABELS and idx < len(JV_LABELS) else jv_data[ch]["name"]
        df_sorted = ch_data.sort_values("Voltage_V")
        ax.plot(df_sorted["Voltage_V"], df_sorted["J_mA_cm2"],
                JV_LINE_STYLE, linewidth=JV_LINE_WIDTH, color=colors[idx],
                label=str(label), solid_capstyle="round")

    ax.set_xlim(JV_XMIN, JV_XMAX)
    ax.set_ylim(JV_YMAX, JV_YMIN)
    ax.set_xlabel("Voltage (V)", fontsize=15, fontweight="bold")
    ax.set_ylabel("[J (mA/cm2$)]", fontsize=18, fontweight="bold")
    ax.set_xticks(JV_XTICKS)
    ax.set_yticks(sorted(JV_YTICKS, reverse=True))
    ax.legend(loc="upper right", frameon=False, ncol=1, borderpad=0.8,
              prop={"size": JV_LEGEND_FONTSIZE, "weight": "bold"})
    ax.grid(True, linestyle="--", alpha=0.3, linewidth=0.5)
    plt.setp(ax.get_xticklabels(), fontweight="bold")
    plt.setp(ax.get_yticklabels(), fontweight="bold")
    apply_frame_style(ax)
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    plt.tight_layout()

    box_input_dir = os.path.dirname(BOX_INPUT)
    input_parent_dir = os.path.dirname(box_input_dir)
    out_dir = get_output_folder(input_parent_dir, os.path.join(FIGURE, "jv"))
    save_figure(fig, os.path.join(out_dir, "jv_all_plot.jpg"))


# ============================================================
# === 2. Box 箱型图 ==========================================
# ============================================================

def load_box_data(path):
    """读取 basic CSV，从 Name 首位数字提取 Category。"""
    df = pd.read_csv(path)
    for col in ["Voc (V)", "PCE (%)", "Jsc (mA/cm^2)", "FF (%)", "Rs (ohm)", "Rsh (ohm)"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "Name" in df.columns:
        df["Category"] = df["Name"].astype(str).str.extract(r"^(\d+)", expand=False)
    else:
        df["Category"] = "1"
    return df
def apply_grouping(df):
    """应用手动分组。"""
    if BOX_GROUPS is None:
        cats = sorted(df["Category"].unique(), key=lambda x: (len(x), x))
        groups = cats
    else:
        cat_to_group = {}
        for g_name, cat_list in BOX_GROUPS.items():
            for c in cat_list:
                cat_to_group[str(c).strip()] = g_name
        df["Group"] = df["Category"].map(cat_to_group)
        df = df.dropna(subset=["Group"])
        groups = BOX_GROUP_ORDER if BOX_GROUP_ORDER else sorted(set(cat_to_group.values()))
    return df, groups


def plot_single_box(ax, df, col, ylabel, tick_step, group_colors,
                    groups, xlabels, ymin, ymax):
    """绘制单个参数的箱型图。"""
    data_list = []
    for g in groups:
        if BOX_GROUPS is not None:
            subset = df[df["Group"] == g][col].dropna()
        else:
            subset = df[df["Category"] == g][col].dropna()
        data_list.append(subset.values)

    bp = ax.boxplot(data_list, patch_artist=True, widths=0.6325, showfliers=True,
                    showmeans=True,
                    meanprops={"marker": "s", "markersize": 4,
                               "markerfacecolor": "none", "markeredgecolor": "black",
                               "markeredgewidth": 1.0, "zorder": 4},
                    medianprops={"color": "black", "linewidth": 1.5},
                    boxprops={"edgecolor": "black", "linewidth": 1.5},
                    whiskerprops={"color": "black", "linewidth": 1.2},
                    capprops={"color": "black", "linewidth": 1.2})

    for patch, color in zip(bp["boxes"], group_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.55)

    positions = list(range(1, len(data_list) + 1))
    for i, vals in enumerate(data_list):
        if len(vals):
            x_jitter = np.random.normal(positions[i], 0.08, len(vals))
            ax.scatter(x_jitter, vals, color=group_colors[i], s=5,
                       zorder=3, alpha=1.0, edgecolors="none")

    ax.set_xticks(positions)
    if xlabels and len(xlabels) == len(groups):
        ax.set_xticklabels(xlabels, fontsize=15, fontweight="bold")
    else:
        ax.set_xticklabels(groups, fontsize=15, fontweight="bold")

    ax.set_ylabel(ylabel, fontsize=18, fontweight="bold")
    if ymin is not None or ymax is not None:
        cy_min, cy_max = ax.get_ylim()
        ax.set_ylim(ymin if ymin is not None else cy_min,
                    ymax if ymax is not None else cy_max)
    ax.yaxis.set_major_locator(ticker.MultipleLocator(tick_step))
    ax.yaxis.set_minor_locator(ticker.MultipleLocator(tick_step / 2))
    ax.grid(True, axis="y", linestyle="--", alpha=0.3, linewidth=0.5)
    ax.grid(False, axis="x")
    apply_frame_style(ax)



def wrap_box_tick_labels(fig, pad=1.08):
    """按实际字体和相邻刻度间距换行，保留完整标签内容。"""
    width_limits = {}
    for _ in range(3):
        if len(fig.axes) == 1:
            apply_single_figure_layout(fig)
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        for ax in fig.axes:
            ticks = ax.get_xticks()
            if len(ticks) < 2:
                continue
            centers = ax.transData.transform([(x, 0) for x in ticks])[:, 0]
            available = float(np.min(np.diff(centers))) * 0.95
            width_limits[ax] = available
            wrapped_labels = []
            for label in ax.get_xticklabels():
                if not hasattr(label, "_box_full_label"):
                    label._box_full_label = label.get_text()
                font = label.get_fontproperties()

                def fits(text):
                    return renderer.get_text_width_height_descent(
                        text, font, ismath=False)[0] <= width_limits[ax]

                lines = []
                for paragraph in label._box_full_label.split("\n"):
                    line = ""
                    for word in paragraph.split():
                        candidate = f"{line} {word}" if line else word
                        if fits(candidate):
                            line = candidate
                            continue
                        if line:
                            lines.append(line)
                        line = ""
                        # 连续长字符串也能换行，不截断或省略字符。
                        for char in word:
                            if line and not fits(line + char):
                                lines.append(line)
                                line = ""
                            line += char
                    lines.append(line)
                wrapped_labels.append("\n".join(lines))
                label.set_multialignment("center")
            # 固定刻度标签，避免绘制时 formatter 恢复未换行文本。
            ax.set_xticklabels(wrapped_labels)
        if len(fig.axes) == 1:
            apply_single_figure_layout(fig)
        else:
            fig.tight_layout(pad=pad)


def get_output_folder(input_file, output_base):
    parent_folder = DATE_NODOT
    output_folder = os.path.join(output_base, parent_folder)
    os.makedirs(output_folder, exist_ok=True)
    return output_folder

def run_box_plot():
    """绘制 6 个独立箱型图 + 1 个合并箱型图。"""
    print("\n" + "=" * 60)
    print("  [2/3] Box 箱型图绘图")
    print("=" * 60)

    if not os.path.exists(BOX_INPUT):
        print(f"  [跳过] 文件不存在: {BOX_INPUT}")
        return

    df = load_box_data(BOX_INPUT)
    df, groups = apply_grouping(df)
    print(f"  数据量: {len(df)} 行, 分组: {groups}")
    group_colors = BOX_GROUP_COLORS[:len(groups)]
    if len(group_colors) < len(groups):
        group_colors.extend(gen_colors(len(groups) - len(group_colors)))

    box_input_dir = os.path.dirname(BOX_INPUT)
    input_parent_dir = os.path.dirname(box_input_dir)
    out_dir = get_output_folder(input_parent_dir, os.path.join(FIGURE, "box"))

    # 6 张单图
    for col, ylabel, tick_step, prefix, ymin, ymax in BOX_PARAMS:
        fig, ax = plt.subplots(figsize=(SINGLE_FIG_WIDTH, SINGLE_FIG_HEIGHT))
        plot_single_box(ax, df, col, ylabel, tick_step, group_colors, groups,
                        BOX_XLABELS, ymin, ymax)
        wrap_box_tick_labels(fig)
        save_figure(fig, os.path.join(out_dir, f"{prefix}_all_plot.jpg"))

    # 1 张合并图
    fig, axes = plt.subplots(2, 3, figsize=(22, 12))
    axes = axes.flatten()
    for idx, (col, ylabel, tick_step, prefix, ymin, ymax) in enumerate(BOX_PARAMS):
        plot_single_box(axes[idx], df, col, ylabel, tick_step, group_colors,
                        groups, BOX_XLABELS, ymin, ymax)
    wrap_box_tick_labels(fig, pad=2)
    save_figure(fig, os.path.join(out_dir, "all_combined.jpg"))


# ============================================================
# === 3. EQE 曲线绘图 ========================================
# ============================================================


def run_eqe_plot():
    """绘制 EQE 曲线。"""
    print("\n" + "=" * 60)
    print("  [3/3] EQE 曲线绘图")
    print("=" * 60)

    if not os.path.exists(EQE_INPUT):
        print(f"  [跳过] 文件不存在: {EQE_INPUT}")
        return

    df = pd.read_csv(EQE_INPUT)
    required = ["EQE_Channel", "Source_Name", "Wavelength (nm)", "EQE (%)"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        print(f"  [错误] all_eqe.csv 缺少列: {missing}")
        return

    df["EQE_Channel"] = pd.to_numeric(df["EQE_Channel"], errors="coerce").astype("Int64")
    df["Wavelength (nm)"] = pd.to_numeric(df["Wavelength (nm)"], errors="coerce")
    df["EQE (%)"] = pd.to_numeric(df["EQE (%)"], errors="coerce")
    df = df.dropna(subset=["EQE_Channel", "Wavelength (nm)", "EQE (%)"])

    available = sorted(df["EQE_Channel"].dropna().unique().astype(int))
    channels = EQE_CHANNELS if EQE_CHANNELS else available
    channels = [c for c in channels if c in available]
    if not channels:
        print("  [错误] 没有可绘制的 EQE 通道")
        return

    colors = gen_colors(len(channels))
    fig, ax = plt.subplots(figsize=(EQE_FIG_WIDTH, EQE_FIG_HEIGHT))

    all_wl, all_eqe = [], []
    for idx, ch in enumerate(channels):
        sub = df[df["EQE_Channel"] == ch].sort_values("Wavelength (nm)")
        names = sub["Source_Name"].dropna().astype(str).unique()
        label = EQE_LABELS.get(ch, names[0] if len(names) else f"EQE {ch}")
        color = EQE_COLORS.get(str(ch), EQE_COLORS.get(ch, colors[idx]))
        all_wl.extend(sub["Wavelength (nm)"].tolist())
        all_eqe.extend(sub["EQE (%)"].tolist())
        ax.plot(sub["Wavelength (nm)"], sub["EQE (%)"],
                EQE_LINE_STYLE, linewidth=EQE_LINE_WIDTH, color=color,
                label=str(label), solid_capstyle="round")

    if all_wl:
        ax.set_xlim(min(all_wl), max(all_wl))
    if all_eqe:
        upper = 100 if max(all_eqe) <= 100 else np.ceil(max(all_eqe) / 10) * 10
        ax.set_ylim(0, upper)

    ax.set_xlabel("Wavelength (nm)", fontsize=15, fontweight="bold")
    ax.set_ylabel("EQE (%)", fontsize=18, fontweight="bold")

    handles, labels = ax.get_legend_handles_labels()
    if len(handles) > EQE_LEGEND_MAX:
        handles = handles[:EQE_LEGEND_MAX]
        labels = labels[:EQE_LEGEND_MAX]
    if handles:
        ax.legend(handles, labels, loc="upper right",
                  bbox_to_anchor=(0.98, 0.98), bbox_transform=ax.transAxes,
                  prop={"size": EQE_LEGEND_FONTSIZE, "weight": "bold"},
                  frameon=True, framealpha=0.72,
                  facecolor="white", edgecolor="none", ncol=EQE_LEGEND_NCOL,
                  borderpad=0.35, labelspacing=0.25, handlelength=1.6,
                  handletextpad=0.45, borderaxespad=0.0)

    ax.grid(False)
    plt.setp(ax.get_xticklabels(), fontweight="bold")
    plt.setp(ax.get_yticklabels(), fontweight="bold")
    apply_frame_style(ax)
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator(2))
    plt.tight_layout()

    out_dir = get_output_folder(EQE_INPUT, os.path.join(FIGURE, "eqe"))
    save_figure(fig, os.path.join(out_dir, "eqe_all_plot.jpg"))


# ============================================================
# 主入口
# ============================================================

def main():
    print("=" * 60)
    print(f"  太阳能电池综合绘图 — 日期: {DATE}")
    print("=" * 60)
    setup_fonts()

    run_jv_plot()
    run_box_plot()
    run_eqe_plot()

    print("\n" + "=" * 60)
    print("  全部绘图完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
