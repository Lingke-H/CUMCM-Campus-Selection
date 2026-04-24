import os
import pandas as pd
import numpy as np
import osmnx as ox
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')
FIG_DIR = os.path.join(BASE_DIR, 'figures')

# 屏蔽 OSMnx 的多余日志，开启缓存加速后续运行
ox.settings.log_console = False
ox.settings.use_cache = True

# ================= Configure Academic Aesthetics =================
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'

# ================= 1. Data Loading & Preprocessing (单车数据) =================
df_stations = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))
df_records = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))

# 计算整周总借出量
total_stats = df_records.groupby('站点编号')[['借出量', '归还量']].sum().reset_index()
df_stations = df_stations.merge(total_stats, on='站点编号')

# 找出 Top 5 和 Bottom 5 站点
df_stations = df_stations.sort_values(by='借出量', ascending=False)
top_5_stations = df_stations.head(5)['站点编号'].tolist()
bottom_5_stations = df_stations.tail(5)['站点编号'].tolist()

# ================= 2. 配置 OSMnx 参数 =================
# osmnx 2.x bbox 格式: (west, south, east, north)
bbox = (121.50, 29.78, 121.70, 29.94)

# 定义四大功能区的 OSM 检索标签 (Tags)
tags_edu = {'amenity': ['university', 'college', 'school', 'library']}
tags_com = {'landuse': ['commercial', 'retail'], 'shop': ['mall', 'department_store']}
tags_res = {'landuse': 'residential', 'building': ['residential', 'apartments']}
tags_pub = {'leisure': ['park', 'pitch'], 'landuse': 'recreation_ground'}

# 定义中度柔和马卡龙配色
colors = {
    'Educational': '#A9C2F0',          # 温和的知性蓝
    'Commercial / Transit': '#F0B9B6', # 温和的珊瑚粉
    'Residential': '#B5D8BE',          # 温和的豆沙绿
    'Recreational / Public': '#D6D6D6' # 温和的中性灰
}

# ================= 3. 爬取真实的地理区块多边形 =================
print("正在从 OpenStreetMap 下载数据，可能需要1-2分钟，请稍候...")
try:
    gdf_edu = ox.features_from_bbox(bbox=bbox, tags=tags_edu)
    print(f"  Educational: {len(gdf_edu)} features")
except Exception: gdf_edu = None

try:
    gdf_com = ox.features_from_bbox(bbox=bbox, tags=tags_com)
    print(f"  Commercial: {len(gdf_com)} features")
except Exception: gdf_com = None

try:
    gdf_res = ox.features_from_bbox(bbox=bbox, tags=tags_res)
    print(f"  Residential: {len(gdf_res)} features")
except Exception: gdf_res = None

try:
    gdf_pub = ox.features_from_bbox(bbox=bbox, tags=tags_pub)
    print(f"  Recreational: {len(gdf_pub)} features")
except Exception: gdf_pub = None

# ================= 4. 绘制真实城市功能区块图与气泡叠加 =================
fig, ax = plt.subplots(figsize=(11, 8.5), facecolor='white')

# 1) 绘制底层不同功能区的真实多边形
if gdf_edu is not None and not gdf_edu.empty:
    gdf_edu.plot(ax=ax, color=colors['Educational'], edgecolor='none', alpha=0.85, zorder=1)
if gdf_com is not None and not gdf_com.empty:
    gdf_com.plot(ax=ax, color=colors['Commercial / Transit'], edgecolor='none', alpha=0.85, zorder=1)
if gdf_res is not None and not gdf_res.empty:
    gdf_res.plot(ax=ax, color=colors['Residential'], edgecolor='none', alpha=0.85, zorder=1)
if gdf_pub is not None and not gdf_pub.empty:
    gdf_pub.plot(ax=ax, color=colors['Recreational / Public'], edgecolor='none', alpha=0.85, zorder=1)

# 2) 绘制表层散点气泡 (你的红蓝灰配色方案)
for _, row in df_stations.iterrows():
    lon, lat, vol = row['经度'], row['纬度'], row['借出量']
    size = vol / 45  # 气泡缩放比例
    
    if row['站点编号'] in top_5_stations:
        ax.scatter(lon, lat, s=size, color='#C8102E', edgecolor='black', linewidth=1.2, alpha=0.9, zorder=4)
    elif row['站点编号'] in bottom_5_stations:
        ax.scatter(lon, lat, s=size, color='#005293', edgecolor='black', linewidth=1.2, alpha=0.9, zorder=4)
    else:
        ax.scatter(lon, lat, s=size, color='#B0B0B0', edgecolor='gray', linewidth=1, alpha=0.7, zorder=3)

# 3) 设置地图样式
ax.set_facecolor('#F9F9F9') # 给背景加一点极其微弱的浅灰，衬托出纯白地图的边界感
plt.title('Actual Urban Functional Zones (OSM) & Station Outbound Volume', fontsize=15, fontweight='bold', pad=15)
plt.xlabel('Longitude', fontsize=12, fontweight='bold')
plt.ylabel('Latitude', fontsize=12, fontweight='bold')
plt.xlim(121.50, 121.70)
plt.ylim(29.78, 29.94)
plt.grid(True, linestyle='--', alpha=0.4, zorder=0)

# ================= 5. 设置顶级学术双重图例 =================
# 图例 1：OSM 真实地块 (放在左上角)
bg_patches = [mpatches.Patch(facecolor=colors[k], edgecolor='none', label=k, alpha=0.85) for k in colors]
leg1 = ax.legend(handles=bg_patches, title='True Land Use (OpenStreetMap)', loc='upper left', frameon=True, shadow=True, edgecolor='black', fontsize=10)
leg1.get_title().set_fontweight('bold')
ax.add_artist(leg1)

# 图例 2：气泡体积 (放在右下角)
bubble_lines = [
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#C8102E', markersize=11, markeredgecolor='black', label='Top 5 Active Stations'),
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#005293', markersize=11, markeredgecolor='black', label='Bottom 5 Inactive Stations'),
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#B0B0B0', markersize=8, markeredgecolor='gray', label='Regular Stations')
]
leg2 = ax.legend(handles=bubble_lines, title='Station Outbound Volume', loc='lower right', frameon=True, shadow=True, edgecolor='black', fontsize=10)
leg2.get_title().set_fontweight('bold')

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig_Macro_OSM_Landuse_Overlay.png'), dpi=300, bbox_inches='tight')
print("✅ 宏观真实地图与气泡叠加生成完毕！文件保存为: Fig_Macro_OSM_Landuse_Overlay.png")
plt.show()