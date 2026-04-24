import os
import re
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines
from matplotlib.colors import ListedColormap
from scipy.spatial import Voronoi
from shapely.geometry import MultiPoint, MultiPolygon, Point, Polygon as ShapelyPolygon, box as shapely_box
from shapely.ops import voronoi_diagram
from math import radians, sin, cos, sqrt, atan2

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
df_stations = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))
df_records = pd.read_csv(os.path.join(DATA_DIR, '附件2_每小时借还记录.csv'))

total_stats = df_records.groupby('站点编号')[['借出量', '归还量']].sum().reset_index()
df_stations = df_stations.merge(total_stats, on='站点编号')

df_stations = df_stations.sort_values(by='借出量', ascending=False)
top_5_stations = df_stations.head(5)['站点编号'].tolist()
bottom_5_stations = df_stations.tail(5)['站点编号'].tolist()

# ================= 1.5 Export B_total_s for Q3 =================
B_total_s = total_stats[['站点编号', '借出量']].copy()
B_total_s.columns = ['站点编号', 'B_total_s']
B_total_s.to_csv(os.path.join(DATA_DIR, 'B_total_s.csv'), index=False, encoding='utf-8-sig')
print("已导出 B_total_s.csv 供第三问使用")

# ================= 1.6 Peak Intensity Analysis (时间特征: 峰值强度) =================
# 复用 Q1 方法: 3小时中心移动平均 + 双重阈值 (Q80 + 全局均值)
hourly_total = df_records.groupby(['日期', '小时(0-23)'])['借出量'].sum().reset_index()
hourly_pivot = hourly_total.pivot(index='日期', columns='小时(0-23)', values='借出量').sort_index()

# 展平为时间序列并做3小时中心移动平均
dates_sorted = hourly_pivot.index.tolist()
hours_sorted = sorted(hourly_pivot.columns.tolist())
ts_values = []
for d in dates_sorted:
    for h in hours_sorted:
        ts_values.append(hourly_pivot.loc[d, h])
ts = pd.Series(ts_values)
ts_smooth = ts.rolling(3, center=True, min_periods=1).mean()

B_smooth = hourly_pivot.astype(float).copy()
idx = 0
for d in dates_sorted:
    for h in hours_sorted:
        B_smooth.loc[d, h] = ts_smooth.iloc[idx]
        idx += 1

# 双重阈值判定高峰小时
mu_B = B_smooth.values.mean()
peak_records = []
for date in B_smooth.index:
    Q80 = B_smooth.loc[date].quantile(0.8)
    threshold = max(Q80, mu_B)
    for h in B_smooth.columns:
        if B_smooth.loc[date, h] >= threshold:
            peak_records.append({'日期': date, '小时(0-23)': h})

df_peak_flag = pd.DataFrame(peak_records)
df_peak_flag['is_peak'] = True
df_records = df_records.merge(df_peak_flag, on=['日期', '小时(0-23)'], how='left')
df_records['is_peak'] = df_records['is_peak'].fillna(False).astype(bool)

# 计算 Top5 / Bottom5 峰值与非峰值平均借出量
top5_data = df_records[df_records['站点编号'].isin(top_5_stations)]
bot5_data = df_records[df_records['站点编号'].isin(bottom_5_stations)]

top5_peak_avg = top5_data[top5_data['is_peak']]['借出量'].mean()
top5_nonpeak_avg = top5_data[~top5_data['is_peak']]['借出量'].mean()
bot5_peak_avg = bot5_data[bot5_data['is_peak']]['借出量'].mean()
bot5_nonpeak_avg = bot5_data[~bot5_data['is_peak']]['借出量'].mean()

print("\n" + "=" * 55)
print("峰值强度分析 (Peak Intensity Analysis)")
print("=" * 55)
print(f"Top5    峰值平均借出量: {top5_peak_avg:.2f}")
print(f"Top5  非峰值平均借出量: {top5_nonpeak_avg:.2f}")
print(f"Bottom5 峰值平均借出量: {bot5_peak_avg:.2f}")
print(f"Bottom5 非峰值平均借出量: {bot5_nonpeak_avg:.2f}")

rel_peak = top5_peak_avg / bot5_peak_avg
rel_nonpeak = top5_nonpeak_avg / bot5_nonpeak_avg
print(f"\n相对峰值强度 Top5/Bottom5 (峰值):   {rel_peak:.2f}")
print(f"相对峰值强度 Top5/Bottom5 (非峰值): {rel_nonpeak:.2f}")
print(f"  → 差异主要体现在 {'峰值' if rel_peak > rel_nonpeak else '非峰值'} 时段")

