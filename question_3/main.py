"""
问题三：主运行脚本
严格按照 solution_for_task_3.md 第五节流程执行:
  1. 数据预处理与预测输入生成
  2. 无调度基准仿真
  3. 滚动求解调度优化
  4. 有调度全日仿真
  5. 双层评价 (预测输入 + 真实数据事后检验)
  6. 可视化与结果输出
"""
import os
import numpy as np
import pandas as pd

from config import (RESULT_DIR, FIG_DIR, DISPATCH_DAY, NUM_STATIONS,
                    R_TARGET, T_START, T_END)
from data_loader import load_all_data, build_prediction_input, get_real_data
from simulation import (simulate_no_dispatch, simulate_with_dispatch,
                        compute_metrics, print_metrics)
from dispatch_optimizer import rolling_dispatch, format_dispatch_table
from visualization import (plot_dispatch_route_map, plot_inventory_comparison,
                           plot_cost_breakdown, plot_failure_comparison,
                           plot_service_rate_comparison, plot_empty_risk_heatmap,
                           plot_gantt_chart)


def main():
    # ============================================================
    # 步骤 1: 数据预处理
    # ============================================================
    print("=" * 60)
    print("  步骤 1: 数据加载与预处理")
    print("=" * 60)

    (stations_df, records_df, capacity, init_inv, safe_inv,
     dist_matrix, tau_matrix, station_ids) = load_all_data()

    print(f"  站点数: {len(station_ids)}")
    print(f"  容量范围: [{capacity.min():.0f}, {capacity.max():.0f}]")
    print(f"  初始库存总量: {init_inv.sum():.0f}")
    print(f"  安全库存总量: {safe_inv.sum():.0f}")
    print(f"  距离矩阵: [{dist_matrix[dist_matrix > 0].min():.2f}, {dist_matrix.max():.2f}] km")
    print(f"  运输时间: [{tau_matrix[tau_matrix > 0].min()}, {tau_matrix.max()}] h")

    # ============================================================
    # 步骤 2: 生成调度输入 (问题二预测)
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 2: 生成第5天预测请求量 (问题二)")
    print("=" * 60)

    pred_out, pred_in = build_prediction_input(records_df, stations_df, station_ids)

    # ============================================================
    # 步骤 3: 无调度基准仿真
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 3: 无调度基准仿真")
    print("=" * 60)

    sim_no = simulate_no_dispatch(init_inv, capacity, safe_inv, pred_out, pred_in)
    metrics_no = compute_metrics(sim_no, pred_out, pred_in)
    print_metrics(metrics_no, "无调度方案 (预测输入)")

    # ============================================================
    # 步骤 4: 滚动求解调度优化
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 4: 滚动求解调度优化")
    print("=" * 60)

    dispatch_plan = rolling_dispatch(
        init_inv, capacity, safe_inv, pred_out, pred_in,
        dist_matrix, tau_matrix, station_ids, look_ahead=4, verbose=True
    )

    # 输出调度方案表格
    dispatch_df = format_dispatch_table(dispatch_plan, station_ids)
    print("\n调度方案表格:")
    print(dispatch_df.to_string(index=False))

    # 保存调度方案
    dispatch_df.to_csv(os.path.join(RESULT_DIR, 'dispatch_plan.csv'),
                       index=False, encoding='utf-8-sig')
    print(f"\n  调度方案已保存到 {RESULT_DIR}/dispatch_plan.csv")

    # ============================================================
    # 步骤 5: 有调度全日仿真
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 5: 有调度全日仿真")
    print("=" * 60)

    sim_yes = simulate_with_dispatch(
        init_inv, capacity, safe_inv, pred_out, pred_in,
        dispatch_plan, dist_matrix, tau_matrix
    )
    metrics_yes = compute_metrics(sim_yes, pred_out, pred_in,
                                  dist_matrix, dispatch_plan)
    print_metrics(metrics_yes, "优化调度方案 (预测输入)")

    # ============================================================
    # 步骤 6: 无调度 vs 有调度对比
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 6: 无调度 vs 有调度对比")
    print("=" * 60)

    cost_reduction = metrics_no['cons_total_cost'] - metrics_yes['cons_total_cost']
    rate_improvement = metrics_yes['cons_service_rate'] - metrics_no['cons_service_rate']
    fail_reduction = (metrics_no['cons_L_out'] + metrics_no['cons_L_in']) - \
                     (metrics_yes['cons_L_out'] + metrics_yes['cons_L_in'])

    print(f"  日总费用下降: {cost_reduction:.2f} 元 "
          f"({cost_reduction / metrics_no['cons_total_cost'] * 100:.1f}%)"
          if metrics_no['cons_total_cost'] > 0 else "  日总费用下降: N/A")
    print(f"  用户需求率提升: {rate_improvement:.2f} 百分点")
    print(f"  总失败次数减少: {fail_reduction:.0f} 次")

    # 保存对比结果
    comparison = pd.DataFrame({
        '指标': ['日总费用(元)', '运输成本(元)', '搬运成本(元)',
                '满桩惩罚(元)', '空桩惩罚(元)',
                '无法借车次数', '无法还车次数',
                '用户需求率(%)', '借车需求率(%)', '还车需求率(%)',
                '空桩事件数', '满桩事件数'],
        '无调度(保守)': [
            metrics_no['cons_total_cost'], 0, 0,
            metrics_no['cons_penalty_full'],
            metrics_no['cons_penalty_empty'],
            metrics_no['cons_L_out'], metrics_no['cons_L_in'],
            metrics_no['cons_service_rate'],
            min(metrics_no['A_borrow_rate'], metrics_no['B_borrow_rate']),
            min(metrics_no['A_return_rate'], metrics_no['B_return_rate']),
            max(metrics_no['A_empty_events'], metrics_no['B_empty_events']),
            max(metrics_no['A_full_events'], metrics_no['B_full_events']),
        ],
        '优化调度(保守)': [
            metrics_yes['cons_total_cost'],
            metrics_yes['transport_cost'], metrics_yes['move_cost'],
            metrics_yes['cons_penalty_full'],
            metrics_yes['cons_penalty_empty'],
            metrics_yes['cons_L_out'], metrics_yes['cons_L_in'],
            metrics_yes['cons_service_rate'],
            min(metrics_yes['A_borrow_rate'], metrics_yes['B_borrow_rate']),
            min(metrics_yes['A_return_rate'], metrics_yes['B_return_rate']),
            max(metrics_yes['A_empty_events'], metrics_yes['B_empty_events']),
            max(metrics_yes['A_full_events'], metrics_yes['B_full_events']),
        ],
    })
    comparison.to_csv(os.path.join(RESULT_DIR, 'comparison_pred.csv'),
                      index=False, encoding='utf-8-sig')
    print(f"\n  对比表已保存到 {RESULT_DIR}/comparison_pred.csv")

    # ============================================================
    # 步骤 7: 真实数据事后检验
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 7: 真实数据事后检验")
    print("=" * 60)

    real_out, real_in = get_real_data(records_df, station_ids)
    print(f"  第5天真实日总借出: {real_out.sum()}, 真实日总归还: {real_in.sum()}")

    # 无调度 + 真实数据
    sim_no_real = simulate_no_dispatch(init_inv, capacity, safe_inv, real_out, real_in)
    metrics_no_real = compute_metrics(sim_no_real, real_out, real_in)
    print_metrics(metrics_no_real, "无调度方案 (真实数据)")

    # 有调度 + 真实数据
    sim_yes_real = simulate_with_dispatch(
        init_inv, capacity, safe_inv, real_out, real_in,
        dispatch_plan, dist_matrix, tau_matrix
    )
    metrics_yes_real = compute_metrics(sim_yes_real, real_out, real_in,
                                       dist_matrix, dispatch_plan)
    print_metrics(metrics_yes_real, "优化调度方案 (真实数据)")

    # 保存事后检验对比
    comparison_real = pd.DataFrame({
        '指标': comparison['指标'],
        '无调度_真实(保守)': [
            metrics_no_real['cons_total_cost'], 0, 0,
            metrics_no_real['cons_penalty_full'],
            metrics_no_real['cons_penalty_empty'],
            metrics_no_real['cons_L_out'], metrics_no_real['cons_L_in'],
            metrics_no_real['cons_service_rate'],
            min(metrics_no_real['A_borrow_rate'], metrics_no_real['B_borrow_rate']),
            min(metrics_no_real['A_return_rate'], metrics_no_real['B_return_rate']),
            max(metrics_no_real['A_empty_events'], metrics_no_real['B_empty_events']),
            max(metrics_no_real['A_full_events'], metrics_no_real['B_full_events']),
        ],
        '优化调度_真实(保守)': [
            metrics_yes_real['cons_total_cost'],
            metrics_yes_real['transport_cost'], metrics_yes_real['move_cost'],
            metrics_yes_real['cons_penalty_full'],
            metrics_yes_real['cons_penalty_empty'],
            metrics_yes_real['cons_L_out'], metrics_yes_real['cons_L_in'],
            metrics_yes_real['cons_service_rate'],
            min(metrics_yes_real['A_borrow_rate'], metrics_yes_real['B_borrow_rate']),
            min(metrics_yes_real['A_return_rate'], metrics_yes_real['B_return_rate']),
            max(metrics_yes_real['A_empty_events'], metrics_yes_real['B_empty_events']),
            max(metrics_yes_real['A_full_events'], metrics_yes_real['B_full_events']),
        ],
    })
    comparison_real.to_csv(os.path.join(RESULT_DIR, 'comparison_real.csv'),
                           index=False, encoding='utf-8-sig')
    print(f"\n  事后检验对比表已保存到 {RESULT_DIR}/comparison_real.csv")

    # ============================================================
    # 步骤 8: 可视化
    # ============================================================
    print("\n" + "=" * 60)
    print("  步骤 8: 可视化")
    print("=" * 60)

    # 8.1 调度路线地图
    plot_dispatch_route_map(stations_df, dispatch_plan, station_ids)

    # 8.2 调度甘特图
    plot_gantt_chart(dispatch_plan, station_ids)

    # 8.3 库存轨迹对比 (选取 3 个代表站点: 典型目标站 + 典型源站 + 最高风险站)
    involved_to = set(t['to_station'] for t in dispatch_plan)
    involved_from = set(t['from_station'] for t in dispatch_plan)
    e_sum = sim_no['A']['E'].sum(axis=0) + sim_no['B']['E'].sum(axis=0)
    top_risk = int(np.argmax(e_sum))

    # 选 1 个目标站 + 1 个源站 + 1 个风险最高站 (去重)
    plot_stations = []
    if involved_to:
        plot_stations.append(next(iter(involved_to)))
    if involved_from:
        src = next(iter(involved_from))
        if src not in plot_stations:
            plot_stations.append(src)
    if top_risk not in plot_stations:
        plot_stations.append(top_risk)
    plot_stations = plot_stations[:3]

    if plot_stations:
        plot_inventory_comparison(sim_no, sim_yes, plot_stations, station_ids,
                                  capacity, safe_inv, omega='A')

    # 8.4 费用构成对比
    plot_cost_breakdown(metrics_no, metrics_yes)

    # 8.5 失败次数对比
    plot_failure_comparison(metrics_no, metrics_yes)

    # 8.6 用户需求率对比
    plot_service_rate_comparison(metrics_no, metrics_yes)

    # 8.7 空桩风险热力图
    plot_empty_risk_heatmap(sim_no, sim_yes, station_ids, safe_inv, omega='A')

    print("\n" + "=" * 60)
    print("  所有步骤完成!")
    print("=" * 60)


if __name__ == '__main__':
    main()
