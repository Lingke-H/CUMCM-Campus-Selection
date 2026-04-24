"""
问题三：库存演化仿真模块
- 无调度库存演化 (情形A: 借出先 / 情形B: 归还先)
- 有调度库存演化
"""
import numpy as np
from config import ALPHA, BETA, NUM_HOURS, NUM_STATIONS


def simulate_no_dispatch(init_inv, capacity, safe_inv, pred_out, pred_in):
    """
    无调度库存演化 (同时计算情形A和情形B)

    参数:
        init_inv  : (30,) 初始库存
        capacity  : (30,) 总桩位数
        safe_inv  : (30,) 安全库存线
        pred_out  : (24,30) 预测借出请求量
        pred_in   : (24,30) 预测归还请求量

    返回: dict, 包含两种顺序下的所有指标
    """
    n = NUM_STATIONS
    results = {}

    for omega in ['A', 'B']:
        inv = init_inv.copy().astype(float)
        inv_history = np.zeros((NUM_HOURS + 1, n))
        inv_history[0] = inv.copy()

        L_out = np.zeros((NUM_HOURS, n))  # 无法借车次数
        L_in = np.zeros((NUM_HOURS, n))   # 无法还车次数
        E = np.zeros((NUM_HOURS, n))      # 空桩风险缺口
        F = np.zeros((NUM_HOURS, n))      # 满桩风险缺口

        for h in range(NUM_HOURS):
            x_out = pred_out[h].astype(float)
            x_in = pred_in[h].astype(float)

            if omega == 'A':
                # 借出先发生
                s_out = np.minimum(inv, x_out)
                l_out = np.maximum(0, x_out - inv)
                inv_mid = inv - s_out

                s_in = np.minimum(capacity - inv_mid, x_in)
                l_in = np.maximum(0, x_in - (capacity - inv_mid))
                inv_next = inv_mid + s_in
            else:
                # 归还先发生
                s_in = np.minimum(capacity - inv, x_in)
                l_in = np.maximum(0, x_in - (capacity - inv))
                inv_mid = inv + s_in

                s_out = np.minimum(inv_mid, x_out)
                l_out = np.maximum(0, x_out - inv_mid)
                inv_next = inv_mid - s_out

            L_out[h] = l_out
            L_in[h] = l_in
            E[h] = np.maximum(0, safe_inv - inv_next)
            F[h] = l_in  # 满桩风险缺口 = 无法还车次数

            inv = inv_next.copy()
            inv_history[h + 1] = inv.copy()

        results[omega] = {
            'inv_history': inv_history,
            'L_out': L_out,
            'L_in': L_in,
            'E': E,
            'F': F,
        }

    return results


