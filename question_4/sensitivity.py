"""
问题四：灵敏度分析模块
按照 solution_for_task_4.md §五 实现:
  1. 成本参数单因素灵敏度 (c_km, c_move, alpha, beta)
  2. 新增站点方案参数灵敏度 (lambda, Gamma_max, d_min_new)
  3. rho 管理偏好灵敏度
"""
import numpy as np
import pandas as pd
import copy

from config import (SENSITIVITY_MULTIPLIERS, RHO_LOW, RHO_HIGH,
                    C_KM, C_MOVE, ALPHA, BETA, NUM_HOURS)


def run_cost_sensitivity(run_dispatch_fn, init_inv_30, capacity_30, safe_inv_30,
                         pred_out_30, pred_in_30, dist_30, tau_30, station_ids_30,
                         init_inv_35, capacity_35, safe_inv_35,
                         pred_out_35, pred_in_35, dist_35, tau_35, station_ids_35,
                         verbose=False):
    """
    成本参数单因素灵敏度分析 (md §五.2).
    每次只改变一个参数, 其余保持基准值.

    参数:
        run_dispatch_fn : 函数, 接受 (init_inv, capacity, safe_inv, pred_out, pred_in,
                          dist_matrix, tau_matrix, station_ids, cost_overrides, rho)
                          返回 metrics dict

    返回:
        results : pd.DataFrame
    """
    params_to_test = {
        'c_km': C_KM,
        'c_move': C_MOVE,
        'alpha': ALPHA,
        'beta': BETA,
    }

    records = []
    for param_name, base_val in params_to_test.items():
        for mult in SENSITIVITY_MULTIPLIERS:
            overrides = {param_name: base_val * mult}

            if verbose:
                print(f"  灵敏度: {param_name} × {mult:.1f} = {base_val * mult:.2f}")

            # 30 站点
            m30 = run_dispatch_fn(
                init_inv_30, capacity_30, safe_inv_30,
                pred_out_30, pred_in_30, dist_30, tau_30, station_ids_30,
                cost_overrides=overrides, rho=0
            )

            # 35 站点
            m35 = run_dispatch_fn(
                init_inv_35, capacity_35, safe_inv_35,
                pred_out_35, pred_in_35, dist_35, tau_35, station_ids_35,
                cost_overrides=overrides, rho=0
            )

            records.append({
                'param': param_name,
                'multiplier': mult,
                'value': base_val * mult,
                'cost_30': m30['cons_total_cost'],
                'cost_35': m35['cons_total_cost'],
                'penalty_30': m30['cons_penalty'],
                'penalty_35': m35['cons_penalty'],
                'sr_30': m30['cons_service_rate'],
                'sr_35': m35['cons_service_rate'],
                'delta_cost': m30['cons_total_cost'] - m35['cons_total_cost'],
                'delta_sr': m35['cons_service_rate'] - m30['cons_service_rate'],
            })

    return pd.DataFrame(records)


def run_rho_sensitivity(run_dispatch_fn, init_inv_30, capacity_30, safe_inv_30,
                        pred_out_30, pred_in_30, dist_30, tau_30, station_ids_30,
                        init_inv_35, capacity_35, safe_inv_35,
                        pred_out_35, pred_in_35, dist_35, tau_35, station_ids_35,
                        verbose=False):
    """
    rho 管理偏好灵敏度分析 (md §五.4).

    返回:
        results : pd.DataFrame
    """
    records = []
    for rho_val, label in [(0, 'baseline'), (RHO_LOW, 'rho_L'), (RHO_HIGH, 'rho_H')]:
        if verbose:
            print(f"  rho = {rho_val} ({label})")

        m30 = run_dispatch_fn(
            init_inv_30, capacity_30, safe_inv_30,
            pred_out_30, pred_in_30, dist_30, tau_30, station_ids_30,
            cost_overrides={}, rho=rho_val
        )
        m35 = run_dispatch_fn(
            init_inv_35, capacity_35, safe_inv_35,
            pred_out_35, pred_in_35, dist_35, tau_35, station_ids_35,
            cost_overrides={}, rho=rho_val
        )

        records.append({
            'rho': rho_val,
            'label': label,
            'cost_30': m30['cons_total_cost'],
            'cost_35': m35['cons_total_cost'],
            'penalty_30': m30['cons_penalty'],
            'penalty_35': m35['cons_penalty'],
            'sr_30': m30['cons_service_rate'],
            'sr_35': m35['cons_service_rate'],
            'delta_cost': m30['cons_total_cost'] - m35['cons_total_cost'],
            'delta_sr': m35['cons_service_rate'] - m30['cons_service_rate'],
        })

    return pd.DataFrame(records)
