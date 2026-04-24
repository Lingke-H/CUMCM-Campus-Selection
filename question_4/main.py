"""
问题四：主运行脚本
严格按照 solution_for_task_4.md 整体路线执行:
  1. 继承问题三第5天预测请求量与调度模型
  2. 在原站点包络范围内生成候选点
  3. 利用Q3高风险/高惩罚信息构造候选点得分
  4. 动态边际收益逐步选址, 选出5个新增站点
  5. 为新增站点配置容量与初始库存 (总车量守恒)
  6. 局部空间分流, 将需求重分配到35站点
  7. 将35站点网络代入Q3调度模型, 比较新增前后
  8. 灵敏度分析
"""
import os
import sys
import numpy as np
import pandas as pd

# 确保 Q4 自身目录优先于 Q3 (避免 config 冲突)
Q4_DIR = os.path.dirname(os.path.abspath(__file__))
Q3_DIR = os.path.join(os.path.dirname(Q4_DIR), 'question_3')
if Q4_DIR not in sys.path:
    sys.path.insert(0, Q4_DIR)
if Q3_DIR not in sys.path:
    sys.path.append(Q3_DIR)  # append, not insert: Q4 config takes priority

from config import (SCRIPT_DIR, RESULT_DIR, FIG_DIR, BASE_DIR, DATA_DIR,
                    Q, C_KM, C_MOVE, ALPHA, BETA, V_SPEED, R_TARGET,
                    T_START, T_END, DISPATCH_DAY,
                    NUM_STATIONS_ORIG, NUM_NEW_SITES, NUM_HOURS,
                    GRID_STEP_RATIO, D_MIN_OLD_RATIO, D_MIN_NEW_RATIO,
                    LAMBDA_RATIO, K_NEAREST,
                    OMEGA_1, OMEGA_2, OMEGA_3,
                    ETA_1, ETA_2, ETA_3,
                    GAMMA_MAX, CHI)

from site_selection import (haversine_km, generate_candidates, compute_station_pressure,
                            score_candidates, dynamic_site_selection,
                            configure_capacity, configure_initial_inventory)
from demand_redistribution import redistribute_demand
from visualization import (plot_station_map, plot_cost_comparison,
                           plot_waterfall, plot_sensitivity_lines,
                           plot_rho_comparison)
from sensitivity import run_cost_sensitivity, run_rho_sensitivity

# =====================================================================
#  从 Q3 导入核心模块
# =====================================================================
# 使用 Q3 config 作为基础, 但通过参数覆盖机制支持灵敏度分析
import importlib
q3_data_loader = importlib.import_module('data_loader')
q3_simulation = importlib.import_module('simulation')
q3_optimizer = importlib.import_module('dispatch_optimizer')

load_all_data = q3_data_loader.load_all_data
build_prediction_input = q3_data_loader.build_prediction_input
get_real_data = q3_data_loader.get_real_data
simulate_no_dispatch = q3_simulation.simulate_no_dispatch
simulate_with_dispatch = q3_simulation.simulate_with_dispatch
compute_metrics = q3_simulation.compute_metrics
print_metrics = q3_simulation.print_metrics
rolling_dispatch = q3_optimizer.rolling_dispatch
format_dispatch_table = q3_optimizer.format_dispatch_table


# =====================================================================
#  辅助: 构建扩展网络的距离/运输时间矩阵
# =====================================================================
def build_extended_matrices(stations_df, selected_sites):
    """
    构建35站点的距离矩阵和运输时间矩阵.
    """
    n_orig = len(stations_df)
    n_new = len(selected_sites)
    n_total = n_orig + n_new

    lons = list(stations_df['经度'].values)
    lats = list(stations_df['纬度'].values)
    for site in selected_sites:
        lons.append(site['lon'])
        lats.append(site['lat'])

    dist_matrix = np.zeros((n_total, n_total))
    for i in range(n_total):
        for j in range(n_total):
            if i != j:
                dist_matrix[i, j] = haversine_km(lons[i], lats[i], lons[j], lats[j])

    tau_matrix = np.zeros((n_total, n_total), dtype=int)
    for i in range(n_total):
        for j in range(n_total):
            if i != j:
                tau_matrix[i, j] = max(1, int(np.ceil(dist_matrix[i, j] / V_SPEED)))

    return dist_matrix, tau_matrix


def build_extended_station_ids(station_ids_30, selected_sites):
    """构建35站点编号列表."""
    ids_35 = list(station_ids_30)
    for k, site in enumerate(selected_sites):
        ids_35.append(f"N{k+1:02d}")
    return ids_35


