"""
问题四：新增站点选址模块
按照 solution_for_task_4.md §四.1-四.5 实现:
  1. 候选点集生成 (规则网格 + 筛选)
  2. 候选点综合得分 (减压收益 + 覆盖收益 + 功能区匹配)
  3. 动态边际收益更新的逐步选址
  4. 新增站点容量配置 (投影到典型档位)
  5. 新增站点初始库存配置 (总车量守恒)
"""
import numpy as np
import pandas as pd
from math import radians, sin, cos, sqrt, atan2

from config import (R_TARGET, K_NEAREST, NUM_NEW_SITES,
                    OMEGA_1, OMEGA_2, OMEGA_3,
                    ETA_1, ETA_2, ETA_3,
                    GAMMA_MAX, CHI, PHI_SAME_ZONE, PHI_DIFF_ZONE)


def haversine_km(lon1, lat1, lon2, lat2):
    """经纬度 → 直线距离 (km)"""
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))


# =====================================================================
#  1. 候选点集生成  (md §四.1)
# =====================================================================
def generate_candidates(stations_df, grid_step_km, d_min_old_km, lam):
    """
    在现有站点经纬度包络范围内按规则网格生成候选点, 并筛选.

    参数:
        stations_df   : 含 '经度','纬度' 的原站点 DataFrame
        grid_step_km  : 网格步长 (km)
        d_min_old_km  : 候选点与已有站点的最小距离阈值 (km)
        lam           : 空间衰减尺度 (km), 用于后续, 这里仅传入辅助

    返回:
        candidates : list of dict {lon, lat, idx}
    """
    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    lon_min, lon_max = lons.min(), lons.max()
    lat_min, lat_max = lats.min(), lats.max()

    # 经纬度步长近似: 1度纬度 ≈ 111 km, 1度经度 ≈ 111*cos(lat) km
    avg_lat = np.mean(lats)
    km_per_deg_lat = 111.0
    km_per_deg_lon = 111.0 * cos(radians(avg_lat))

    d_lat = grid_step_km / km_per_deg_lat
    d_lon = grid_step_km / km_per_deg_lon

    # 加小边界以覆盖边缘
    margin_lat = d_lat * 0.5
    margin_lon = d_lon * 0.5

    lat_grid = np.arange(lat_min - margin_lat, lat_max + margin_lat + d_lat, d_lat)
    lon_grid = np.arange(lon_min - margin_lon, lon_max + margin_lon + d_lon, d_lon)

    candidates = []
    idx = 0
    for lat in lat_grid:
        for lon in lon_grid:
            # 检查与所有已有站点的最小距离
            dists = np.array([haversine_km(lon, lat, lo, la) for lo, la in zip(lons, lats)])
            d_near = dists.min()

            # 过滤: (a) 不太远离原网络, (b) 不与已有站点重合
            if d_near > lam * 2.0:
                continue  # 离原网络太远
            if d_near < d_min_old_km:
                continue  # 太接近已有站点

            candidates.append({
                'idx': idx,
                'lon': lon,
                'lat': lat,
                'd_near': d_near,
            })
            idx += 1

    return candidates


# =====================================================================
#  2. 站点压力指标  (md §四.2(1))
# =====================================================================
def compute_station_pressure(metrics_no_dispatch, sim_no_dispatch, n_stations):
    """
    根据问题三无调度仿真结果, 计算原站点压力指标 R_s.

    参数:
        metrics_no_dispatch : Q3 compute_metrics 输出的 dict
        sim_no_dispatch     : Q3 simulate_no_dispatch 输出的 dict
        n_stations          : 原站点数

    返回:
        R : np.array (n_stations,) 归一化后的综合压力指标
    """
    # 1. 惩罚成本 R^penalty: 取保守 (element-wise max)
    E_cons = np.maximum(sim_no_dispatch['A']['E'], sim_no_dispatch['B']['E'])
    F_cons = np.maximum(sim_no_dispatch['A']['F'], sim_no_dispatch['B']['F'])
    penalty_per_station = 8.0 * F_cons.sum(axis=0) + 5.0 * E_cons.sum(axis=0)

    # 2. 风险暴露 R^risk: 空桩+满桩事件站点-小时数
    risk_per_station = (E_cons > 0).sum(axis=0).astype(float) + \
                       (F_cons > 0).sum(axis=0).astype(float)

    # 3. 未满足需求 R^fail: 无法借车 + 无法还车次数
    L_out_cons = np.maximum(sim_no_dispatch['A']['L_out'],
                            sim_no_dispatch['B']['L_out'])
    L_in_cons = np.maximum(sim_no_dispatch['A']['L_in'],
                           sim_no_dispatch['B']['L_in'])
    fail_per_station = L_out_cons.sum(axis=0) + L_in_cons.sum(axis=0)

    # 标准化到 [0, 1]
    def normalize(arr):
        mn, mx = arr.min(), arr.max()
        if mx - mn < 1e-9:
            return np.zeros_like(arr)
        return (arr - mn) / (mx - mn)

    R_penalty = normalize(penalty_per_station)
    R_risk = normalize(risk_per_station)
    R_fail = normalize(fail_per_station)

    R = ETA_1 * R_penalty + ETA_2 * R_risk + ETA_3 * R_fail
    return R


