"""Matplotlib headless PNG chart renderer embedded in PDF and DOCX reports."""

from __future__ import annotations

from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PALETTE = ["#0284c7", "#0ea5e9", "#f59e0b", "#ea580c", "#dc2626", "#6366f1", "#14b8a6", "#64748b"]


def render_chart_png(title: str, kind: str, series: list[tuple[str, float]]) -> bytes:
    """Render a clean chart into PNG bytes using the non-interactive Agg backend."""
    labels = [str(k)[:22] for k, _ in series] or ["Sin datos"]
    values = [float(v) for _, v in series] or [0.0]

    fig, ax = plt.subplots(figsize=(6.8, 2.9), dpi=140)
    try:
        fig.patch.set_facecolor("#ffffff")
        ax.set_facecolor("#f8fafc")

        if kind == "pie" and sum(values) > 0:
            non_zero = [(lbl, val, PALETTE[idx % len(PALETTE)]) for idx, (lbl, val) in enumerate(zip(labels, values))
                        if val > 0]
            p_labels = [x[0] for x in non_zero]
            p_vals = [x[1] for x in non_zero]
            p_cols = [x[2] for x in non_zero]
            ax.pie(p_vals, labels=p_labels, colors=p_cols, autopct="%1.0f%%", startangle=140,
                   textprops={"fontsize": 8, "color": "#0f172a"})
            ax.axis("equal")
        elif kind == "line":
            ax.plot(range(len(labels)), values, marker="o", color="#0284c7", linewidth=2, markersize=4)
            ax.fill_between(range(len(labels)), values, color="#0284c7", alpha=0.14)
            step = max(1, len(labels) // 8)
            ticks = list(range(0, len(labels), step))
            ax.set_xticks(ticks)
            ax.set_xticklabels([labels[i] for i in ticks], rotation=25, ha="right", fontsize=7.5)
            ax.grid(axis="y", linestyle="--", alpha=0.45)
        else:
            colors = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]
            bars = ax.bar(range(len(labels)), values, color=colors, width=0.58)
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
            ax.grid(axis="y", linestyle="--", alpha=0.45)
            max_v = max(values) if values else 0.0
            ax.set_ylim(0, max(max_v * 1.18, 1.0))
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    bar.get_height() + max(max_v * 0.02, 0.05),
                    f"{val:g}",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    color="#1e293b",
                )

        ax.set_title(title, fontsize=10, fontweight="bold", color="#0f172a", pad=10)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        fig.tight_layout()

        buf = BytesIO()
        fig.savefig(buf, format="png", dpi=140)
        return buf.getvalue()
    finally:
        plt.close(fig)
