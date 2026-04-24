import os
import pandas as pd
import requests
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')

# ================= 1. 配置参数 =================
# 填入你刚才在高德开放平台申请的 Web服务 Key
AMAP_KEY = '792b94a9d7040afe05c4ae516ff9fab7'

# 核心搜索半径 (米)
RADIUS = 500 

# 高德 POI 分类编码 (Type Code) —— 精确到子类
# 141201: 高等院校  141203: 图书馆
# 150500: 地铁站      150200: 火车站
# 060100: 商场          060400: 超市
# 080000: 医疗保健  110000: 政府机构
# 080300: 医院          110100: 政府机关
POI_TYPES = '141201|141203|150500|150200|060100|060400|080300|110100'

# ================= 2. 核心抓取逻辑 =================
def get_amap_pois(lon, lat):
    """调用高德API，查询坐标周边指定类型的核心设施"""
    url = f"https://restapi.amap.com/v3/place/around?key={AMAP_KEY}&location={lon},{lat}&radius={RADIUS}&types={POI_TYPES}&offset=20&page=1&extensions=all"
    
    try:
        response = requests.get(url, timeout=5)
        data = response.json()
        
        # 状态码 1 表示请求成功，且查到了大于0条数据
        if data.get('status') == '1' and int(data.get('count', 0)) > 0:
            # 去重并只保留标志性设施 (大学、商场、地铁站、医院、政府)
            seen = set()
            pois = []
            for poi in data['pois']:
                name = poi['name']
                if name not in seen:
                    seen.add(name)
                    pois.append(name)
            return "、".join(pois[:8]) if pois else "无显著核心设施"
        else:
            return "无显著核心设施"
    except Exception as e:
        print(f"API请求出错: {e}")
        return "请求失败"

# ================= 3. 执行批量扫描 =================
# 读取单车站点
df = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))
poi_summaries = []

print(f"🚀 正在调用高德地图 API，扫描 30 个站点周边的微观设施 (半径{RADIUS}米)...")

for idx, row in df.iterrows():
    lon, lat = row['经度'], row['纬度']
    station_name = row['站点名称']
    
    summary = get_amap_pois(lon, lat)
    print(f"[{station_name}] 高德探测到: {summary}")
    poi_summaries.append(summary)
    
    # 稍微休眠 0.2 秒，防止请求过快被高德限制并发
    time.sleep(0.2) 

# ================= 4. 保存结果 =================
df[f'周边{RADIUS}m核心设施 (高德API)'] = poi_summaries
output_path = os.path.join(DATA_DIR, '附件1_含500m内微观POI信息_高德.csv')
df.to_csv(output_path, index=False, encoding='utf-8-sig')

print(f"\n✅ 微观设施抓取完毕！结果已保存至: {output_path}")