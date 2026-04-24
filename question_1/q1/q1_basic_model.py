import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')
FIG_DIR = os.path.join(BASE_DIR, 'figures')

# ================= Configure Academic Aesthetics =================
# 全局设置经典学术字体 Times New Roman
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False

# 恢复学术标准的封闭式边框与线条粗细
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True
plt.rcParams['axes.linewidth'] = 1.2

# 刻度线朝内 (学术期刊标准)
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'

# ================= 1. Data Loading & Preprocessing =================
# 请确保 '附件2_每小时借还记录.csv' 与此脚本在同一目录下
df = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))

# 按照日期和小时求和所有站点的借出量
B_total_series = df.groupby(['日期', '小时(0-23)'])['借出量'].sum().reset_index()

# ================= 2. Smoothing & Boundaries =================
B_total_1d = B_total_series['借出量'].values
smoothed_1d = pd.Series(B_total_1d).rolling(window=3, center=True).mean()

# 边界处理：保留原始数据
smoothed_1d.iloc[0] = B_total_1d[0]
smoothed_1d.iloc[-1] = B_total_1d[-1]

B_total_series['smoothed_B'] = smoothed_1d

# ================= 3. Reshaping & Dual Thresholds =================
B_raw_df = B_total_series.pivot(index='日期', columns='小时(0-23)', values='借出量')
B_smooth_df = B_total_series.pivot(index='日期', columns='小时(0-23)', values='smoothed_B')

mu_B = B_smooth_df.values.mean()
Q80_B = B_smooth_df.apply(lambda x: np.percentile(x, 80), axis=1)

peak_mask = pd.DataFrame(False, index=B_smooth_df.index, columns=B_smooth_df.columns)
for date in B_smooth_df.index:
    threshold = max(Q80_B[date], mu_B)
    peak_mask.loc[date] = B_smooth_df.loc[date] >= threshold

# ================= Fig 1: Methodology Demonstration =================
plt.figure(figsize=(10, 5))
day_str = '2025-04-08'
hours = np.arange(24)

# 使用偏稳重的学术配色
plt.bar(hours, B_raw_df.loc[day_str], color='#D0D0D0', edgecolor='grey', label='Raw Outbound Volume')
plt.plot(hours, B_smooth_df.loc[day_str], color='#005293', linewidth=2.5, label='3-Hour Centered MA')
plt.axhline(y=Q80_B[day_str], color='#C8102E', linestyle='--', linewidth=2, label=r'Relative Threshold ($Q_{0.8}$)')
plt.axhline(y=mu_B, color='#F2A900', linestyle='-.', linewidth=2, label=r'Absolute Mean ($\mu_B$)')

plt.fill_between(hours, B_smooth_df.loc[day_str], Q80_B[day_str], 
                 where=(peak_mask.loc[day_str]), color='#005293', alpha=0.15, label='Identified Peak Periods')

plt.title(f'Demonstration of Peak Demand Identification Methodology ({day_str})', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.ylabel('Outbound Volume (Bicycles)', fontsize=12, fontweight='bold')
plt.xticks(hours)
plt.grid(axis='y', linestyle='--', alpha=0.5)

# 严谨的学术图例：带有立体阴影框
plt.legend(frameon=True, shadow=True, edgecolor='black', loc='upper left', fontsize=10)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig1_Methodology.png'), dpi=300, bbox_inches='tight')
plt.show()

# ================= Fig 2: Spatio-Temporal Heatmap =================
plt.figure(figsize=(12, 6))
# 替换为学术常用的 YlGnBu (黄绿蓝) 渐变色系
ax = sns.heatmap(B_smooth_df, cmap='YlGnBu', cbar_kws={'label': 'Smoothed Outbound Volume'}, 
                 linewidths=0.5, linecolor='white')

# 调整 Colorbar 字体与边距
cbar = ax.collections[0].colorbar
cbar.ax.set_ylabel('Smoothed Outbound Volume', rotation=270, labelpad=15, fontweight='bold')

for y in range(peak_mask.shape[0]):
    for x in range(peak_mask.shape[1]):
        if peak_mask.iloc[y, x]:
            ax.add_patch(plt.Rectangle((x, y), 1, 1, fill=False, edgecolor='#C8102E', lw=2.5))

plt.title('Spatio-Temporal Heatmap of Outbound Demand and Peak Boundaries', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.ylabel('Date', fontsize=12, fontweight='bold')
plt.yticks(rotation=0) # 日期标签水平放置以便阅读

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig2_Heatmap.png'), dpi=300, bbox_inches='tight')
plt.show()

# ================= Fig 3: Peak Frequency Distribution =================
peak_counts = peak_mask.sum(axis=0)
plt.figure(figsize=(10, 4.5))

# 高级配色方案：根据频数高度自动映射颜色 (Viridis 色系)
norm = plt.Normalize(peak_counts.min(), peak_counts.max())
colors = plt.cm.viridis(norm(peak_counts))

# 增加精细的黑色描边
bars = plt.bar(hours, peak_counts, color=colors, edgecolor='black', linewidth=1.2, width=0.65)

# 恢复学术标准的左侧脊线与 Y 轴，增加网格
plt.gca().spines['left'].set_visible(True)
plt.ylabel('Frequency (Days)', fontsize=12, fontweight='bold')
plt.ylim(0, max(peak_counts) * 1.25) # 顶部预留25%空间
plt.grid(axis='y', linestyle='--', alpha=0.5)

# 柱子上方数值标注
for bar in bars:
    yval = bar.get_height()
    if yval > 0:
        plt.text(bar.get_x() + bar.get_width()/2, yval + 0.15, int(yval), 
                 ha='center', va='bottom', fontsize=11, fontweight='bold')

plt.title('Frequency Distribution of Identified Peak Hours over the Week', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.xticks(hours)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig3_Peak_Frequency.png'), dpi=300, bbox_inches='tight')
plt.show()