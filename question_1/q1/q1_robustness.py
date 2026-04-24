import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap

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
df = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))
B_total_series = df.groupby(['日期', '小时(0-23)'])['借出量'].sum().reset_index()
B_total_1d = B_total_series['借出量'].copy()
days = B_total_series['日期'].unique()
hours = np.arange(24)

# ================= 2. Core Function for Dynamic Smoothing & Masking =================
def get_peak_mask(series, window):
    if window == 1:
        smoothed = series.copy()
    else:
        smoothed = series.rolling(window=window, center=True).mean()
        # 边界处理：保留原始数据
        half_win = window // 2
        smoothed.iloc[:half_win] = series.iloc[:half_win]
        smoothed.iloc[-half_win:] = series.iloc[-half_win:]
        
    df_smooth = pd.DataFrame(smoothed.values.reshape(len(days), 24), index=days, columns=hours)
    
    mu = df_smooth.values.mean()
    Q80 = df_smooth.apply(lambda x: np.percentile(x, 80), axis=1)
    
    mask = pd.DataFrame(False, index=df_smooth.index, columns=df_smooth.columns)
    for date in df_smooth.index:
        mask.loc[date] = df_smooth.loc[date] >= max(Q80[date], mu)
    return mask

# ================= 3. Compute Masks for Sensitivity Analysis =================
mask_raw = get_peak_mask(B_total_1d, 1)   # 无平滑
mask_base = get_peak_mask(B_total_1d, 3)  # 基础模型: 3小时平滑
mask_sens = get_peak_mask(B_total_1d, 5)  # 对比模型: 5小时平滑

# 构建差异矩阵: 0=Neither, 1=Base Only (3-hr), 2=Sens Only (5-hr), 3=Overlap (Both)
diff_matrix = np.zeros_like(mask_base, dtype=int)
diff_matrix[mask_base & ~mask_sens] = 1
diff_matrix[~mask_base & mask_sens] = 2
diff_matrix[mask_base & mask_sens] = 3

diff_df = pd.DataFrame(diff_matrix, index=days, columns=hours)

# ================= Fig 4: Robustness Difference Heatmap =================
plt.figure(figsize=(12, 5.5))

# 自定义离散学术配色方案
# 0: White (Non-peak), 1: Gold (3-hr only), 2: Light Blue (5-hr only), 3: Deep Blue (Both)
colors = ['#FFFFFF', '#F2A900', '#56B4E9', '#005293']
cmap_custom = ListedColormap(colors)

ax = sns.heatmap(diff_df, cmap=cmap_custom, cbar=False,
                 linewidths=0.5, linecolor='lightgray')

# 添加精细的网格与边框
ax.axhline(y=0, color='k',linewidth=2)
ax.axhline(y=diff_df.shape[0], color='k',linewidth=2)
ax.axvline(x=0, color='k',linewidth=2)
ax.axvline(x=diff_df.shape[1], color='k',linewidth=2)

plt.title('Robustness Check: Peak Identification Consistency Across Smoothing Windows', 
          fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.ylabel('Date', fontsize=12, fontweight='bold')
plt.yticks(rotation=0)

# 创建高级立体图例
legend_patches = [
    mpatches.Patch(facecolor='#005293', edgecolor='black', linewidth=1, label='Consistent Peaks (Both)'),
    mpatches.Patch(facecolor='#F2A900', edgecolor='black', linewidth=1, label='Identified by 3-hr MA Only'),
    mpatches.Patch(facecolor='#56B4E9', edgecolor='black', linewidth=1, label='Identified by 5-hr MA Only')
]
plt.legend(handles=legend_patches, loc='upper center', bbox_to_anchor=(0.5, -0.15),
           ncol=3, frameon=True, shadow=True, edgecolor='black', fontsize=11)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig4_Robustness.png'), dpi=300, bbox_inches='tight')
plt.show()