def simulate_with_dispatch(init_inv, capacity, safe_inv, pred_out, pred_in,
                           dispatch_plan, dist_matrix, tau_matrix):
    """
    有调度库存演化 (同时计算情形A和情形B)

    参数:
        dispatch_plan : list of dict, 每项包含:
            'depart_hour': int, 出发时间
            'from_station': int, 出发站点索引
            'to_station': int, 目标站点索引
            'quantity': int, 调度车辆数
            'arrive_hour': int, 到达生效时间
        其余参数同 simulate_no_dispatch

    返回: dict, 与 simulate_no_dispatch 格式相同, 额外包含运输/搬运成本
    """
    from config import C_KM, C_MOVE
    n = NUM_STATIONS
    results = {}

    # 预计算每小时各站点的调入量 A_{h,s}
    # A_{h,s} = sum over dispatches where arrive_hour == h
    A = np.zeros((NUM_HOURS + 1, n))
    # 预计算每小时各站点的调出量 (出发时从站点装走的车辆)
    D_out = np.zeros((NUM_HOURS, n))

    for task in dispatch_plan:
        arr_h = task['arrive_hour']
        dep_h = task['depart_hour']
        frm = task['from_station']
        to = task['to_station']
        qty = task['quantity']
        if 0 <= arr_h <= NUM_HOURS:
            A[arr_h, to] += qty
        D_out[dep_h, frm] += qty

    # 运输成本和搬运成本 (含空驶距离)
    total_km_cost = 0.0
    total_move_cost = 0.0
    for task in dispatch_plan:
        d_loaded = dist_matrix[task['from_station'], task['to_station']]
        d_empty = task.get('empty_distance', 0.0)
        total_km_cost += C_KM * (d_loaded + d_empty)
        total_move_cost += C_MOVE * task['quantity']

    for omega in ['A', 'B']:
        inv = init_inv.copy().astype(float)
        inv_history = np.zeros((NUM_HOURS + 1, n))
        inv_history[0] = inv.copy()

        L_out = np.zeros((NUM_HOURS, n))
        L_in = np.zeros((NUM_HOURS, n))
        E = np.zeros((NUM_HOURS, n))
        F = np.zeros((NUM_HOURS, n))

        for h in range(NUM_HOURS):
            # 调入车辆先于用户请求生效
            inv_pre = inv + A[h]
            inv_pre = np.minimum(inv_pre, capacity)  # 安全截断
            inv_pre = np.maximum(inv_pre, 0)

            x_out = pred_out[h].astype(float)
            x_in = pred_in[h].astype(float)

            if omega == 'A':
                s_out = np.minimum(inv_pre, x_out)
                l_out = np.maximum(0, x_out - inv_pre)
                inv_mid = inv_pre - s_out
                s_in = np.minimum(capacity - inv_mid, x_in)
                l_in = np.maximum(0, x_in - (capacity - inv_mid))
                inv_after_user = inv_mid + s_in
            else:
                s_in = np.minimum(capacity - inv_pre, x_in)
                l_in = np.maximum(0, x_in - (capacity - inv_pre))
                inv_mid = inv_pre + s_in
                s_out = np.minimum(inv_mid, x_out)
                l_out = np.maximum(0, x_out - inv_mid)
                inv_after_user = inv_mid - s_out

            # 调出量在用户请求之后发生
            inv_next = inv_after_user - D_out[h]
            inv_next = np.maximum(inv_next, 0)  # 安全截断

            L_out[h] = l_out
            L_in[h] = l_in
            E[h] = np.maximum(0, safe_inv - inv_next)
            F[h] = l_in

            inv = inv_next.copy()
            inv_history[h + 1] = inv.copy()

        results[omega] = {
            'inv_history': inv_history,
            'L_out': L_out,
            'L_in': L_in,
            'E': E,
            'F': F,
        }

    results['transport_cost'] = total_km_cost
    results['move_cost'] = total_move_cost

    return results