# =====================================================================
#  辅助: 通用调度+仿真函数 (支持参数覆盖, 用于灵敏度分析)
# =====================================================================
def _patch_config(overrides):
    """临时修改 config 模块的参数."""
    import config as cfg
    saved = {}
    param_map = {'c_km': 'C_KM', 'c_move': 'C_MOVE',
                 'alpha': 'ALPHA', 'beta': 'BETA',
                 'num_stations': 'NUM_STATIONS'}
    for key, val in overrides.items():
        attr = param_map.get(key, key.upper())
        if hasattr(cfg, attr):
            saved[attr] = getattr(cfg, attr)
            setattr(cfg, attr, val)
    return saved


def _restore_config(saved):
    """恢复 config 模块的参数."""
    import config as cfg
    for attr, val in saved.items():
        setattr(cfg, attr, val)


def run_dispatch_and_evaluate(init_inv, capacity, safe_inv, pred_out, pred_in,
                              dist_matrix, tau_matrix, station_ids,
                              cost_overrides=None, rho=0):
    """
    完整执行: 滚动调度 → 有调度仿真 → 指标计算.
    支持 cost_overrides 覆盖 c_km / c_move / alpha / beta.
    支持 rho 加权失败惩罚.
    自动处理 NUM_STATIONS 兼容 (30 或 35 站点).
    """
    n = len(init_inv)
    overrides = {'num_stations': n}
    if cost_overrides:
        overrides.update(cost_overrides)

    saved = _patch_config(overrides)
    importlib.reload(q3_optimizer)
    importlib.reload(q3_simulation)

    try:
        # 滚动调度
        dispatch = q3_optimizer.rolling_dispatch(
            init_inv, capacity, safe_inv, pred_out, pred_in,
            dist_matrix, tau_matrix, station_ids, look_ahead=4, verbose=False
        )

        # 有调度仿真
        sim_yes = q3_simulation.simulate_with_dispatch(
            init_inv, capacity, safe_inv, pred_out, pred_in,
            dispatch, dist_matrix, tau_matrix
        )
        metrics_yes = q3_simulation.compute_metrics(sim_yes, pred_out, pred_in,
                                                     dist_matrix, dispatch)

        # rho 加权
        if rho > 0:
            metrics_yes['cons_total_cost'] += rho * (
                metrics_yes['cons_L_out'] + metrics_yes['cons_L_in']
            )

    finally:
        _restore_config(saved)
        importlib.reload(q3_optimizer)
        importlib.reload(q3_simulation)

    return metrics_yes


