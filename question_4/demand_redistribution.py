"""
问题四：需求分流模块
按照 solution_for_task_4.md §四.6 实现:
  - 总需求守恒 + 局部空间转移
  - 原站点总转移比例 Γ_s = min(Γ_max, χ * R_s)
  - 分流权重考虑距离衰减 + 功能区匹配
  - 借出/归还请求量统一分流
"""
import numpy as np

from config import (GAMMA_MAX, CHI, PHI_SAME_ZONE, PHI_DIFF_ZONE, NUM_HOURS)


def redistribute_demand(pred_out_30, pred_in_30, stations_df, selected_sites,
                        R, lam, zones_arr):
    """
    将原 30 站点的预测借还需求重新分配到 35 站点网络.

    参数:
        pred_out_30  : (24, 30) 原预测借出
        pred_in_30   : (24, 30) 原预测归还
        stations_df  : 原 30 站点 DataFrame
        selected_sites: list of dict (新增 5 站点, 含 lon, lat, assigned_zone 等)
        R            : (30,) 归一化压力指标
        lam          : 空间衰减尺度
        zones_arr    : (30,) 原站点功能区数组

    返回:
        pred_out_35  : (24, 35) 扩展后借出请求矩阵
        pred_in_35   : (24, 35) 扩展后归还请求矩阵
    """
    n_orig = pred_out_30.shape[1]
    n_new = len(selected_sites)
    n_total = n_orig + n_new

    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    # (1) 计算每个原站点的总转移比例 Γ_s (md §四.6(1))
    Gamma_s = np.minimum(GAMMA_MAX, CHI * R)

    # (2) 计算分流权重 u_{s→n} (md §四.6(2))
    #     u_{s→n} = exp(-d_{sn}/λ) * φ_{sn} * R_s
    delta = np.zeros((n_orig, n_new))  # δ_{s→n}

    for n_idx, site in enumerate(selected_sites):
        dists_sn = site['dists_to_stations']  # (n_orig,)
        zone_n = site['assigned_zone']

        u_sn = np.zeros(n_orig)
        for s in range(n_orig):
            phi = PHI_SAME_ZONE if zones_arr[s] == zone_n else PHI_DIFF_ZONE
            u_sn[s] = np.exp(-dists_sn[s] / lam) * phi * R[s]

        # 只考虑局部影响范围内的站点 (距离 < 2λ)
        mask = dists_sn > 2 * lam
        u_sn[mask] = 0.0

        for s in range(n_orig):
            # 暂存原始权重
            delta[s, n_idx] = u_sn[s]

    # 归一化: δ_{s→n} = Γ_s * u_{s→n} / Σ_m u_{s→m}
    for s in range(n_orig):
        u_total = delta[s, :].sum()
        if u_total > 0:
            delta[s, :] = Gamma_s[s] * delta[s, :] / u_total
        else:
            delta[s, :] = 0.0

    # (3) 重分配借出和归还请求量 (md §四.6(3))
    pred_out_35 = np.zeros((NUM_HOURS, n_total), dtype=float)
    pred_in_35 = np.zeros((NUM_HOURS, n_total), dtype=float)

    for h in range(NUM_HOURS):
        for s in range(n_orig):
            remain_ratio = 1.0 - delta[s, :].sum()
            pred_out_35[h, s] = pred_out_30[h, s] * remain_ratio
            pred_in_35[h, s] = pred_in_30[h, s] * remain_ratio

            for n_idx in range(n_new):
                pred_out_35[h, n_orig + n_idx] += delta[s, n_idx] * pred_out_30[h, s]
                pred_in_35[h, n_orig + n_idx] += delta[s, n_idx] * pred_in_30[h, s]

    # 整数化: 先 floor, 再将残余按最大小数部分逐个补1, 保持逐小时总量严格守恒
    for h in range(NUM_HOURS):
        for mat_35, mat_30 in [(pred_out_35, pred_out_30), (pred_in_35, pred_in_30)]:
            raw = mat_35[h].copy()
            floored = np.floor(raw).astype(int)
            residuals = raw - floored
            target_sum = int(mat_30[h].sum())
            current_sum = floored.sum()
            deficit = target_sum - current_sum
            # 将 deficit 个 1 分给残余最大的站点
            if deficit > 0:
                order = np.argsort(-residuals)
                for k in range(min(deficit, n_total)):
                    floored[order[k]] += 1
            elif deficit < 0:
                order = np.argsort(residuals)
                for k in range(min(-deficit, n_total)):
                    if floored[order[k]] > 0:
                        floored[order[k]] -= 1
            mat_35[h] = floored

    pred_out_35 = np.maximum(0, pred_out_35).astype(int)
    pred_in_35 = np.maximum(0, pred_in_35).astype(int)

    return pred_out_35, pred_in_35, delta