# =====================================================================
#  3. 候选点综合得分  (md §四.2)
# =====================================================================
def score_candidates(candidates, stations_df, R, lam, zones):
    """
    为每个候选点计算综合得分 G_p = ω1*B_p + ω2*U_p + ω3*M_p

    返回: candidates (新增 'B', 'U', 'M', 'G' 字段)
    """
    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values
    n = len(lons)

    # 预计算候选点到各原站点距离
    for p in candidates:
        dists = np.array([haversine_km(p['lon'], p['lat'], lons[i], lats[i])
                          for i in range(n)])
        p['dists_to_stations'] = dists

    # (1) 需求减压收益 B_p (md §四.2(1))
    for p in candidates:
        p['B'] = np.sum(R * np.exp(-p['dists_to_stations'] / lam))

    # (2) 空间覆盖收益 U_p (md §四.2(2))
    d_nears = np.array([p['d_near'] for p in candidates])
    d_near_min = d_nears.min()
    d_near_max = d_nears.max()
    for p in candidates:
        if d_near_max - d_near_min > 1e-9:
            p['U'] = (p['d_near'] - d_near_min) / (d_near_max - d_near_min)
        else:
            p['U'] = 0.0

    # (3) 功能区匹配收益 M_p (md §四.2(3))
    zone_arr = zones.values if hasattr(zones, 'values') else np.array(zones)
    for p in candidates:
        nearest_k_idx = np.argsort(p['dists_to_stations'])[:K_NEAREST]
        k_zones = zone_arr[nearest_k_idx]
        unique_zones, counts = np.unique(k_zones, return_counts=True)
        p['M'] = counts.max() / K_NEAREST
        p['assigned_zone'] = unique_zones[counts.argmax()]

    # 综合得分
    for p in candidates:
        p['G'] = OMEGA_1 * p['B'] + OMEGA_2 * p['U'] + OMEGA_3 * p['M']

    return candidates


# =====================================================================
#  4. 动态逐步选址  (md §四.3)
# =====================================================================
def dynamic_site_selection(candidates, stations_df, R, lam, d_min_new_km,
                           n_select=NUM_NEW_SITES, verbose=True):
    """
    动态边际收益更新的逐步选址策略.

    返回:
        selected : list of dict (选中的 n_select 个站点)
    """
    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values
    n = len(lons)

    R_current = R.copy()
    remaining = list(range(len(candidates)))
    selected = []

    for t in range(n_select):
        # 重新计算 B_p^(t)
        for idx in remaining:
            p = candidates[idx]
            p['B'] = np.sum(R_current * np.exp(-p['dists_to_stations'] / lam))
            p['G'] = OMEGA_1 * p['B'] + OMEGA_2 * p['U'] + OMEGA_3 * p['M']

        # 按得分排序, 取满足最小间距约束的最佳候选
        scored = [(idx, candidates[idx]['G']) for idx in remaining]
        scored.sort(key=lambda x: -x[1])

        chosen = None
        for idx, score in scored:
            p = candidates[idx]
            # 检查与已选新增站点的最小间距
            too_close = False
            for sel in selected:
                d = haversine_km(p['lon'], p['lat'], sel['lon'], sel['lat'])
                if d < d_min_new_km:
                    too_close = True
                    break
            if not too_close:
                chosen = idx
                break

        if chosen is None:
            if verbose:
                print(f"  [轮次 {t+1}] 无法找到满足间距约束的候选点, 停止选址")
            break

        sel = candidates[chosen].copy()
        sel['round'] = t + 1
        selected.append(sel)
        remaining.remove(chosen)

        if verbose:
            print(f"  [轮次 {t+1}] 选中候选点 idx={sel['idx']}, "
                  f"({sel['lon']:.4f}, {sel['lat']:.4f}), "
                  f"G={sel['G']:.4f}, zone={sel['assigned_zone']}")

        # 边际更新: R_s^(t+1) = R_s^(t) * (1 - kappa)
        for i in range(n):
            d_si = haversine_km(lons[i], lats[i], sel['lon'], sel['lat'])
            kappa = min(1.0, np.exp(-d_si / lam))
            R_current[i] *= (1 - kappa)

    return selected


