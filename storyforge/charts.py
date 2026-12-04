"""Simple, readable data charts for business videos (bar / line), drawn locally with matplotlib.

Numbers come from the script's chart scenes, which the planner only keeps when every value appears in the research
notes (see planner._verify_chart), so charts never show invented figures.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import config  # noqa: E402

BG, FG, ACCENT, GRID = "#0f1720", "#f3f4f6", "#f2b33d", "#2a3646"


def _font():
    from pathlib import Path
    from matplotlib import font_manager
    for f in sorted(Path(config.FONTS_DIR).glob("*.ttf")):
        try:
            font_manager.fontManager.addfont(str(f))
            return font_manager.FontProperties(fname=str(f)).get_name()
        except Exception:
            continue
    return "DejaVu Sans"


def render(chart, out_path, size=(1920, 1080)):
    w, h = size
    fam = _font()
    plt.rcParams.update({"font.family": fam, "text.color": FG, "axes.labelcolor": FG,
                         "xtick.color": FG, "ytick.color": FG})
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100, facecolor=BG)
    vertical = h > w
    ax = fig.add_axes([0.1, 0.3 if vertical else 0.17, 0.82, 0.45 if vertical else 0.6], facecolor=BG)
    labels = [str(x) for x in chart["labels"]]
    values = [float(v) for v in chart["values"]]
    unit = chart.get("unit", "")
    if chart.get("kind") == "line":
        ax.plot(labels, values, color=ACCENT, linewidth=6, marker="o", markersize=14)
        for x, v in zip(labels, values):
            ax.annotate(_fmt(v, unit), (x, v), textcoords="offset points", xytext=(0, 18), ha="center",
                        fontsize=26 if not vertical else 30, color=FG)
    else:
        bars = ax.bar(labels, values, color=ACCENT, width=0.6)
        for b, v in zip(bars, values):
            ax.annotate(_fmt(v, unit), (b.get_x() + b.get_width() / 2, b.get_height()), textcoords="offset points",
                        xytext=(0, 10), ha="center", fontsize=26 if not vertical else 30, color=FG)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.yaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=24 if not vertical else 28, length=0)
    ax.tick_params(axis="y", labelsize=18, length=0)
    ax.set_ylim(0, max(values) * 1.22 if max(values) > 0 else 1)
    fig.text(0.08, 0.88 if not vertical else 0.84, chart.get("title", ""), fontsize=44 if not vertical else 54,
             color=FG, weight="bold", wrap=True)
    if chart.get("source"):
        fig.text(0.08, 0.05 if not vertical else 0.2, f"Source: {chart['source']}"[:110], fontsize=18, color="#9aa4b2")
    fig.savefig(out_path, facecolor=BG, format="jpg", pil_kwargs={"quality": 92})
    plt.close(fig)
    return out_path


def _fmt(v, unit):
    s = f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.1f}"
    u = (unit or "").strip()
    if u.startswith("$"):
        return f"${s}{u[1:]}"
    return f"{s}{(' ' + u) if u and not u.startswith('%') else u}"
