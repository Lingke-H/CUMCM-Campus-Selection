"""
问题三：数据加载与预处理
- 读取附件1 (含功能区) / 附件2 / 附件3
- 计算站点距离矩阵与整点生效运输时间矩阵
- 计算安全库存线
- 调用问题二预测模型生成调度日逐站点逐小时借出/归还请求量
"""
import sys
import os
import numpy as np
import pandas as pd
from math import radians, sin, cos, sqrt, atan2

from config import (DATA_DIR, Q, V_SPEED, R_TARGET,
                    NUM_STATIONS, NUM_HOURS, DISPATCH_DAY)

# ===================== 导入问题二预测模型 =====================
# 将 question_2/basic_model 加入 sys.path 以复用 Q2 代码
_Q2_MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              'question_2', 'basic_model')
if _Q2_MODEL_DIR not in sys.path:
    sys.path.insert(0, _Q2_MODEL_DIR)

# Q2 校准后的最优参数 (来自 basic_model_selected_parameters.csv)
_Q2_BEST_LAMBDA = (0.6, 0.2, 0.2)
_Q2_BEST_THETA = 0.7
_Q2_BEST_W_MIN = 0.3
_Q2_BEST_W_MAX = 0.8

# 含功能区的附件1 (Q2 模型需要第7列: 功能区)
_STATION_INFO_WITH_ZONE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'question_1', 'data', '附件1_站点基础信息_含功能区.csv'
)


# ===================== Haversine 距离 =====================
def haversine_km(lon1, lat1, lon2, lat2):
    """经纬度 → 直线距离 (km)"""
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))


def manhattan_km(lon1, lat1, lon2, lat2):
    """经纬度 → 曼哈顿距离近似 (km)"""
    d_ew = haversine_km(lon1, lat1, lon2, lat1)  # 东西方向
    d_ns = haversine_km(lon1, lat1, lon1, lat2)  # 南北方向
    return d_ew + d_ns


# ===================== 主加载函数 =====================
def load_all_data():
    """
    返回:
        stations_df : 站点基础信息 DataFrame (含功能区)
        records_df  : 附件2 借还记录 DataFrame
        capacity    : np.array (30,) 各站点总桩位数
        init_inv    : np.array (30,) 各站点初始库存
        safe_inv    : np.array (30,) 各站点安全库存线
        dist_matrix : np.array (30,30) 站点间直线距离 (km)
        tau_matrix  : np.array (30,30) 整点生效运输时间 (int hours)
        station_ids : list[str] 站点编号列表 (排序后)
    """
    # 1. 站点基础信息 (含功能区, 与 Q2 模型一致)
    if os.path.exists(_STATION_INFO_WITH_ZONE):
        stations_df = pd.read_csv(_STATION_INFO_WITH_ZONE)
        print(f"[数据] 使用含功能区的附件1: {os.path.basename(_STATION_INFO_WITH_ZONE)}")
    else:
        stations_df = pd.read_csv(f'{DATA_DIR}/附件1_站点基础信息.csv')
        print("[警告] 未找到含功能区的附件1, 使用原始版本")

    stations_df = stations_df.sort_values('站点编号').reset_index(drop=True)
    station_ids = stations_df['站点编号'].tolist()

    capacity = stations_df['总桩位数'].values.astype(float)
    init_inv = stations_df['当前库存量'].values.astype(float)
    safe_inv = R_TARGET * capacity

    # 2. 借还记录
    records_df = pd.read_csv(f'{DATA_DIR}/附件2_每小时借还记录.csv')

    # 3. 距离矩阵与运输时间矩阵
    n = len(stations_df)
    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    dist_matrix = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if i != j:
                dist_matrix[i, j] = haversine_km(lons[i], lats[i], lons[j], lats[j])

    # tau_ij = max(1, ceil(D_ij / v)),  i != j
    tau_matrix = np.zeros((n, n), dtype=int)
    for i in range(n):
        for j in range(n):
            if i != j:
                tau_matrix[i, j] = max(1, int(np.ceil(dist_matrix[i, j] / V_SPEED)))

    return (stations_df, records_df, capacity, init_inv, safe_inv,
            dist_matrix, tau_matrix, station_ids)


