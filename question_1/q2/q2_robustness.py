import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib.lines as mlines

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')
FIG_DIR = os.path.join(BASE_DIR, 'figures')

# ================= Configure Academic Aesthetics =================
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.spines.top'] = False
plt.rcParams['axes.spines.right'] = False
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'

# ================= 1. Data Loading & Preprocessing =================
df_stations = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))
df_records = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))

# Method 1: Total Volume (基础模型)
total_stats = df_records.groupby('站点编号')['借出量'].sum().reset_index()
total_stats.rename(columns={'借出量': 'Total_Volume'}, inplace=True)

# Method 2: Daily Top 5 / Bottom 5 Frequency (频次法)
# 方案文档要求同时统计 N^{top5}_s 和 N^{bottom5}_s
daily_stats = df_records.groupby(['日期', '站点编号'])['借出量'].sum().reset_index()
daily_stats['Daily_Rank'] = daily_stats.groupby('日期')['借出量'].rank(ascending=False, method='min')
num_stations = daily_stats['站点编号'].nunique()
# 进入每日 Top 5 的次数
top5_freq = daily_stats[daily_stats['Daily_Rank'] <= 5].groupby('站点编号').size().reset_index(name='Top5_Frequency')
# 进入每日 Bottom 5 的次数
bottom5_freq = daily_stats[daily_stats['Daily_Rank'] > num_stations - 5].groupby('站点编号').size().reset_index(name='Bottom5_Frequency')

# Method 3: Unit Capacity Intensity (强度法)
df_merged = total_stats.merge(df_stations[['站点编号', '总桩位数']], on='站点编号')
df_merged['Intensity'] = df_merged['Total_Volume'] / df_merged['总桩位数']

# 整合所有指标
df_final = df_merged.merge(top5_freq, on='站点编号', how='left')
df_final = df_final.merge(bottom5_freq, on='站点编号', how='left').fillna(0)
# 净频次: 正值=偏热, 负值=偏冷
df_final['Net_Frequency'] = df_final['Top5_Frequency'] - df_final['Bottom5_Frequency']

# ================= 2. Calculate Rankings =================
df_final['Rank_Volume'] = df_final['Total_Volume'].rank(ascending=False, method='min')
df_final['Rank_Frequency'] = df_final['Net_Frequency'].rank(ascending=False, method='min')
df_final['Rank_Intensity'] = df_final['Intensity'].rank(ascending=False, method='min')

# 提取基础模型的 Top 5 和 Bottom 5
top_5_stations = df_final.nsmallest(5, 'Rank_Volume')['站点编号'].tolist()
bottom_5_stations = df_final.nlargest(5, 'Rank_Volume')['站点编号'].tolist()

# ================= 3. Print Comparison Summary =================
df_display = df_final.merge(df_stations[['站点编号', '站点名称']], on='站点编号', how='left')

def get_top_bot(df, rank_col, n=5):
    top = df.nsmallest(n, rank_col)[['站点编号', '站点名称']].values.tolist()
    bot = df.nlargest(n, rank_col)[['站点编号', '站点名称']].values.tolist()
    return top, bot

print("\n" + "=" * 65)
print("灵敏度分析: 三种排名方法对比 (Robustness Check)")
print("=" * 65)
for method_name, rank_col in [('基础模型 (Total Volume)', 'Rank_Volume'),
                               ('频次法 (Net Daily Frequency)', 'Rank_Frequency'),
                               ('强度法 (Unit Capacity Intensity)', 'Rank_Intensity')]:
    top, bot = get_top_bot(df_display, rank_col)
    top_ids = {s[0] for s in top}
    bot_ids = {s[0] for s in bot}
    # 与基础模型比较
    base_top = set(top_5_stations)
    base_bot = set(bottom_5_stations)
    top_overlap = len(top_ids & base_top)
    bot_overlap = len(bot_ids & base_bot)
    print(f"\n【{method_name}】")
    print(f"  Top 5:    {', '.join(s[1] for s in top)}")
    print(f"  Bottom 5: {', '.join(s[1] for s in bot)}")
    if rank_col != 'Rank_Volume':
        print(f"  → 与基础模型重合: Top {top_overlap}/5, Bottom {bot_overlap}/5")

# 频次法详细: 打印 N^{top5} 和 N^{bottom5}
print("\n" + "-" * 55)
print("频次法详细: 各站点进入每日 Top5/Bottom5 的天数")
print("-" * 55)
for _, r in df_display.sort_values('Net_Frequency', ascending=False).iterrows():
    t5 = int(r['Top5_Frequency'])
    b5 = int(r['Bottom5_Frequency'])
    net = int(r['Net_Frequency'])
    marker = ' ★' if r['站点编号'] in top_5_stations else (' ▽' if r['站点编号'] in bottom_5_stations else '')
    print(f"  {r['站点名称']:16s}  Top5={t5}天  Bottom5={b5}天  净频次={net:+d}{marker}")

