import os
import pandas as pd
import osmnx as ox

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')

# 配置 OSMnx 不要在终端输出冗长的警告
ox.settings.log_console = False
ox.settings.use_cache = True

# 1. 读取单车站点
df = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))

# 2. 定义你想检索的“核心微观设施”
tags = {
    'amenity': ['university', 'college'],       # 大学
    'shop': ['mall', 'supermarket'],            # 商场
    'railway': ['station', 'subway_entrance']   # 地铁站/火车站
}

# 准备一个空列表存结果
poi_summaries = []

print("正在扫描 30 个站点周边的微观设施 (半径100米)...")
for idx, row in df.iterrows():
    point = (row['纬度'], row['经度'])
    station_name = row['站点名称']
    
    try:
        # 核心抓取函数：以站点为中心，100米为半径
        pois = ox.features_from_point(point, tags=tags, dist=100)
        
        if not pois.empty and 'name' in pois.columns:
            # 过滤掉没有名字的POI，提取出设施名称
            named_pois = pois.dropna(subset=['name'])['name'].unique().tolist()
            if named_pois:
                summary = "、".join(named_pois)
            else:
                summary = "无显著命名设施"
        else:
            summary = "无显著设施"
    except Exception as e:
        # 如果周边什么都没搜到，osmnx 会抛出 NotFound 异常
        summary = "无相关特征设施"
        
    print(f"[{station_name}] 周边探测到: {summary}")
    poi_summaries.append(summary)

# 3. 将微观特征合并回原表并保存
df['周边100m核心设施 (OSM自动抓取)'] = poi_summaries
df.to_csv(os.path.join(DATA_DIR, '附件1_带微观POI信息.csv'), index=False, encoding='utf-8-sig')

print("\n✅ 微观设施抓取完毕！结果已保存至 '附件1_带微观POI信息.csv'")