# ===================== Q2 预测模型核心函数 (移植) =====================
# 以下函数直接移植自 question_2/basic_model/basic_model.py 的核心逻辑,
# 避免 Q2 的 DATA_DIR 路径与 Q3 不一致的问题.

HOURS = list(range(24))


def _pivot_counts(records_df, stations, variable_col, d_value):
    """将附件2按站点×小时透视为矩阵 (复用Q2逻辑)"""
    subset = records_df[records_df['d'] == d_value]
    table = subset.pivot_table(
        index='站点编号', columns='小时(0-23)',
        values=variable_col, aggfunc='sum', fill_value=0,
    )
    return table.reindex(index=stations, columns=HOURS, fill_value=0).astype(float)


def _choose_baseline_day(target_d, day_types):
    """选择最近同类日 (复用Q2逻辑)"""
    target_type = day_types[target_d]
    same_type = [d for d in range(1, target_d) if day_types[d] == target_type]
    if same_type:
        return max(same_type)
    return target_d - 1


def _calc_global_share(shares):
    """计算全局模板 (复用Q2逻辑)"""
    global_share = shares.mean(axis=0, skipna=True)
    if global_share.isna().any() or float(global_share.sum()) <= 0:
        return pd.Series(np.ones(len(HOURS)) / len(HOURS), index=HOURS)
    global_share = global_share.fillna(0)
    return global_share / global_share.sum()


def _compute_templates(records_df, stations, zones, variable_col, baseline_d):
    """
    计算基线日模板 (复用Q2逻辑):
      - x0: 基线日原始矩阵
      - totals: 基线日各站点全天总量
      - station_share: 各站点小时占比
      - zone_total: 各功能区平均全天总量
      - zone_share: 各功能区平均小时占比
      - global_share: 全局小时占比
    """
    x0 = _pivot_counts(records_df, stations, variable_col, baseline_d)
    totals = x0.sum(axis=1)
    shares = x0.div(totals.replace(0, np.nan), axis=0)
    global_share = _calc_global_share(shares)

    zone_total = {}
    zone_share = {}
    for z in zones.dropna().unique():
        station_ids_in_zone = zones[zones == z].index.tolist()
        zone_total[str(z)] = float(totals.loc[station_ids_in_zone].mean())
        zs = shares.loc[station_ids_in_zone].mean(axis=0, skipna=True)
        if zs.isna().any() or float(zs.sum()) <= 0:
            zs = global_share.copy()
        else:
            zs = zs.fillna(0)
            zs = zs / zs.sum()
        zone_share[str(z)] = zs

    station_share = pd.DataFrame(index=stations, columns=HOURS, dtype=float)
    for station in stations:
        if totals.loc[station] > 0:
            station_share.loc[station] = (x0.loc[station] / totals.loc[station]).values
        else:
            z = str(zones.loc[station])
            station_share.loc[station] = zone_share.get(z, global_share).values

    return x0, totals, station_share, zone_total, zone_share, global_share


def _cap_matrix(records_df, stations, variable_col, target_d):
    """极端值截断上界 (复用Q2逻辑)"""
    history = records_df[records_df['d'] < target_d]
    table = history.pivot_table(
        index='站点编号', columns='小时(0-23)',
        values=variable_col, aggfunc='max', fill_value=0,
    )
    table = table.reindex(index=stations, columns=HOURS, fill_value=0).astype(float)
    return np.ceil(1.5 * np.maximum(1, table)).astype(float)