# ================= Station English Name Mapping =================
station_en = {
    'S001': 'NBU Main Gate', 'S002': 'NBU South Gate', 'S003': 'NBU Library',
    'S004': 'NBU Gymnasium', 'S005': 'UoN East Gate', 'S006': 'UoN West Gate',
    'S007': 'UoN Central Plaza', 'S008': 'UoN Dormitory', 'S009': 'Yinzhou Wanda',
    'S010': 'Yinzhou Gov.', 'S011': 'Yinzhou Sports Ctr.', 'S012': 'Tianyi Square',
    'S013': 'East New City Metro', 'S014': 'Tech Park A', 'S015': 'Tech Park B',
    'S016': 'Hi-Tech Biz Ctr.', 'S017': 'Ningbo Railway Stn.', 'S018': 'Ningbo South Stn.',
    'S019': 'Airport Rd.', 'S020': 'Zhenhai Ctr.', 'S021': 'Jiangbei Wanda',
    'S022': 'Beilun Port', 'S023': 'Yinzhou Park', 'S024': 'Panhuoqiao Metro',
    'S025': 'Century Orient Mall', 'S026': 'South Biz District', 'S027': 'Uni Town West',
    'S028': 'Uni Town East', 'S029': 'Meishan Dev. Zone', 'S030': 'Xiangshan Rd. Community',
}
df_display['EN_Name'] = df_display['站点编号'].map(station_en)

# ================= Fig 7: Dual-Panel Robustness Visualization =================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7),
                                gridspec_kw={'width_ratios': [1, 1.1]})

# -------- Panel (a): Diverging Bar Chart of Net Daily Frequency --------
df_bar = df_display.sort_values('Net_Frequency', ascending=True).copy()
bar_colors = []
for _, r in df_bar.iterrows():
    if r['站点编号'] in top_5_stations:
        bar_colors.append('#C8102E')
    elif r['站点编号'] in bottom_5_stations:
        bar_colors.append('#005293')
    else:
        bar_colors.append('#B0B0B0')

y_pos = np.arange(len(df_bar))
ax1.barh(y_pos, df_bar['Net_Frequency'], color=bar_colors, edgecolor='black', linewidth=0.6, height=0.7)
ax1.set_yticks(y_pos)
ax1.set_yticklabels(df_bar['站点编号'].map(station_en), fontsize=8.5)
ax1.axvline(x=0, color='black', linewidth=1.2)
ax1.set_xlabel('Net Daily Frequency ($N^{top5}_s - N^{bottom5}_s$, days)', fontsize=11, fontweight='bold')
ax1.set_title('(a) Daily Top5/Bottom5 Frequency Stability', fontsize=13, fontweight='bold', pad=12)
ax1.grid(axis='x', linestyle='--', alpha=0.3)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)

# 在柱子末端标注数值
for i, (_, r) in enumerate(df_bar.iterrows()):
    net = int(r['Net_Frequency'])
    if net >= 0:
        ax1.text(net + 0.15, i, f'+{net}', va='center', fontsize=7.5, fontweight='bold')
    else:
        ax1.text(net - 0.15, i, f'{net}', va='center', ha='right', fontsize=7.5, fontweight='bold')

# -------- Panel (b): Simplified Bump Chart (Top5 + Bottom5 only) --------
methods = ['Base:\nTotal Volume', 'Sens 1:\nNet Frequency', 'Sens 2:\nUnit Intensity']
ax2.invert_yaxis()

# 先画所有站点的淡灰色轨迹作为背景参考
for _, row in df_final.iterrows():
    station = row['站点编号']
    if station not in top_5_stations and station not in bottom_5_stations:
        ranks = [row['Rank_Volume'], row['Rank_Frequency'], row['Rank_Intensity']]
        ax2.plot(methods, ranks, marker='', color='#E0E0E0', alpha=0.4, linewidth=0.8, zorder=1)

# 再画 Top5 + Bottom5 的高亮轨迹
for _, row in df_final.iterrows():
    station = row['站点编号']
    ranks = [row['Rank_Volume'], row['Rank_Frequency'], row['Rank_Intensity']]
    name = station_en.get(station, station)

    if station in top_5_stations:
        line, = ax2.plot(methods, ranks, marker='o', color='#C8102E', alpha=1.0,
                         linewidth=2.5, markersize=7, zorder=5)
        ax2.annotate(name, xy=(2, ranks[2]), xytext=(5, 0),
                     textcoords='offset points', fontsize=7, color='#C8102E',
                     fontweight='bold', va='center')
    elif station in bottom_5_stations:
        line, = ax2.plot(methods, ranks, marker='o', color='#005293', alpha=1.0,
                         linewidth=2.5, markersize=7, zorder=5)
        ax2.annotate(name, xy=(2, ranks[2]), xytext=(5, 0),
                     textcoords='offset points', fontsize=7, color='#005293',
                     fontweight='bold', va='center')

ax2.set_yticks(np.arange(1, 31, 2))
ax2.set_ylabel('Station Rank (1 = Most Active)', fontsize=11, fontweight='bold', labelpad=8)
ax2.set_title('(b) Rank Trajectory of Extreme Stations', fontsize=13, fontweight='bold', pad=12)
ax2.grid(axis='y', linestyle='--', alpha=0.3)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)

# 图例
red_line = mlines.Line2D([], [], color='#C8102E', linewidth=2.5, marker='o', label='Top 5 (Base Model)')
blue_line = mlines.Line2D([], [], color='#005293', linewidth=2.5, marker='o', label='Bottom 5 (Base Model)')
ax2.legend(handles=[red_line, blue_line], loc='upper right', frameon=True,
           shadow=True, edgecolor='black', fontsize=9)

fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR, 'Fig7_Rank_Robustness.png'), dpi=300, bbox_inches='tight')
plt.show()