abs_top5 = top5_peak_avg / top5_nonpeak_avg
abs_bot5 = bot5_peak_avg / bot5_nonpeak_avg
print(f"\n绝对峰值强度 Top5 (峰值/非峰值):    {abs_top5:.2f}")
print(f"绝对峰值强度 Bottom5 (峰值/非峰值):  {abs_bot5:.2f}")
print(f"  → {'Top5' if abs_top5 > abs_bot5 else 'Bottom5'} 站点的峰值特征更明显")

# ================= 1.7 Local Station Density (空间特征: 定量角度) =================
def haversine_km(lon1, lat1, lon2, lat2):
    R = 6371
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

coords = df_stations[['站点编号', '经度', '纬度']].values
densities = []
for i in range(len(coords)):
    count = sum(1 for j in range(len(coords)) if i != j and
                haversine_km(coords[i][1], coords[i][2], coords[j][1], coords[j][2]) <= 1.0)
    densities.append(count)
df_stations['1km内站点数'] = densities

print("\n" + "=" * 55)
print("局部站点密度 (1km Radius Station Density)")
print("=" * 55)
print("Top5 站点:")
for _, r in df_stations[df_stations['站点编号'].isin(top_5_stations)].iterrows():
    print(f"  {r['站点名称']}: {r['1km内站点数']} 个邻近站点")
print("Bottom5 站点:")
for _, r in df_stations[df_stations['站点编号'].isin(bottom_5_stations)].iterrows():
    print(f"  {r['站点名称']}: {r['1km内站点数']} 个邻近站点")

top5_avg_d = df_stations[df_stations['站点编号'].isin(top_5_stations)]['1km内站点数'].mean()
bot5_avg_d = df_stations[df_stations['站点编号'].isin(bottom_5_stations)]['1km内站点数'].mean()
print(f"Top5 平均密度: {top5_avg_d:.1f}, Bottom5 平均密度: {bot5_avg_d:.1f}")

# ================= 1.8 Micro POI Info (空间特征: 定性微观角度) =================
poi_path = os.path.join(DATA_DIR, '附件1_带500m内微观POI信息_OSM.csv')
if not os.path.exists(poi_path):
    poi_path = os.path.join(DATA_DIR, '附件1_站点基础信息_含功能区.csv')
if os.path.exists(poi_path):
    df_poi = pd.read_csv(poi_path)
    poi_col = [c for c in df_poi.columns if '设施' in c or '核心' in c or 'POI' in c]
    if poi_col:
        poi_col = poi_col[0]
        print("\n" + "=" * 55)
        print("微观POI信息 (Micro POI within 500m)")
        print("=" * 55)
        print("Top5 站点周边设施:")
        for sid in top_5_stations:
            rows = df_poi[df_poi['站点编号'] == sid]
            if not rows.empty:
                print(f"  {rows.iloc[0]['站点名称']}: {rows.iloc[0][poi_col]}")
        print("Bottom5 站点周边设施:")
        for sid in bottom_5_stations:
            rows = df_poi[df_poi['站点编号'] == sid]
            if not rows.empty:
                print(f"  {rows.iloc[0]['站点名称']}: {rows.iloc[0][poi_col]}")
else:
    print("\n[提示] 未找到微观POI信息文件，跳过该部分")

# ================= 2. POI-based Station Classification (节点确权) =================
# 读取高德 API 真实 POI 数据
poi_gaode_path = os.path.join(DATA_DIR, '附件1_含500m内微观POI信息_高德.csv')
if not os.path.exists(poi_gaode_path):
    poi_gaode_path = os.path.join(DATA_DIR, '附件1_带高德微观POI信息.csv')
if os.path.exists(poi_gaode_path):
    df_gaode = pd.read_csv(poi_gaode_path)
    poi_col = [c for c in df_gaode.columns if '高德' in c or '设施' in c or 'POI' in c][0]
    df_stations = df_stations.merge(df_gaode[['站点编号', poi_col]], on='站点编号', how='left')
else:
    poi_col = None
    print("[警告] 未找到高德POI文件，将回退到站名关键词分类")

