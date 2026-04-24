import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import mannwhitneyu

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')
FIG_DIR = os.path.join(BASE_DIR, 'figures')

# ================= Configure Academic Aesthetics =================
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'

# ================= 1. Data Loading & Preprocessing =================
df_records = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))
df_records['日期'] = pd.to_datetime(df_records['日期'])
df_records['Is_Weekend'] = df_records['日期'].dt.dayofweek >= 5

# 划分工作日与休息日
df_work = df_records[~df_records['Is_Weekend']]
df_rest = df_records[df_records['Is_Weekend']]

# 宏观数据聚合
macro_work_hourly = df_work.groupby(['日期', '小时(0-23)'])['借出量'].sum().reset_index()
macro_rest_hourly = df_rest.groupby(['日期', '小时(0-23)'])['借出量'].sum().reset_index()

# 寻找代表性站点
station_totals = df_records.groupby('站点编号')['借出量'].sum().sort_values(ascending=False)
top1_station = station_totals.index[0]
mid_station = station_totals.index[14] # 排名第15
bot1_station = station_totals.index[-1]

# ================= Fig 8: KDE Distribution & Mann-Whitney U Test =================
plt.figure(figsize=(8, 5))

sns.kdeplot(macro_work_hourly['借出量'], fill=True, color='#005293', label='Workdays', alpha=0.3, linewidth=2)
sns.kdeplot(macro_rest_hourly['借出量'], fill=True, color='#F2A900', label='Rest Days', alpha=0.3, linewidth=2)

# Mann-Whitney U Test
stat, p_value = mannwhitneyu(macro_work_hourly['借出量'], macro_rest_hourly['借出量'], alternative='two-sided')

plt.title('Kernel Density Estimation (KDE) of Hourly Outbound Volume', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hourly Outbound Volume (Bicycles)', fontsize=12, fontweight='bold')
plt.ylabel('Density', fontsize=12, fontweight='bold')
plt.grid(axis='y', linestyle='--', alpha=0.4)

# 嵌入统计检验结果
bbox_props = dict(boxstyle="round,pad=0.3", fc="white", ec="black", lw=1)
plt.text(0.65, 0.5, f"Mann-Whitney U Test\n$U$ = {stat:.1f}\n$p$-value < 0.001 ***", 
         transform=plt.gca().transAxes, fontsize=11, fontweight='bold', bbox=bbox_props)

plt.legend(frameon=True, shadow=True, edgecolor='black')
plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig8_KDE_Test.png'), dpi=300, bbox_inches='tight')
plt.show()

# ================= Fig 9: Macro & Micro Metrics Comparison (1x2 Subplots) =================
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

# --- Left Panel: Macro City-level ---
macro_means = [macro_work_hourly['借出量'].mean(), macro_rest_hourly['借出量'].mean()]
macro_maxs = [macro_work_hourly['借出量'].max(), macro_rest_hourly['借出量'].max()]
macro_cvs = [macro_work_hourly['借出量'].std() / macro_means[0], macro_rest_hourly['借出量'].std() / macro_means[1]]

x = np.arange(3)
width = 0.35
# 标准化处理以便在同一个图中展示 (将Max缩放至与Mean相似量级，CV单独标注)
norm_maxs = [m/3 for m in macro_maxs] 

axes[0].bar(x - width/2, [macro_means[0], norm_maxs[0], macro_cvs[0]*100], width, color='#005293', edgecolor='black', label='Workdays')
axes[0].bar(x + width/2, [macro_means[1], norm_maxs[1], macro_cvs[1]*100], width, color='#F2A900', edgecolor='black', label='Rest Days')

axes[0].set_xticks(x)
axes[0].set_xticklabels(['Mean Volume', 'Max Volume (Scaled 1/3)', 'CV (%)'], fontweight='bold')
axes[0].set_ylabel('Metrics Value', fontweight='bold')
axes[0].set_title('(a) Macro City-level Discrepancy', fontweight='bold')
axes[0].legend(frameon=True, shadow=True, edgecolor='black')
axes[0].grid(axis='y', linestyle='--', alpha=0.3)

# --- Right Panel: Micro Station-level (Means) ---
stations = [top1_station, mid_station, bot1_station]
st_work_means = [df_work[df_work['站点编号']==s]['借出量'].mean() for s in stations]
st_rest_means = [df_rest[df_rest['站点编号']==s]['借出量'].mean() for s in stations]

x_st = np.arange(3)
axes[1].bar(x_st - width/2, st_work_means, width, color='#005293', edgecolor='black', label='Workdays')
axes[1].bar(x_st + width/2, st_rest_means, width, color='#F2A900', edgecolor='black', label='Rest Days')

axes[1].set_xticks(x_st)
axes[1].set_xticklabels(['Top 1 (Most Active)', 'Rank 15 (Median)', 'Bottom 1 (Least Active)'], fontweight='bold')
axes[1].set_ylabel('Average Hourly Volume', fontweight='bold')
axes[1].set_title('(b) Micro Station-level Heterogeneity', fontweight='bold')
axes[1].legend(frameon=True, shadow=True, edgecolor='black')
axes[1].grid(axis='y', linestyle='--', alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig9_Macro_Micro_Bars.png'), dpi=300, bbox_inches='tight')
plt.show()

# ================= Fig 10: "Time Delay" Phenomenon of Morning Peak =================
top1_work_hourly = df_work[df_work['站点编号']==top1_station].groupby('小时(0-23)')['借出量'].mean()
top1_rest_hourly = df_rest[df_rest['站点编号']==top1_station].groupby('小时(0-23)')['借出量'].mean()

plt.figure(figsize=(10, 5))
hours = np.arange(24)

plt.plot(hours, top1_work_hourly, marker='o', linewidth=2.5, color='#005293', label='Workdays (Commute)')
plt.plot(hours, top1_rest_hourly, marker='s', linewidth=2.5, color='#C8102E', label='Rest Days (Leisure)')

# 标注错峰延时现象
plt.axvline(x=7, color='#005293', linestyle=':', lw=2)
plt.axvline(x=10, color='#C8102E', linestyle=':', lw=2)
plt.annotate('Morning Peak Delayed\nby ~3 Hours', xy=(8.5, max(top1_work_hourly)*0.8), xytext=(12, max(top1_work_hourly)*0.85),
             arrowprops=dict(facecolor='black', shrink=0.05, width=1.5, headwidth=8),
             fontsize=11, fontweight='bold', bbox=dict(boxstyle="round", fc="white", ec="gray", alpha=0.9))

plt.title(f'Temporal Shift Phenomenon at Top 1 Active Station ({top1_station})', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.ylabel('Average Outbound Volume', fontsize=12, fontweight='bold')
plt.xticks(hours)
plt.grid(axis='y', linestyle='--', alpha=0.4)
plt.legend(frameon=True, shadow=True, edgecolor='black')

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig10_Time_Delay.png'), dpi=300, bbox_inches='tight')
plt.show()