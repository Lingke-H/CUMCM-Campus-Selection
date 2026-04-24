"""
问题四：全局配置
  - 继承问题三全部调度参数
  - 新增站点选址参数 (按 solution_for_task_4.md §五.1 确定)
  - 灵敏度分析参数
"""
import os
import sys
import numpy as np

# ================= 路径 =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'A题数据附件_原件')
FIG_DIR = os.path.join(SCRIPT_DIR, 'figures')
RESULT_DIR = os.path.join(SCRIPT_DIR, 'results')
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(RESULT_DIR, exist_ok=True)

# ================= Q3 继承路径 =================
Q3_DIR = os.path.join(BASE_DIR, 'question_3')
if Q3_DIR not in sys.path:
    sys.path.insert(0, Q3_DIR)

# ================= 附件三参数 (继承Q3) =================
Q = 15              # 货车最大载车量
C_KM = 3.5          # 每公里运输成本
C_MOVE = 2.0        # 每辆单次搬运成本
ALPHA = 8.0         # 满桩惩罚系数
BETA = 5.0          # 空桩惩罚系数
V_SPEED = 40.0      # 调度车速
R_TARGET = 0.5      # 目标库存比例
T_START = 6
T_END = 22

# ================= 调度日 =================
DISPATCH_DAY = 5
NUM_STATIONS_ORIG = 30
NUM_NEW_SITES = 5
NUM_HOURS = 24

# Q3 兼容别名 (Q3 模块 import config 时需要这些名称)
NUM_STATIONS = NUM_STATIONS_ORIG  # Q3 使用 NUM_STATIONS

# ================= 新增站点选址参数 (md §五.1) =================
# 以下参数基于 d_bar_NN (平均最近邻距离) 锚定, 在 main.py 中动态计算
# 这里放置默认倍率系数
GRID_STEP_RATIO = 0.5           # g = 0.5 * d_bar_NN
D_MIN_OLD_RATIO = 0.3           # d_min_old = 0.3 * d_bar_NN
D_MIN_NEW_RATIO = 0.8           # d_min_new = 0.8 * d_bar_NN
LAMBDA_RATIO = 1.0              # lambda = 1.0 * d_bar_NN

K_NEAREST = 5                   # 最近邻个数 k

# 候选点综合得分权重 (md §四.2)
OMEGA_1 = 0.5   # 需求减压收益
OMEGA_2 = 0.3   # 空间覆盖收益
OMEGA_3 = 0.2   # 功能区匹配收益

# 站点压力指标权重 (md §四.2(1))
ETA_1 = 0.4     # 惩罚成本权重
ETA_2 = 0.3     # 风险暴露权重
ETA_3 = 0.3     # 未满足需求权重

# ================= 需求分流参数 (md §四.6) =================
GAMMA_MAX = 0.3     # 最大总转移比例
CHI = 0.25          # 分流比例缩放系数
PHI_SAME_ZONE = 1.0     # 同功能区匹配系数
PHI_DIFF_ZONE = 0.3     # 不同功能区匹配系数

# ================= 灵敏度分析参数 (md §五.2) =================
SENSITIVITY_MULTIPLIERS = [0.8, 0.9, 1.0, 1.1, 1.2]

# rho 灵敏度 (md §五.4)
RHO_LOW = 5.0       # 成本优先
RHO_HIGH = 30.0     # 服务优先