def classify_by_poi(row):
    """基于高德真实 POI 数据对站点进行功能区确权（语义加权 + 括号降权）"""
    text = str(row.get(poi_col, '')) if poi_col else ''
    if pd.isna(text) or text in ('', 'nan', '无显著核心设施'):
        text = row['站点名称']  # fallback

    # 分离括号外（主体名称）和括号内（分支/地址描述）
    paren_text = ' '.join(re.findall(r'\(([^)]*)\)', text))   # 括号内容
    main_text = re.sub(r'\([^)]*\)', '', text)                 # 括号外内容

    # 语义加权: (关键词, 权重)
    # 大型地标设施单次命中即可确权，小型日常设施需要累加
    edu_w = [('大学', 5), ('学院', 5), ('高校', 5),
             ('图书馆', 3), ('学校', 3), ('教育', 3), ('研究院', 3), ('科研', 3),
             ('校区', 2), ('教学', 1)]
    com_w = [('万达广场', 5), ('银泰', 5), ('天一广场', 5), ('国际购物中心', 5),
             ('火车站', 4), ('商场', 3), ('商城', 3), ('百货', 3),
             ('地铁站', 2), ('屈臣氏', 2), ('购物', 2),
             ('商业', 1)]
    res_w = [('小区', 3), ('社区', 3), ('公寓', 3), ('家园', 3), ('新村', 3),
             ('超市', 1), ('生鲜', 1), ('便利店', 1), ('华联', 1),
             ('三江购物', 1), ('世纪华联', 1), ('好又多', 1)]
    pub_w = [('公园', 4), ('体育馆', 3), ('体育中心', 3),
             ('文化广场', 3), ('博物', 3), ('湿地', 3),
             ('休闲', 1), ('绿地', 1)]

    # 主体名称全权计分; 括号内容仅计 20% 权重
    def weighted_score(kw_list, main, paren):
        s = sum(w for kw, w in kw_list if kw in main)
        s += sum(w * 0.2 for kw, w in kw_list if kw in paren and kw not in main)
        return s

    scores = [
        weighted_score(edu_w, main_text, paren_text),
        weighted_score(com_w, main_text, paren_text),
        weighted_score(res_w, main_text, paren_text),
        weighted_score(pub_w, main_text, paren_text),
    ]
    if max(scores) == 0:
        # 回退到站名关键词
        name = row['站点名称']
        if any(k in name for k in ['大学', '学院', '图书', '宿舍', '高教']):
            return 0
        elif any(k in name for k in ['广场', '万达', '地铁', '商业', '火车站', '商城']):
            return 1
        elif any(k in name for k in ['小区', '公寓', '新村', '社区']):
            return 2
        return 3
    return scores.index(max(scores))

df_stations['Zone_ID'] = df_stations.apply(classify_by_poi, axis=1)

# 输出确权结果
zone_labels = ['Educational', 'Commercial / Transit', 'Residential', 'Recreational / Public']
print("\n" + "=" * 55)
print("站点功能区确权结果 (POI-based Classification)")
print("=" * 55)
for _, r in df_stations.iterrows():
    print(f"  {r['站点名称']}: {zone_labels[r['Zone_ID']]}")

# 定义马卡龙配色
macaron_colors = ['#A9C2F0', '#F0B9B6', '#B5D8BE', '#D6D6D6']

# ================= 3. Voronoi Tessellation (辐射分割) =================
lon_min, lon_max = 121.50, 121.70
lat_min, lat_max = 29.78, 29.95

points = df_stations[['经度', '纬度']].values
mp = MultiPoint(points.tolist())
bbox_poly = shapely_box(lon_min, lat_min, lon_max, lat_max)
regions = voronoi_diagram(mp, envelope=bbox_poly)

# 将每个 Voronoi 多边形匹配回其生成站点
voronoi_mapping = []
for geom in regions.geoms:
    for idx_row, row in df_stations.iterrows():
        if geom.contains(Point(row['经度'], row['纬度'])):
            voronoi_mapping.append((geom, row['Zone_ID'], row['站点编号']))
            break

# ================= 4. Plotting =================
plt.figure(figsize=(11, 8.5))
ax = plt.gca()

# 绘制 Voronoi 多边形底图 (安全处理 MultiPolygon)
for geom, zone_id, _ in voronoi_mapping:
    clipped = geom.intersection(bbox_poly)
    if clipped.is_empty:
        continue
    polys = list(clipped.geoms) if isinstance(clipped, MultiPolygon) else [clipped]
    for poly in polys:
        if not isinstance(poly, ShapelyPolygon):
            continue
        x, y = poly.exterior.xy
        ax.fill(x, y, color=macaron_colors[zone_id], alpha=0.85, zorder=1)
        ax.plot(x, y, color='white', linewidth=2, zorder=2)

