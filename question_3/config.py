"""
问题三：全局配置 — 路径、调度成本参数、常量
"""
import os

# ================= 路径 =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'A题数据附件_原件')
FIG_DIR = os.path.join(SCRIPT_DIR, 'figures')
RESULT_DIR = os.path.join(SCRIPT_DIR, 'results')
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(RESULT_DIR, exist_ok=True)

# ================= 附件三参数 =================
Q = 15              # 货车最大载车量 (辆/次)
C_KM = 3.5          # 每公里运输成本 (元/公里)
C_MOVE = 2.0        # 每辆单次搬运成本 (元/辆)
ALPHA = 8.0         # 满桩惩罚系数 (元/(桩·小时))
BETA = 5.0          # 空桩惩罚系数 (元/(桩·小时))
V_SPEED = 40.0      # 调度车速 (公里/小时)
R_TARGET = 0.5      # 目标库存比例
T_START = 6         # 调度时间窗起始 (整点)
T_END = 22          # 调度时间窗结束 (整点)

# ================= 调度日选择 =================
DISPATCH_DAY = 5    # 选择 d=5 (2025-04-11, 工作日)
NUM_STATIONS = 30
NUM_HOURS = 24