# =====================================================================
#  5. 新增站点容量配置  (md §四.4)
# =====================================================================
def configure_capacity(selected, stations_df, R, lam):
    """
    为新增站点配置容量: 加权建议容量 → 投影到典型档位.

    返回: capacities (list of int)
    """
    orig_capacities = stations_df['总桩位数'].values.astype(float)
    # 典型容量档位
    capacity_levels = sorted(set(orig_capacities.astype(int).tolist()))

    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    capacities = []
    for sel in selected:
        # 周边 k 个最近站点
        nearest_k = np.argsort(sel['dists_to_stations'])[:K_NEAREST]

        # 加权建议容量 (md §四.4 公式)
        weights = R[nearest_k] * np.exp(-sel['dists_to_stations'][nearest_k] / lam)
        w_sum = weights.sum()
        if w_sum > 0:
            c_tilde = np.sum(weights * orig_capacities[nearest_k]) / w_sum
        else:
            c_tilde = np.mean(orig_capacities)

        # 投影到最近典型档位
        c_new = min(capacity_levels, key=lambda a: abs(a - c_tilde))
        capacities.append(c_new)
        sel['capacity'] = c_new

    return capacities


# =====================================================================
#  6. 新增站点初始库存配置 (总车量守恒)  (md §四.5)
# =====================================================================
def configure_initial_inventory(selected, stations_df, zones_series):
    """
    为新增站点配置初始库存, 保持总车量守恒.

    返回:
        new_inv     : list of int (新增站点初始库存)
        adj_orig_inv: np.array (30,) 调整后的原站点初始库存
    """
    orig_inv = stations_df['当前库存量'].values.astype(float).copy()
    orig_cap = stations_df['总桩位数'].values.astype(float)
    safe_inv_orig = R_TARGET * orig_cap
    zone_arr = zones_series.values if hasattr(zones_series, 'values') else np.array(zones_series)

    # 为每个新增站点计算目标初始库存
    target_invs = []
    for sel in selected:
        c_new = sel['capacity']
        safe_new = R_TARGET * c_new

        # 相似站点集: 同功能区 + 相近容量
        same_zone = np.where(zone_arr == sel['assigned_zone'])[0]
        similar_cap = [i for i in same_zone
                       if abs(orig_cap[i] - c_new) <= max(5, 0.3 * c_new)]
        if len(similar_cap) < 3:
            similar_cap = same_zone.tolist()
        if len(similar_cap) == 0:
            similar_cap = list(range(len(orig_inv)))

        bar_I = np.mean(orig_inv[similar_cap])
        I_target = min(c_new, max(safe_new, round(bar_I)))
        target_invs.append(int(I_target))
        sel['target_inv'] = int(I_target)

    # 总车量守恒: 检查可划拨盈余
    E_s = np.maximum(0, orig_inv - safe_inv_orig)
    total_surplus = E_s.sum()
    total_target = sum(target_invs)

    if total_surplus >= total_target:
        ratio = 1.0
    else:
        ratio = total_surplus / max(1, total_target)

    new_inv = [max(1, int(round(t * ratio))) for t in target_invs]
    total_alloc = sum(new_inv)

    # 从原站点按"近且富余多"的原则划拨
    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    adj_orig_inv = orig_inv.copy()
    remaining_alloc = total_alloc

    for k, sel in enumerate(selected):
        alloc_k = new_inv[k]
        # 划拨权重
        dists = sel['dists_to_stations']
        lam_a = np.mean(dists[dists > 0]) if np.any(dists > 0) else 1.0
        weights = E_s * np.exp(-dists / lam_a)
        w_sum = weights.sum()
        if w_sum <= 0:
            continue

        for i in np.argsort(-weights):
            if alloc_k <= 0:
                break
            can_give = max(0, int(adj_orig_inv[i] - safe_inv_orig[i]))
            give = min(can_give, alloc_k)
            adj_orig_inv[i] -= give
            alloc_k -= give

    for sel, inv in zip(selected, new_inv):
        sel['init_inv'] = inv

    return new_inv, adj_orig_inv