# 绘制散点气泡
for _, row in df_stations.iterrows():
    lon, lat, vol = row['经度'], row['纬度'], row['借出量']
    size = vol / 45  
    
    if row['站点编号'] in top_5_stations:
        ax.scatter(lon, lat, s=size, color='#C8102E', edgecolor='black', linewidth=1.2, alpha=0.9, zorder=4)
    elif row['站点编号'] in bottom_5_stations:
        ax.scatter(lon, lat, s=size, color='#005293', edgecolor='black', linewidth=1.2, alpha=0.9, zorder=4)
    else:
        ax.scatter(lon, lat, s=size, color='#B0B0B0', edgecolor='gray', linewidth=1, alpha=0.7, zorder=3)

plt.title('Voronoi Catchment Areas with POI-based Functional Zones', fontsize=15, pad=15, fontweight='bold')
plt.xlabel('Longitude', fontsize=12, fontweight='bold')
plt.ylabel('Latitude', fontsize=12, fontweight='bold')
plt.xlim(lon_min, lon_max)
plt.ylim(lat_min, lat_max)
plt.grid(True, linestyle='--', alpha=0.3, zorder=0)

# 双重图例设置
bg_patches = [mpatches.Patch(facecolor=macaron_colors[i], edgecolor='white', linewidth=1.5, label=zone_labels[i], alpha=0.85) for i in range(4)]
leg1 = ax.legend(handles=bg_patches, title=r'Functional Zones (Voronoi + POI)',
                 loc='upper left', fontsize=10, frameon=True, shadow=True, edgecolor='black')
leg1.get_title().set_fontweight('bold')
ax.add_artist(leg1)

bubble_lines = [
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#C8102E', markersize=11, markeredgecolor='black', label='Top 5 Active Stations'),
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#005293', markersize=11, markeredgecolor='black', label='Bottom 5 Inactive Stations'),
    mlines.Line2D([], [], color='white', marker='o', markerfacecolor='#B0B0B0', markersize=8, markeredgecolor='gray', label='Regular Stations')
]
leg2 = ax.legend(handles=bubble_lines, title=r'Station Outbound Volume', 
                 loc='lower right', fontsize=10, frameon=True, shadow=True, edgecolor='black')
leg2.get_title().set_fontweight('bold')

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, 'Fig5_Voronoi_Zones.png'), dpi=300, bbox_inches='tight')
plt.show()

# ================= Fig 6: Tidal Asymmetry of Top 5 Stations (Time Feature) 保留原样 =================
# 这里完美复用了上方的 top_5_stations 变量
df_top5 = df_records[df_records['站点编号'].isin(top_5_stations)]
hourly_avg_top5 = df_top5.groupby('小时(0-23)')[['借出量', '归还量']].mean().reset_index()

plt.figure(figsize=(10, 5))
hours = hourly_avg_top5['小时(0-23)']

plt.plot(hours, hourly_avg_top5['借出量'], color='#C8102E', linewidth=2.5, marker='o', label='Avg Outbound (Top 5)')
plt.plot(hours, hourly_avg_top5['归还量'], color='#005293', linewidth=2.5, marker='s', label='Avg Inbound (Top 5)')

# 阴影标注明显的错位区间
plt.axvspan(7, 9, color='#C8102E', alpha=0.1, label='Morning Deficit Gap')
plt.axvspan(17, 19, color='#005293', alpha=0.1, label='Evening Surplus Gap')

plt.title('Tidal Asymmetry in Top 5 Active Stations (Temporal Feature)', fontsize=14, pad=15, fontweight='bold')
plt.xlabel('Hour of Day', fontsize=12, fontweight='bold')
plt.ylabel('Average Volume (Bicycles)', fontsize=12, fontweight='bold')
plt.xticks(hours)
plt.grid(axis='y', linestyle='--', alpha=0.5)
plt.legend(frameon=True, shadow=True, edgecolor='black', loc='upper right')

plt.tight_layout()
# 保存 Fig 6，沿用 SCRIPT_DIR 路径
plt.savefig(os.path.join(FIG_DIR, 'Fig6_Tidal_Asymmetry.png'), dpi=300, bbox_inches='tight')
plt.show()