def _finalize_prediction(records_df, stations, raw, variable_col, target_d):
    """非负整数化 + 极端值截断 (复用Q2逻辑)"""
    upper_bound = _cap_matrix(records_df, stations, variable_col, target_d)
    final = pd.DataFrame(
        np.rint(np.maximum(0, raw.astype(float))),
        index=raw.index, columns=raw.columns,
    )
    final = pd.DataFrame(
        np.minimum(final, upper_bound),
        index=raw.index, columns=raw.columns,
    )
    return final.astype(int)


def _predict_q2_model(records_df, stations, zones, variable_col, target_d,
                       lambdas, theta, w_min, w_max):
    """
    问题二改进模型: 最近同类日基线 + 功能分区模板 + 站点可信度收缩
    (完整复用 Q2 的 predict_model 逻辑)

    返回: final_pred (DataFrame, index=station, columns=hour)
    """
    day_types = {}
    dates_unique = sorted(records_df['日期'].unique())
    for i, date_str in enumerate(dates_unique):
        d = i + 1
        dt = pd.to_datetime(date_str)
        day_types[d] = 'rest' if dt.weekday() >= 5 else 'work'

    baseline_d = _choose_baseline_day(target_d, day_types)
    x0, totals, station_share, zone_total, zone_share, global_share = \
        _compute_templates(records_df, stations, zones, variable_col, baseline_d)

    lambda_1, lambda_2, lambda_3 = lambdas
    max_total = max(float(totals.max()), 1.0)
    xi = (x0 == 0).sum(axis=1) / len(HOURS)
    pi = pd.Series(index=stations, dtype=float)
    for station in stations:
        if totals.loc[station] > 0:
            pi.loc[station] = float(x0.loc[station].max() / totals.loc[station])
        else:
            pi.loc[station] = 1.0

    weights = (
        lambda_1 * (totals / max_total)
        + lambda_2 * (1 - xi)
        + lambda_3 * (1 - pi)
    ).clip(lower=w_min, upper=w_max)

    total_pred = pd.Series(index=stations, dtype=float)
    share_pred = pd.DataFrame(index=stations, columns=HOURS, dtype=float)

    for station in stations:
        z = str(zones.loc[station])
        z_total = zone_total.get(z, float(totals.mean()))
        z_share = zone_share.get(z, global_share)

        total_pred.loc[station] = (
            weights.loc[station] * totals.loc[station]
            + (1 - weights.loc[station]) * z_total
        )
        share = (
            weights.loc[station] * station_share.loc[station].astype(float)
            + (1 - weights.loc[station]) * (theta * z_share + (1 - theta) * global_share)
        )
        share_sum = float(share.sum())
        if share_sum > 0:
            share = share / share_sum
        else:
            share = global_share.copy()
        share_pred.loc[station] = share.values

    raw = share_pred.mul(total_pred, axis=0)
    final = _finalize_prediction(records_df, stations, raw, variable_col, target_d)

    return final, baseline_d, day_types