def compute_metrics(sim_results, pred_out, pred_in, dist_matrix=None, dispatch_plan=None):
    """
    根据仿真结果计算各项评价指标

    返回: dict, 包含各项指标 (取两种顺序的保守值)
    """
    from config import C_KM, C_MOVE

    metrics = {}

    for omega in ['A', 'B']:
        r = sim_results[omega]
        prefix = f'{omega}_'

        penalty_full = ALPHA * r['F'].sum()
        penalty_empty = BETA * r['E'].sum()

        total_l_out = r['L_out'].sum()
        total_l_in = r['L_in'].sum()
        total_fail = total_l_out + total_l_in

        total_request = pred_out.sum() + pred_in.sum()
        service_rate = (1 - total_fail / total_request) * 100 if total_request > 0 else 100.0

        borrow_rate = (1 - total_l_out / pred_out.sum()) * 100 if pred_out.sum() > 0 else 100.0
        return_rate = (1 - total_l_in / pred_in.sum()) * 100 if pred_in.sum() > 0 else 100.0

        metrics[prefix + 'penalty_full'] = penalty_full
        metrics[prefix + 'penalty_empty'] = penalty_empty
        metrics[prefix + 'penalty_total'] = penalty_full + penalty_empty
        metrics[prefix + 'L_out'] = total_l_out
        metrics[prefix + 'L_in'] = total_l_in
        metrics[prefix + 'total_fail'] = total_fail
        metrics[prefix + 'service_rate'] = service_rate
        metrics[prefix + 'borrow_rate'] = borrow_rate
        metrics[prefix + 'return_rate'] = return_rate

        # 空桩/满桩发生的站点-小时次数
        metrics[prefix + 'empty_events'] = int((r['E'] > 0).sum())
        metrics[prefix + 'full_events'] = int((r['F'] > 0).sum())

    # 运输和搬运成本
    transport_cost = sim_results.get('transport_cost', 0.0)
    move_cost = sim_results.get('move_cost', 0.0)
    metrics['transport_cost'] = transport_cost
    metrics['move_cost'] = move_cost

    # 保守值: 按 md §五.5, 在 (h,s) 层级取 element-wise max 后求和
    # E_{h,s} >= max(E^A, E^B),  F_{h,s} >= max(F^A, F^B)
    cons_E = np.maximum(sim_results['A']['E'], sim_results['B']['E'])
    cons_F = np.maximum(sim_results['A']['F'], sim_results['B']['F'])
    metrics['cons_penalty_full'] = ALPHA * cons_F.sum()
    metrics['cons_penalty_empty'] = BETA * cons_E.sum()
    metrics['cons_penalty'] = metrics['cons_penalty_full'] + metrics['cons_penalty_empty']
    metrics['cons_total_cost'] = transport_cost + move_cost + metrics['cons_penalty']

    # 保守失败次数: element-wise max
    cons_L_out = np.maximum(sim_results['A']['L_out'], sim_results['B']['L_out'])
    cons_L_in = np.maximum(sim_results['A']['L_in'], sim_results['B']['L_in'])
    metrics['cons_L_out'] = cons_L_out.sum()
    metrics['cons_L_in'] = cons_L_in.sum()
    cons_total_fail = metrics['cons_L_out'] + metrics['cons_L_in']
    total_request = pred_out.sum() + pred_in.sum()
    metrics['cons_service_rate'] = (1 - cons_total_fail / total_request) * 100 if total_request > 0 else 100.0

    return metrics


def print_metrics(metrics, label=""):
    """打印评价指标"""
    print(f"\n{'=' * 60}")
    print(f"  评价指标: {label}")
    print(f"{'=' * 60}")
    print(f"  运输成本:         {metrics['transport_cost']:>10.2f} 元")
    print(f"  搬运成本:         {metrics['move_cost']:>10.2f} 元")
    print(f"  满桩惩罚(保守):   {metrics['cons_penalty_full']:>10.2f} 元")
    print(f"  空桩惩罚(保守):   {metrics['cons_penalty_empty']:>10.2f} 元")
    print(f"  惩罚成本(保守):   {metrics['cons_penalty']:>10.2f} 元")
    print(f"  日总费用(保守):   {metrics['cons_total_cost']:>10.2f} 元")
    print(f"  {'─' * 56}")
    print(f"  无法借车次数(保守): {metrics['cons_L_out']:>8.0f}")
    print(f"  无法还车次数(保守): {metrics['cons_L_in']:>8.0f}")
    print(f"  空桩事件数(A/B):   {metrics['A_empty_events']:>4d} / {metrics['B_empty_events']:>4d}")
    print(f"  满桩事件数(A/B):   {metrics['A_full_events']:>4d} / {metrics['B_full_events']:>4d}")
    print(f"  用户需求率(保守):  {metrics['cons_service_rate']:>8.2f}%")
    print(f"  借车需求率(A/B):   {metrics['A_borrow_rate']:.2f}% / {metrics['B_borrow_rate']:.2f}%")
    print(f"  还车需求率(A/B):   {metrics['A_return_rate']:.2f}% / {metrics['B_return_rate']:.2f}%")
    print(f"{'=' * 60}")
