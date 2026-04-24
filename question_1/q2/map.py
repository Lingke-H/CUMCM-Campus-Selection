import os
import osmnx as ox
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
FIG_DIR = os.path.join(BASE_DIR, 'figures')

# ================= 1. 配置参数 =================
# osmnx 2.x bbox 格式: (west, south, east, north)
bbox = (121.50, 29.78, 121.70, 29.94)

# 定义四大功能区的 OSM 检索标签 (Tags)
tags_edu = {'amenity': ['university', 'college', 'school', 'library']}
tags_com = {'landuse': ['commercial', 'retail'], 'shop': ['mall', 'department_store']}
tags_res = {'landuse': 'residential', 'building': ['residential', 'apartments']}
tags_pub = {'leisure': ['park', 'pitch'], 'landuse': 'recreation_ground'}

# 定义马卡龙配色
colors = {
    'Educational': '#E8F0FE',          # 极淡的知性蓝
    'Commercial / Transit': '#FCE8E6', # 极淡的活力粉
    'Residential': '#E6F4EA',          # 极淡的宜居绿
    'Recreational / Public': '#F3F2F1' # 极淡的灰色
}

# ================= 2. 爬取真实的地理区块多边形 =================
print("正在从 OpenStreetMap 下载数据，可能需要1-2分钟，请稍候...")
try:
    gdf_edu = ox.features_from_bbox(bbox=bbox, tags=tags_edu)
    print(f"  Educational: {len(gdf_edu)} features")
except Exception as e:
    print(f"  Educational 下载失败: {e}")
    gdf_edu = None

try:
    gdf_com = ox.features_from_bbox(bbox=bbox, tags=tags_com)
    print(f"  Commercial: {len(gdf_com)} features")
except Exception as e:
    print(f"  Commercial 下载失败: {e}")
    gdf_com = None

try:
    gdf_res = ox.features_from_bbox(bbox=bbox, tags=tags_res)
    print(f"  Residential: {len(gdf_res)} features")
except Exception as e:
    print(f"  Residential 下载失败: {e}")
    gdf_res = None

try:
    gdf_pub = ox.features_from_bbox(bbox=bbox, tags=tags_pub)
    print(f"  Recreational: {len(gdf_pub)} features")
except Exception as e:
    print(f"  Recreational 下载失败: {e}")
    gdf_pub = None

# ================= 3. 绘制真实城市功能区块图 =================
fig, ax = plt.subplots(figsize=(11, 8.5), facecolor='white')

# 绘制不同功能区的真实多边形
if gdf_edu is not None and not gdf_edu.empty:
    gdf_edu.plot(ax=ax, color=colors['Educational'], edgecolor='none', alpha=0.9)
if gdf_com is not None and not gdf_com.empty:
    gdf_com.plot(ax=ax, color=colors['Commercial / Transit'], edgecolor='none', alpha=0.9)
if gdf_res is not None and not gdf_res.empty:
    gdf_res.plot(ax=ax, color=colors['Residential'], edgecolor='none', alpha=0.9)
if gdf_pub is not None and not gdf_pub.empty:
    gdf_pub.plot(ax=ax, color=colors['Recreational / Public'], edgecolor='none', alpha=0.9)

# (这里你可以继续加上你之前画 30个站点气泡散点图的代码)
# ax.scatter(lon, lat, ...)

# 设置地图样式
ax.set_facecolor('#FFFFFF') # 背景纯白
plt.title('Actual Urban Functional Zones Extracted from OpenStreetMap', fontsize=15, fontweight='bold')
plt.xlabel('Longitude')
plt.ylabel('Latitude')
plt.xlim(121.50, 121.70)
plt.ylim(29.78, 29.94)

# 添加图例
bg_patches = [mpatches.Patch(facecolor=colors[k], label=k, alpha=0.9) for k in colors]
ax.legend(handles=bg_patches, title='True Land Use (OSM)', loc='upper left', frameon=True)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig_Macro_OSM_Landuse.png'), dpi=300)
print("✅ 宏观真实地图生成完毕！")
plt.show()