def build_prediction_input(records_df, stations_df, station_ids,
                           dispatch_day=DISPATCH_DAY):
    """
    使用问题二校准后的预测模型为第 dispatch_day 天生成预测矩阵。

    严格复用 Q2 的 predict_model 逻辑:
      - 最近同类日基线 + 功能分区模板 + 站点可信度收缩
      - 参数: lambda=(0.6,0.2,0.2), theta=0.7, w=[0.3,0.8]
      - 信息不泄露: 只使用 d < dispatch_day 的数据

    返回:
        pred_out : np.array (24, 30) 预测借出请求量
        pred_in  : np.array (24, 30) 预测归还请求量
    """
    # 准备 Q2 格式的数据
    rec = records_df.copy()
    dates_unique = sorted(rec['日期'].unique())
    date_to_d = {date: idx + 1 for idx, date in enumerate(dates_unique)}
    rec['d'] = rec['日期'].map(date_to_d)

    # 站点列表 (Q2 要求按 station_id 排序, 以 station_id 为 index)
    stations = sorted(station_ids)

    # 功能区 (zones): Q2 需要以 station_id 为 index 的 Series
    zone_col = [c for c in stations_df.columns if '功能区' in c or 'Zone' in c or 'zone' in c]
    if zone_col:
        zones = stations_df.set_index('站点编号')[zone_col[0]]
    else:
        # 没有功能区列则全部设为同一类
        zones = pd.Series('Default', index=stations_df.set_index('站点编号').index)

    # 调用 Q2 预测模型
    pred_borrow, baseline_d, day_types = _predict_q2_model(
        rec, stations, zones, '借出量', dispatch_day,
        _Q2_BEST_LAMBDA, _Q2_BEST_THETA, _Q2_BEST_W_MIN, _Q2_BEST_W_MAX,
    )
    pred_return, _, _ = _predict_q2_model(
        rec, stations, zones, '归还量', dispatch_day,
        _Q2_BEST_LAMBDA, _Q2_BEST_THETA, _Q2_BEST_W_MIN, _Q2_BEST_W_MAX,
    )

    # 转为 numpy (24, 30), 行=小时, 列=站点
    sid_to_idx = {sid: i for i, sid in enumerate(station_ids)}
    pred_out = np.zeros((NUM_HOURS, NUM_STATIONS), dtype=int)
    pred_in = np.zeros((NUM_HOURS, NUM_STATIONS), dtype=int)

    for station in stations:
        s_idx = sid_to_idx[station]
        for h in HOURS:
            pred_out[h, s_idx] = int(pred_borrow.loc[station, h])
            pred_in[h, s_idx] = int(pred_return.loc[station, h])

    target_date = dates_unique[dispatch_day - 1]
    baseline_date = dates_unique[baseline_d - 1]
    target_type = day_types[dispatch_day]

    print(f"[Q2预测] 调度日 d={dispatch_day} ({target_date}, {target_type})")
    print(f"[Q2预测] 基线日 d={baseline_d} ({baseline_date})")
    print(f"[Q2预测] 参数: lambda={_Q2_BEST_LAMBDA}, theta={_Q2_BEST_THETA}, "
          f"w=[{_Q2_BEST_W_MIN},{_Q2_BEST_W_MAX}]")
    print(f"[Q2预测] 日总借出请求: {pred_out.sum()}, 日总归还请求: {pred_in.sum()}")

    return pred_out, pred_in


def get_real_data(records_df, station_ids, dispatch_day=DISPATCH_DAY):
    """获取第 dispatch_day 天的真实借还数据 (用于事后检验)"""
    dates = sorted(records_df['日期'].unique())
    target_date = dates[dispatch_day - 1]
    real_data = records_df[records_df['日期'] == target_date].copy()

    real_out = np.zeros((NUM_HOURS, NUM_STATIONS), dtype=int)
    real_in = np.zeros((NUM_HOURS, NUM_STATIONS), dtype=int)

    sid_to_idx = {sid: i for i, sid in enumerate(station_ids)}
    for _, row in real_data.iterrows():
        h = int(row['小时(0-23)'])
        s_idx = sid_to_idx.get(row['站点编号'], None)
        if s_idx is not None:
            real_out[h, s_idx] = int(row['借出量'])
            real_in[h, s_idx] = int(row['归还量'])

    return real_out, real_in


if __name__ == '__main__':
    data = load_all_data()
    stations_df, records_df, capacity, init_inv, safe_inv, dist_matrix, tau_matrix, station_ids = data
    print("站点数:", len(station_ids))
    print("容量:", capacity)
    print("初始库存:", init_inv)
    print("安全库存:", safe_inv)
    print("距离矩阵范围: [{:.2f}, {:.2f}] km".format(dist_matrix[dist_matrix > 0].min(), dist_matrix.max()))
    print("运输时间范围: [{}, {}] h".format(tau_matrix[tau_matrix > 0].min(), tau_matrix.max()))

    pred_out, pred_in = build_prediction_input(records_df, stations_df, station_ids)
    real_out, real_in = get_real_data(records_df, station_ids)
    print("真实日总借出:", real_out.sum(), "真实日总归还:", real_in.sum())
