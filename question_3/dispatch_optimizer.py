"""
问题三：滚动求解调度优化器
按照 solution_for_task_3.md 第五节编程指导实现
"""
import numpy as np
from config import (Q, C_KM, C_MOVE, ALPHA, BETA, R_TARGET,
                    T_START, T_END, NUM_STATIONS, NUM_HOURS)


def _forward_simulate_inventory(inv, capacity, safe_inv, pred_out, pred_in,
                                h_start, h_end):
    """
    从 h_start 到 h_end, 在无新增调度情况下前向仿真库存 (取保守口径)
    返回: inv_trajectory (h_end - h_start + 1, n), penalty_sum
    """
    n = len(inv)
    horizon = h_end - h_start
    inv_traj = np.zeros((horizon + 1, n))
    inv_cur = inv.copy()
    inv_traj[0] = inv_cur.copy()
    total_penalty = 0.0

    for t in range(horizon):
        h = h_start + t
        if h >= NUM_HOURS:
            inv_traj[t + 1] = inv_cur.copy()
            continue

        x_out = pred_out[h].astype(float)
        x_in = pred_in[h].astype(float)

        # 情形A: 借出先
        s_out_a = np.minimum(inv_cur, x_out)
        mid_a = inv_cur - s_out_a
        s_in_a = np.minimum(capacity - mid_a, x_in)
        l_in_a = np.maximum(0, x_in - (capacity - mid_a))
        next_a = mid_a + s_in_a

        # 情形B: 归还先
        s_in_b = np.minimum(capacity - inv_cur, x_in)
        l_in_b = np.maximum(0, x_in - (capacity - inv_cur))
        mid_b = inv_cur + s_in_b
        s_out_b = np.minimum(mid_b, x_out)
        next_b = mid_b - s_out_b

        # 取保守库存 (取两者中风险更大的)
        inv_next = np.minimum(next_a, next_b)  # 保守: 取较低库存
        inv_next = np.maximum(inv_next, 0)

        # 保守惩罚
        e_a = np.maximum(0, safe_inv - next_a)
        e_b = np.maximum(0, safe_inv - next_b)
        f_a = l_in_a
        f_b = l_in_b
        penalty = ALPHA * np.maximum(f_a, f_b).sum() + BETA * np.maximum(e_a, e_b).sum()
        total_penalty += penalty

        inv_cur = inv_next.copy()
        inv_traj[t + 1] = inv_cur.copy()

    return inv_traj, total_penalty


def _compute_station_status(inv, capacity, safe_inv, pred_out, pred_in,
                            h_current, look_ahead=4):
    """
    识别短缺站点和盈余站点

    返回:
        deficit  : (n,) 各站点的短缺量 Δ^-
        surplus  : (n,) 各站点的盈余量 Δ^+
        future_inv : (n,) 未来前瞻窗口结束时的预计库存
    """
    n = len(inv)
    target_inv = R_TARGET * capacity

    h_end = min(h_current + look_ahead, NUM_HOURS)
    inv_traj, _ = _forward_simulate_inventory(
        inv, capacity, safe_inv, pred_out, pred_in, h_current, h_end
    )

    # 取前瞻窗口内最低库存作为短缺判断依据
    min_inv = inv_traj.min(axis=0)
    future_inv = inv_traj[-1]

    deficit = np.maximum(0, target_inv - min_inv)
    surplus = np.maximum(0, future_inv - target_inv)

    return deficit, surplus, future_inv


