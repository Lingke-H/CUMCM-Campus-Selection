import os
import pandas as pd

# ❓ 为什么需要 SCRIPT_DIR？
# 因为你的终端 CWD 是 'CUMCM_Pre A题/'(项目根目录)，
# 而脚本和 CSV 都在 'question_1/' 子目录下。
# 裸写相对路径会去 CWD 找文件，找不到就会报 FileNotFoundError。
# SCRIPT_DIR 保证路径始终相对于脚本自身位置，与 CWD 无关。
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')

# 1. 读取官方提供的原始基础信息表
df_stations = pd.read_csv(os.path.join(DATA_DIR, '附件1_站点基础信息.csv'))

# 2. 定义基于高德/百度POI语义的启发式功能区映射函数
def assign_zone(name):
    if any(keyword in name for keyword in ['大学', '校区', '图书', '教学', '学院', '宿舍']):
        return 'Educational (文教科研区)'
    elif any(keyword in name for keyword in ['广场', '万达', '地铁', '商业', '街']):
        return 'Commercial/Transit (商业与交通枢纽区)'
    elif any(keyword in name for keyword in ['小区', '家园', '公寓', '新村']):
        return 'Residential (居住生活区)'
    else:
        return 'Recreational/Public (休闲与公共设施区)'

# 3. 衍生新特征：生成 '功能区(Zone)' 这一列
df_stations['功能区(Zone)'] = df_stations['站点名称'].apply(assign_zone)

# 4. 持久化存储：将拓展后的数据保存为新的 CSV 文件
# 使用 'utf-8-sig' 编码以防止 Excel 打开 CSV 时出现中文字符乱码
output_filename = os.path.join(DATA_DIR, '附件1_站点基础信息_含功能区.csv')
df_stations.to_csv(output_filename, index=False, encoding='utf-8-sig')

print(f"✅ 30个站点功能区划分完毕！新文件已成功保存为：{output_filename}")
print("\n--- 分类结果数据预览 ---")
print(df_stations[['站点编号', '站点名称', '功能区(Zone)']].head(10))