# -*- coding: utf-8 -*-
"""График: популярные ниши инфопродуктов в России, 2026 (млрд ₽) — для docx-отчёта."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt

fm.fontManager.addfont("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
fm.fontManager.addfont("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# данные: blog.zazumedia.ru (Тренды инфобизнеса 2026)
niches = ["Обучение\nпрофессиям", "Предпринимательство", "Здоровье", "Психология"]
vals = [7.8, 4.6, 4.1, 3.7]
ACCENT = "#D4875A"
GREY = "#B0B0B0"

fig, ax = plt.subplots(figsize=(10, 5.2), constrained_layout=True)
colors = [ACCENT, GREY, GREY, GREY]
bars = ax.bar(niches, vals, color=colors, width=0.55, zorder=3)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.1f}".replace(".", ",") + " млрд ₽",
            ha="center", va="bottom", fontsize=11, fontweight="bold", color="#2C3E50")
ax.set_ylabel("Объём рынка, млрд ₽", fontsize=11)
ax.set_ylim(0, 9)
ax.grid(True, axis="y", alpha=0.3, zorder=0)
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(axis="x", labelsize=10.5)
fig.savefig("/home/z/my-project/scripts/growth_niches.png", dpi=200)
print("график сохранён")