# =====================================================================
#  主流程
# =====================================================================
def main():
    # ==================================================================
    #  步骤 1: 加载Q3数据 + Q2预测
    # ==================================================================
    print("=" * 60)
    print("  步骤 1: 加载数据 (继承Q3)")
    print("=" * 60)

    (stations_df, records_df, capacity_30, init_inv_30, safe_inv_30,
     dist_matrix_30, tau_matrix_30, station_ids_30) = load_all_data()

    pred_out_30, pred_in_30 = build_prediction_input(
        records_df, stations_df, station_ids_30
    )

    # 功能区信息
    zone_col = [c for c in stations_df.columns if '功能区' in c or 'zone' in c.lower()]
    if zone_col:
        zones_series = stations_df[zone_col[0]]
    else:
        zones_series = pd.Series('Default', index=stations_df.index)
    zones_arr = zones_series.values

    print(f"  原站点数: {len(station_ids_30)}")
    print(f"  预测日借出总量: {pred_out_30.sum()}")
    print(f"  预测日归还总量: {pred_in_30.sum()}")

    # ==================================================================
    #  步骤 2: Q3 无调度基准仿真 (用于计算站点压力)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 2: Q3 无调度仿真 (计算站点压力)")
    print("=" * 60)

    sim_no_30 = simulate_no_dispatch(init_inv_30, capacity_30, safe_inv_30,
                                      pred_out_30, pred_in_30)
    metrics_no_30 = compute_metrics(sim_no_30, pred_out_30, pred_in_30)
    print_metrics(metrics_no_30, "30站点 无调度 (预测输入)")

    # 计算站点压力指标 R
    R = compute_station_pressure(metrics_no_30, sim_no_30, NUM_STATIONS_ORIG)
    print(f"\n  站点压力 R: min={R.min():.4f}, max={R.max():.4f}, mean={R.mean():.4f}")
    top5 = np.argsort(-R)[:5]
    for i in top5:
        print(f"    {station_ids_30[i]}: R={R[i]:.4f}")

    # ==================================================================
    #  步骤 3: Q3 有调度基准 (30站点)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 3: Q3 有调度基准 (30站点)")
    print("=" * 60)

    dispatch_30 = rolling_dispatch(
        init_inv_30, capacity_30, safe_inv_30, pred_out_30, pred_in_30,
        dist_matrix_30, tau_matrix_30, station_ids_30, look_ahead=4, verbose=True
    )
    sim_yes_30 = simulate_with_dispatch(
        init_inv_30, capacity_30, safe_inv_30, pred_out_30, pred_in_30,
        dispatch_30, dist_matrix_30, tau_matrix_30
    )
    metrics_yes_30 = compute_metrics(sim_yes_30, pred_out_30, pred_in_30,
                                      dist_matrix_30, dispatch_30)
    print_metrics(metrics_yes_30, "30站点 优化调度 (预测输入)")

    # ==================================================================
    #  步骤 4: 计算基础参数 (基于 d_bar_NN)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 4: 计算选址参数")
    print("=" * 60)

    # 平均最近邻距离
    d_bar_NN = 0.0
    for i in range(NUM_STATIONS_ORIG):
        dists_i = dist_matrix_30[i, :]
        dists_i_nonzero = dists_i[dists_i > 0]
        d_bar_NN += dists_i_nonzero.min()
    d_bar_NN /= NUM_STATIONS_ORIG

    grid_step = GRID_STEP_RATIO * d_bar_NN
    d_min_old = D_MIN_OLD_RATIO * d_bar_NN
    d_min_new = D_MIN_NEW_RATIO * d_bar_NN
    lam = LAMBDA_RATIO * d_bar_NN

    print(f"  d_bar_NN = {d_bar_NN:.3f} km")
    print(f"  网格步长 g = {grid_step:.3f} km")
    print(f"  与已有站点最小距离 = {d_min_old:.3f} km")
    print(f"  新增站点间最小距离 = {d_min_new:.3f} km")
    print(f"  空间衰减尺度 λ = {lam:.3f} km")

    # ==================================================================
    #  步骤 5: 候选点生成与评分
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 5: 候选点生成与评分")
    print("=" * 60)

    candidates = generate_candidates(stations_df, grid_step, d_min_old, lam)
    print(f"  生成候选点数: {len(candidates)}")

    candidates = score_candidates(candidates, stations_df, R, lam, zones_arr)

    # ==================================================================
    #  步骤 6: 动态逐步选址
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 6: 动态逐步选址 (5轮)")
    print("=" * 60)

    selected = dynamic_site_selection(
        candidates, stations_df, R, lam, d_min_new,
        n_select=NUM_NEW_SITES, verbose=True
    )
    print(f"\n  最终选出 {len(selected)} 个新增站点")

    # ==================================================================
    #  步骤 7: 容量配置
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 7: 新增站点容量配置")
    print("=" * 60)

    caps = configure_capacity(selected, stations_df, R, lam)
    for k, sel in enumerate(selected):
        print(f"  N{k+1}: capacity = {sel['capacity']}")

    # ==================================================================
    #  步骤 8: 初始库存配置 (总车量守恒)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 8: 初始库存配置 (总车量守恒)")
    print("=" * 60)

    new_inv, adj_orig_inv = configure_initial_inventory(selected, stations_df,
                                                         zones_series)
    total_before = init_inv_30.sum()
    total_after = adj_orig_inv.sum() + sum(new_inv)
    print(f"  原系统总车量: {total_before:.0f}")
    print(f"  调整后总车量: {total_after:.0f} (原站点 {adj_orig_inv.sum():.0f} + "
          f"新站点 {sum(new_inv)})")
    for k, sel in enumerate(selected):
        print(f"  N{k+1}: init_inv = {sel['init_inv']}, "
              f"safe = {R_TARGET * sel['capacity']:.0f}, "
              f"cap = {sel['capacity']}")

    # ==================================================================
    #  步骤 9: 需求分流到35站点
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 9: 需求分流到35站点")
    print("=" * 60)

    pred_out_35, pred_in_35, delta = redistribute_demand(
        pred_out_30, pred_in_30, stations_df, selected, R, lam, zones_arr
    )
    print(f"  原30站点日借出总量: {pred_out_30.sum()}")
    print(f"  35站点日借出总量:   {pred_out_35.sum()}")
    print(f"  原30站点日归还总量: {pred_in_30.sum()}")
    print(f"  35站点日归还总量:   {pred_in_35.sum()}")

    # 各新增站点的分流量
    for k in range(NUM_NEW_SITES):
        idx = NUM_STATIONS_ORIG + k
        print(f"  N{k+1}: 日借出={pred_out_35[:, idx].sum()}, "
              f"日归还={pred_in_35[:, idx].sum()}")

    # ==================================================================
    #  步骤 10: 构建35站点网络
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 10: 构建35站点网络并代入Q3调度模型")
    print("=" * 60)

    station_ids_35 = build_extended_station_ids(station_ids_30, selected)
    dist_matrix_35, tau_matrix_35 = build_extended_matrices(stations_df, selected)

    capacity_35 = np.concatenate([capacity_30, [sel['capacity'] for sel in selected]])
    init_inv_35 = np.concatenate([adj_orig_inv, [sel['init_inv'] for sel in selected]])
    safe_inv_35 = R_TARGET * capacity_35

    print(f"  35站点容量: {capacity_35}")
    print(f"  35站点初始库存: {init_inv_35}")

    # 切换到 35 站点模式
    saved_35 = _patch_config({'num_stations': 35})
    importlib.reload(q3_optimizer)
    importlib.reload(q3_simulation)

    # 重新绑定模块级函数引用
    _sim_no = q3_simulation.simulate_no_dispatch
    _sim_yes = q3_simulation.simulate_with_dispatch
    _comp_met = q3_simulation.compute_metrics
    _print_met = q3_simulation.print_metrics
    _roll_disp = q3_optimizer.rolling_dispatch

    # 无调度 35
    sim_no_35 = _sim_no(init_inv_35, capacity_35, safe_inv_35,
                        pred_out_35, pred_in_35)
    metrics_no_35 = _comp_met(sim_no_35, pred_out_35, pred_in_35)
    _print_met(metrics_no_35, "35站点 无调度 (预测输入)")

    # 有调度 35
    dispatch_35 = _roll_disp(
        init_inv_35, capacity_35, safe_inv_35, pred_out_35, pred_in_35,
        dist_matrix_35, tau_matrix_35, station_ids_35, look_ahead=4, verbose=True
    )
    sim_yes_35 = _sim_yes(
        init_inv_35, capacity_35, safe_inv_35, pred_out_35, pred_in_35,
        dispatch_35, dist_matrix_35, tau_matrix_35
    )
    metrics_yes_35 = _comp_met(sim_yes_35, pred_out_35, pred_in_35,
                                dist_matrix_35, dispatch_35)
    _print_met(metrics_yes_35, "35站点 优化调度 (预测输入)")

    # 恢复到 30 站点模式
    _restore_config(saved_35)
    importlib.reload(q3_optimizer)
    importlib.reload(q3_simulation)

    # ==================================================================
    #  步骤 11: 新增前后对比 (md §四.8)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 11: 30站点 vs 35站点对比")
    print("=" * 60)

    delta_cost = metrics_yes_30['cons_total_cost'] - metrics_yes_35['cons_total_cost']
    delta_penalty = metrics_yes_30['cons_penalty'] - metrics_yes_35['cons_penalty']
    delta_sr = metrics_yes_35['cons_service_rate'] - metrics_yes_30['cons_service_rate']

    print(f"  总成本下降 ΔC_total: {delta_cost:.2f} 元")
    print(f"  惩罚下降 ΔC_penalty: {delta_penalty:.2f} 元")
    print(f"  需求率提升 ΔSR:      {delta_sr:.2f} pp")
    print(f"  平均每站点成本下降:  {delta_cost / NUM_NEW_SITES:.2f} 元")
    print(f"  平均每站点SR提升:    {delta_sr / NUM_NEW_SITES:.2f} pp")

    # 保存对比表
    comparison = pd.DataFrame({
        '指标': ['日总费用(元)', '运输成本(元)', '搬运成本(元)',
                '满桩惩罚(元)', '空桩惩罚(元)', '惩罚总计(元)',
                '无法借车次数', '无法还车次数',
                '用户需求率(%)', '借车需求率(%)', '还车需求率(%)'],
        '30站点_有调度': [
            metrics_yes_30['cons_total_cost'],
            metrics_yes_30['transport_cost'], metrics_yes_30['move_cost'],
            metrics_yes_30['cons_penalty_full'], metrics_yes_30['cons_penalty_empty'],
            metrics_yes_30['cons_penalty'],
            metrics_yes_30['cons_L_out'], metrics_yes_30['cons_L_in'],
            metrics_yes_30['cons_service_rate'],
            min(metrics_yes_30['A_borrow_rate'], metrics_yes_30['B_borrow_rate']),
            min(metrics_yes_30['A_return_rate'], metrics_yes_30['B_return_rate']),
        ],
        '35站点_有调度': [
            metrics_yes_35['cons_total_cost'],
            metrics_yes_35['transport_cost'], metrics_yes_35['move_cost'],
            metrics_yes_35['cons_penalty_full'], metrics_yes_35['cons_penalty_empty'],
            metrics_yes_35['cons_penalty'],
            metrics_yes_35['cons_L_out'], metrics_yes_35['cons_L_in'],
            metrics_yes_35['cons_service_rate'],
            min(metrics_yes_35['A_borrow_rate'], metrics_yes_35['B_borrow_rate']),
            min(metrics_yes_35['A_return_rate'], metrics_yes_35['B_return_rate']),
        ],
    })
    comparison.to_csv(os.path.join(RESULT_DIR, 'comparison_30_vs_35.csv'),
                      index=False, encoding='utf-8-sig')
    print(f"\n  对比表已保存到 {RESULT_DIR}/comparison_30_vs_35.csv")

    # 新增站点详情
    site_details = pd.DataFrame([{
        '编号': f'N{k+1}',
        '经度': sel['lon'],
        '纬度': sel['lat'],
        '功能区': sel['assigned_zone'],
        '容量': sel['capacity'],
        '初始库存': sel['init_inv'],
        '安全库存': int(R_TARGET * sel['capacity']),
        '选址轮次': sel['round'],
        '综合得分': round(sel['G'], 4),
    } for k, sel in enumerate(selected)])
    site_details.to_csv(os.path.join(RESULT_DIR, 'new_sites_detail.csv'),
                        index=False, encoding='utf-8-sig')
    print(f"  新增站点详情已保存到 {RESULT_DIR}/new_sites_detail.csv")

    # 35站点调度方案
    dispatch_df_35 = format_dispatch_table(dispatch_35, station_ids_35)
    dispatch_df_35.to_csv(os.path.join(RESULT_DIR, 'dispatch_plan_35.csv'),
                          index=False, encoding='utf-8-sig')
    print(f"  35站点调度方案已保存到 {RESULT_DIR}/dispatch_plan_35.csv")

    # ==================================================================
    #  步骤 12: 可视化
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 12: 可视化")
    print("=" * 60)

    plot_station_map(stations_df, selected, station_ids_30, R=R)
    plot_cost_comparison(metrics_yes_30, metrics_yes_35)
    plot_waterfall(metrics_yes_30, metrics_yes_35)

    print("  可视化图表已保存")

    # ==================================================================
    #  步骤 13: 灵敏度分析 (md §五)
    # ==================================================================
    print("\n" + "=" * 60)
    print("  步骤 13: 灵敏度分析")
    print("=" * 60)

    print("\n  --- 成本参数灵敏度 ---")
    sens_cost = run_cost_sensitivity(
        run_dispatch_and_evaluate,
        init_inv_30, capacity_30, safe_inv_30,
        pred_out_30, pred_in_30, dist_matrix_30, tau_matrix_30, station_ids_30,
        init_inv_35, capacity_35, safe_inv_35,
        pred_out_35, pred_in_35, dist_matrix_35, tau_matrix_35, station_ids_35,
        verbose=True
    )
    sens_cost.to_csv(os.path.join(RESULT_DIR, 'sensitivity_cost.csv'),
                     index=False, encoding='utf-8-sig')
    print(f"  成本灵敏度结果已保存")
    plot_sensitivity_lines(sens_cost)

    print("\n  --- rho 场景灵敏度 ---")
    sens_rho = run_rho_sensitivity(
        run_dispatch_and_evaluate,
        init_inv_30, capacity_30, safe_inv_30,
        pred_out_30, pred_in_30, dist_matrix_30, tau_matrix_30, station_ids_30,
        init_inv_35, capacity_35, safe_inv_35,
        pred_out_35, pred_in_35, dist_matrix_35, tau_matrix_35, station_ids_35,
        verbose=True
    )
    sens_rho.to_csv(os.path.join(RESULT_DIR, 'sensitivity_rho.csv'),
                    index=False, encoding='utf-8-sig')
    print(f"  rho 灵敏度结果已保存")
    plot_rho_comparison(sens_rho)

    # ==================================================================
    #  完成
    # ==================================================================
    print("\n" + "=" * 60)
    print("  所有步骤完成!")
    print("=" * 60)


if __name__ == '__main__':
    main()