def _estimate_penalty_reduction(inv, capacity, safe_inv, pred_out, pred_in,
                                h_current, from_s, to_s, qty, tau,
                                look_ahead=4):
    """
    估算执行一次调度后的惩罚减少量 (预计收益)
    """
    n = len(inv)
    h_end = min(h_current + look_ahead, NUM_HOURS)

    # 不执行调度的惩罚
    _, penalty_before = _forward_simulate_inventory(
        inv, capacity, safe_inv, pred_out, pred_in, h_current, h_end
    )

    # 执行调度后的惩罚
    inv_after = inv.copy()
    inv_after[from_s] -= qty  # 立即从出发站调出
    inv_after[from_s] = max(0, inv_after[from_s])

    # 调入在 tau 小时后生效, 简化处理: 在仿真中修改对应时刻
    # 这里用简化近似: 直接修改初始库存
    if tau <= look_ahead:
        inv_after[to_s] = min(capacity[to_s], inv_after[to_s] + qty)

    _, penalty_after = _forward_simulate_inventory(
        inv_after, capacity, safe_inv, pred_out, pred_in, h_current, h_end
    )

    return penalty_before - penalty_after


def rolling_dispatch(init_inv, capacity, safe_inv, pred_out, pred_in,
                     dist_matrix, tau_matrix, station_ids,
                     look_ahead=4, verbose=True):
    """
    滚动求解调度优化器 (单车)

    参数:
        init_inv   : (30,) 初始库存
        capacity   : (30,) 总桩位数
        safe_inv   : (30,) 安全库存线
        pred_out   : (24,30) 预测借出请求量
        pred_in    : (24,30) 预测归还请求量
        dist_matrix: (30,30) 距离矩阵
        tau_matrix : (30,30) 运输时间矩阵
        station_ids: list[str] 站点编号列表
        look_ahead : int, 前瞻窗口 (小时数)
        verbose    : bool

    返回:
        dispatch_plan : list of dict
    """
    n = NUM_STATIONS
    target_inv = R_TARGET * capacity

    dispatch_plan = []
    vehicle_pos = None  # 车辆当前位置 (站点索引), None 表示未指定
    vehicle_busy_until = T_START  # 车辆忙碌到哪个整点

    if verbose:
        print(f"\n{'=' * 60}")
        print(f"  滚动求解调度优化 (单车, 前瞻={look_ahead}h)")
        print(f"{'=' * 60}")

    # 逐小时模拟库存演化 (用于跟踪当前库存作为调度决策基础)
    # 使用情形A的库存作为基准 (借出先发生, 对空桩风险更保守)
    inv_state = init_inv.copy().astype(float)

    for h in range(NUM_HOURS):
        # 先处理已到达的调度 (调入车辆在用户请求前生效)
        for task in dispatch_plan:
            if task['arrive_hour'] == h:
                inv_state[task['to_station']] = min(
                    capacity[task['to_station']],
                    inv_state[task['to_station']] + task['quantity']
                )

        # 如果在调度时间窗内且车辆空闲, 尝试调度
        if T_START <= h < T_END and h >= vehicle_busy_until:
            deficit, surplus, future_inv = _compute_station_status(
                inv_state, capacity, safe_inv, pred_out, pred_in, h, look_ahead
            )

            # 构造候选任务
            surplus_stations = np.where(surplus > 0)[0]
            deficit_stations = np.where(deficit > 0)[0]

            best_task = None
            best_net_benefit = 0

            for i in surplus_stations:
                for j in deficit_stations:
                    if i == j:
                        continue

                    # 运输时间
                    tau_ij = tau_matrix[i, j]

                    # 空驶时间和成本
                    if vehicle_pos is not None and vehicle_pos != i:
                        tau_empty = tau_matrix[vehicle_pos, i]
                        cost_empty = C_KM * dist_matrix[vehicle_pos, i]
                    else:
                        tau_empty = 0
                        cost_empty = 0.0

                    # 检查时间窗约束
                    actual_depart = h + tau_empty
                    arrive_hour = actual_depart + tau_ij
                    if arrive_hour > T_END:
                        continue
                    if actual_depart >= T_END:
                        continue

                    # 调度量: min(Q, Δ+_i, Δ-_j, I_{h,i})
                    # 按 md §五.4 公式, 最后一项为源站点当前库存
                    available = inv_state[i]
                    qty = int(min(Q, surplus[i], deficit[j], available))
                    if qty <= 0:
                        continue

                    # 执行成本
                    cost_transport = C_KM * dist_matrix[i, j]
                    cost_move = C_MOVE * qty
                    total_cost = cost_transport + cost_move + cost_empty

                    # 预计收益 (惩罚减少量)
                    benefit = _estimate_penalty_reduction(
                        inv_state, capacity, safe_inv, pred_out, pred_in,
                        h, i, j, qty, tau_ij, look_ahead
                    )

                    net_benefit = benefit - total_cost

                    if net_benefit > best_net_benefit:
                        best_net_benefit = net_benefit
                        best_task = {
                            'depart_hour': actual_depart,
                            'from_station': i,
                            'to_station': j,
                            'quantity': qty,
                            'arrive_hour': arrive_hour,
                            'distance': dist_matrix[i, j],
                            'empty_distance': dist_matrix[vehicle_pos, i] if vehicle_pos is not None and vehicle_pos != i else 0,
                            'transport_cost': cost_transport + cost_empty,
                            'move_cost': cost_move,
                            'benefit': benefit,
                            'net_benefit': net_benefit,
                            'tau_empty': tau_empty,
                        }

            if best_task is not None:
                dispatch_plan.append(best_task)
                # 更新车辆状态
                vehicle_pos = best_task['to_station']
                vehicle_busy_until = best_task['arrive_hour']

                if verbose:
                    frm_id = station_ids[best_task['from_station']]
                    to_id = station_ids[best_task['to_station']]
                    print(f"  h={best_task['depart_hour']:>2d}: "
                          f"{frm_id}→{to_id}  "
                          f"调{best_task['quantity']:>2d}辆  "
                          f"距离{best_task['distance']:.1f}km  "
                          f"到达h={best_task['arrive_hour']}  "
                          f"减少惩罚{best_task['benefit']:.1f}元")

        # 模拟用户请求对库存的影响 (使用情形A: 借出先)
        if h < NUM_HOURS:
            x_out = pred_out[h].astype(float)
            x_in = pred_in[h].astype(float)

            # 情形A: 借出先
            s_out = np.minimum(inv_state, x_out)
            inv_mid = inv_state - s_out
            s_in = np.minimum(capacity - inv_mid, x_in)
            inv_state = inv_mid + s_in
            inv_state = np.maximum(inv_state, 0)

        # 调出量在用户请求之后发生 (md §四.3)
        for task in dispatch_plan:
            if task['depart_hour'] == h:
                inv_state[task['from_station']] -= task['quantity']
                inv_state[task['from_station']] = max(0, inv_state[task['from_station']])

    if verbose:
        print(f"\n  共生成 {len(dispatch_plan)} 次调度任务")
        total_dist = sum(t['distance'] + t['empty_distance'] for t in dispatch_plan)
        total_bikes = sum(t['quantity'] for t in dispatch_plan)
        print(f"  总运输距离: {total_dist:.1f} km")
        print(f"  总调度车辆: {total_bikes} 辆")

    return dispatch_plan


def format_dispatch_table(dispatch_plan, station_ids):
    """
    将调度方案格式化为 DataFrame 输出表

    返回: pd.DataFrame
    """
    import pandas as pd

    rows = []
    for i, task in enumerate(dispatch_plan):
        rows.append({
            '序号': i + 1,
            '出发时间': f"{task['depart_hour']:02d}:00",
            '出发站点': station_ids[task['from_station']],
            '目标站点': station_ids[task['to_station']],
            '调度车辆数': task['quantity'],
            '直线距离(km)': round(task['distance'], 2),
            '空驶距离(km)': round(task['empty_distance'], 2),
            '运输时间(h)': task['arrive_hour'] - task['depart_hour'],
            '到达生效时间': f"{task['arrive_hour']:02d}:00",
            '运输成本(元)': round(task['transport_cost'], 2),
            '搬运成本(元)': round(task['move_cost'], 2),
            '预计减少惩罚(元)': round(task.get('benefit', task['net_benefit']), 2),
        })

    return pd.DataFrame(rows)
