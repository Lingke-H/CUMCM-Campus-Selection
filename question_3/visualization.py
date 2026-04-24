"""
问题三：可视化模块
- 调度路线地图
- 库存轨迹对比图
- 费用构成堆叠柱状图
- 无法借还车次数对比图
- 用户需求率对比图
- 空桩风险热力图
"""
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from config import FIG_DIR, ALPHA, BETA, NUM_HOURS, NUM_STATIONS, R_TARGET

# 学术风格设置
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'


def plot_dispatch_route_map(stations_df, dispatch_plan, station_ids, save=True):
    """调度路线地图"""
    fig, ax = plt.subplots(figsize=(11, 8.5))

    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values
    caps = stations_df['总桩位数'].values

    # 底图: 站点散点
    ax.scatter(lons, lats, s=caps * 3, c='#B0B0B0', edgecolor='gray',
               linewidth=0.8, alpha=0.7, zorder=2)

    # 标注站点编号
    for i, sid in enumerate(station_ids):
        ax.annotate(sid, (lons[i], lats[i]), fontsize=6, ha='center', va='bottom',
                    xytext=(0, 4), textcoords='offset points', zorder=5)

    # 绘制调度路线
    colors = plt.cm.Set1(np.linspace(0, 1, max(len(dispatch_plan), 1)))
    for idx, task in enumerate(dispatch_plan):
        frm = task['from_station']
        to = task['to_station']
        qty = task['quantity']

        ax.annotate('', xy=(lons[to], lats[to]), xytext=(lons[frm], lats[frm]),
                    arrowprops=dict(arrowstyle='->', color=colors[idx],
                                   lw=1.5 + qty * 0.3, alpha=0.8),
                    zorder=3)

        mid_lon = (lons[frm] + lons[to]) / 2
        mid_lat = (lats[frm] + lats[to]) / 2
        ax.text(mid_lon, mid_lat, f'{qty}', fontsize=7, fontweight='bold',
                ha='center', va='center', color=colors[idx],
                bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.8),
                zorder=4)

    # 高亮调度起止站点
    involved_from = set(t['from_station'] for t in dispatch_plan)
    involved_to = set(t['to_station'] for t in dispatch_plan)
    for s in involved_from:
        ax.scatter(lons[s], lats[s], s=caps[s] * 5, c='#C8102E', edgecolor='black',
                   linewidth=1.2, zorder=5, marker='^')
    for s in involved_to:
        ax.scatter(lons[s], lats[s], s=caps[s] * 5, c='#005293', edgecolor='black',
                   linewidth=1.2, zorder=5, marker='v')

    ax.set_title('Dispatch Route Map (Problem 3)', fontsize=14, fontweight='bold', pad=12)
    ax.set_xlabel('Longitude', fontsize=11, fontweight='bold')
    ax.set_ylabel('Latitude', fontsize=11, fontweight='bold')
    ax.grid(True, linestyle='--', alpha=0.3)

    legend_elements = [
        plt.Line2D([0], [0], marker='^', color='w', markerfacecolor='#C8102E',
                   markersize=10, markeredgecolor='black', label='Source (surplus)'),
        plt.Line2D([0], [0], marker='v', color='w', markerfacecolor='#005293',
                   markersize=10, markeredgecolor='black', label='Destination (deficit)'),
    ]
    ax.legend(handles=legend_elements, loc='upper left', frameon=True, shadow=True)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, 'Fig_dispatch_route_map.png'), dpi=300, bbox_inches='tight')
    plt.show()


def plot_inventory_comparison(sim_no, sim_yes, station_indices, station_ids,
                              capacity, safe_inv, omega='A', save=True):
    """库存轨迹对比图 (选取若干代表站点, 1×N 横排紧凑布局)"""
    n_plots = min(len(station_indices), 3)  # 最多 3 个站点
    sel = station_indices[:n_plots]
    fig, axes = plt.subplots(1, n_plots, figsize=(5.2 * n_plots, 4.0), sharey=False)
    if n_plots == 1:
        axes = [axes]

    hours = np.arange(NUM_HOURS + 1)

    for ax, s_idx in zip(axes, sel):
        inv_no = sim_no[omega]['inv_history'][:, s_idx]
        inv_yes = sim_yes[omega]['inv_history'][:, s_idx]
        cap = capacity[s_idx]
        safe = safe_inv[s_idx]

        ax.plot(hours, inv_no, 'r--', linewidth=1.8, label='No Dispatch', alpha=0.8)
        ax.plot(hours, inv_yes, 'b-', linewidth=2.0, label='With Dispatch', alpha=0.9)
        ax.axhline(y=safe, color='orange', linestyle=':', linewidth=1.2,
                   label=f'Safety ({safe:.0f})')
        ax.axhline(y=cap, color='gray', linestyle='-.', linewidth=1.0,
                   label=f'Cap ({cap:.0f})')
        ax.axhline(y=0, color='gray', linestyle='-.', linewidth=1.0)

        ax.fill_between(hours, 0, safe, alpha=0.06, color='orange')
        ax.set_xlabel('Hour', fontsize=10, fontweight='bold')
        ax.set_title(f'{station_ids[s_idx]} (C={cap:.0f})',
                     fontsize=11, fontweight='bold')
        ax.set_ylim(-1, cap + 3)
        ax.set_xticks(range(0, 25, 4))
        ax.grid(True, linestyle='--', alpha=0.3)

    axes[0].set_ylabel('Inventory', fontsize=10, fontweight='bold')
    # 共用图例放最后一个子图
    axes[-1].legend(fontsize=8, loc='upper right', frameon=True)

    plt.suptitle(f'Inventory Trajectory Comparison (Order: {omega})',
                 fontsize=13, fontweight='bold', y=1.02)
    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, f'Fig_inventory_comparison_{omega}.png'),
                    dpi=300, bbox_inches='tight')
    plt.show()


def plot_cost_breakdown(metrics_no, metrics_yes, save=True):
    """费用构成对比图——双面板: 左侧调度成本(小量级), 右侧惩罚成本(大量级)"""
    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(11, 5),
                                             gridspec_kw={'width_ratios': [1, 1.4]})

    color_no = '#C8102E'
    color_yes = '#005293'
    width = 0.35

    # ---- 左面板: 调度成本 (仅优化调度有值) ----
    cat_left = ['Transport\nCost', 'Move\nCost']
    no_left = [0, 0]
    yes_left = [metrics_yes['transport_cost'], metrics_yes['move_cost']]
    x_l = np.arange(len(cat_left))

    bars_l1 = ax_left.bar(x_l - width/2, no_left, width, label='No Dispatch',
                          color=color_no, alpha=0.8, edgecolor='black', linewidth=0.8)
    bars_l2 = ax_left.bar(x_l + width/2, yes_left, width, label='With Dispatch',
                          color=color_yes, alpha=0.8, edgecolor='black', linewidth=0.8)
    for bar in bars_l2:
        h = bar.get_height()
        if h > 0:
            ax_left.text(bar.get_x() + bar.get_width()/2, h, f'{h:.0f}',
                         ha='center', va='bottom', fontsize=10, fontweight='bold')
    ax_left.set_ylabel('Cost (CNY)', fontsize=11, fontweight='bold')
    ax_left.set_title('Dispatch Cost', fontsize=12, fontweight='bold')
    ax_left.set_xticks(x_l)
    ax_left.set_xticklabels(cat_left, fontsize=10)
    ax_left.set_ylim(0, max(yes_left) * 1.35)
    ax_left.legend(fontsize=9, frameon=True, loc='upper left')
    ax_left.grid(axis='y', linestyle='--', alpha=0.3)
    # 小计注释
    ax_left.text(0.95, 0.92, f'Subtotal: {sum(yes_left):.0f}',
                 transform=ax_left.transAxes, ha='right', va='top', fontsize=9,
                 bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))

    # ---- 右面板: 惩罚成本 ----
    cat_right = ['Full-Dock\nPenalty', 'Empty-Dock\nPenalty']
    no_right = [metrics_no['cons_penalty_full'], metrics_no['cons_penalty_empty']]
    yes_right = [metrics_yes['cons_penalty_full'], metrics_yes['cons_penalty_empty']]
    x_r = np.arange(len(cat_right))

    bars_r1 = ax_right.bar(x_r - width/2, no_right, width, label='No Dispatch',
                           color=color_no, alpha=0.8, edgecolor='black', linewidth=0.8)
    bars_r2 = ax_right.bar(x_r + width/2, yes_right, width, label='With Dispatch',
                           color=color_yes, alpha=0.8, edgecolor='black', linewidth=0.8)
    for bar in bars_r1:
        h = bar.get_height()
        if h > 0:
            ax_right.text(bar.get_x() + bar.get_width()/2, h, f'{h:.0f}',
                          ha='center', va='bottom', fontsize=10)
    for bar in bars_r2:
        h = bar.get_height()
        if h > 0:
            ax_right.text(bar.get_x() + bar.get_width()/2, h, f'{h:.0f}',
                          ha='center', va='bottom', fontsize=10)
    # 差值标注
    for i in range(len(cat_right)):
        diff = no_right[i] - yes_right[i]
        if diff > 0:
            y_pos = max(no_right[i], yes_right[i]) * 1.06
            ax_right.annotate(f'$\\downarrow${diff:.0f}',
                              xy=(x_r[i], y_pos), ha='center', fontsize=9,
                              color='#2E7D32', fontweight='bold')

    ax_right.set_ylabel('Cost (CNY)', fontsize=11, fontweight='bold')
    ax_right.set_title('Penalty Cost', fontsize=12, fontweight='bold')
    ax_right.set_xticks(x_r)
    ax_right.set_xticklabels(cat_right, fontsize=10)
    ax_right.legend(fontsize=9, frameon=True, loc='upper left')
    ax_right.grid(axis='y', linestyle='--', alpha=0.3)

    # 总费用注释
    total_no = sum(no_right)
    total_yes = sum(yes_left) + sum(yes_right)
    ax_right.text(0.95, 0.92,
                  f'Total (No Disp.): {total_no:.0f}\nTotal (Disp.): {total_yes:.0f}\n'
                  f'Net saving: {total_no - total_yes:.0f}',
                  transform=ax_right.transAxes, ha='right', va='top', fontsize=9,
                  bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))

    plt.suptitle('Daily Cost Breakdown: No Dispatch vs. Optimized Dispatch',
                 fontsize=13, fontweight='bold', y=1.01)
    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, 'Fig_cost_breakdown.png'), dpi=300, bbox_inches='tight')
    plt.show()


def plot_failure_comparison(metrics_no, metrics_yes, save=True):
    """无法借还车次数对比图"""
    fig, ax = plt.subplots(figsize=(8, 5))

    categories = ['Cannot\nBorrow', 'Cannot\nReturn', 'Total\nFailures']

    no_vals = [metrics_no['cons_L_out'], metrics_no['cons_L_in'],
               metrics_no['cons_L_out'] + metrics_no['cons_L_in']]
    yes_vals = [metrics_yes['cons_L_out'], metrics_yes['cons_L_in'],
                metrics_yes['cons_L_out'] + metrics_yes['cons_L_in']]

    x = np.arange(len(categories))
    width = 0.35

    bars1 = ax.bar(x - width/2, no_vals, width, label='No Dispatch',
                   color='#C8102E', alpha=0.8, edgecolor='black', linewidth=0.8)
    bars2 = ax.bar(x + width/2, yes_vals, width, label='With Dispatch',
                   color='#005293', alpha=0.8, edgecolor='black', linewidth=0.8)

    for bar in bars1:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width()/2, h, f'{h:.0f}',
                    ha='center', va='bottom', fontsize=10)
    for bar in bars2:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width()/2, h, f'{h:.0f}',
                    ha='center', va='bottom', fontsize=10)

    ax.set_ylabel('Count', fontsize=12, fontweight='bold')
    ax.set_title('Service Failures: No Dispatch vs. Optimized Dispatch',
                 fontsize=13, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=11)
    ax.legend(fontsize=11, frameon=True, shadow=True)
    ax.grid(axis='y', linestyle='--', alpha=0.3)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, 'Fig_failure_comparison.png'), dpi=300, bbox_inches='tight')
    plt.show()


def plot_service_rate_comparison(metrics_no, metrics_yes, save=True):
    """用户需求率对比图"""
    fig, ax = plt.subplots(figsize=(8, 5))

    categories = ['Overall\nService Rate', 'Borrow\nRate', 'Return\nRate']

    no_vals = [
        metrics_no['cons_service_rate'],
        min(metrics_no['A_borrow_rate'], metrics_no['B_borrow_rate']),
        min(metrics_no['A_return_rate'], metrics_no['B_return_rate']),
    ]
    yes_vals = [
        metrics_yes['cons_service_rate'],
        min(metrics_yes['A_borrow_rate'], metrics_yes['B_borrow_rate']),
        min(metrics_yes['A_return_rate'], metrics_yes['B_return_rate']),
    ]

    x = np.arange(len(categories))
    width = 0.35

    bars1 = ax.bar(x - width/2, no_vals, width, label='No Dispatch',
                   color='#C8102E', alpha=0.8, edgecolor='black', linewidth=0.8)
    bars2 = ax.bar(x + width/2, yes_vals, width, label='With Dispatch',
                   color='#005293', alpha=0.8, edgecolor='black', linewidth=0.8)

    for bar in bars1:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, h, f'{h:.1f}%',
                ha='center', va='bottom', fontsize=9)
    for bar in bars2:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, h, f'{h:.1f}%',
                ha='center', va='bottom', fontsize=9)

    ax.set_ylabel('Service Rate (%)', fontsize=12, fontweight='bold')
    ax.set_title('User Service Rate: No Dispatch vs. Optimized Dispatch',
                 fontsize=13, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=11)
    ax.set_ylim(0, 110)
    ax.legend(fontsize=11, frameon=True, shadow=True)
    ax.grid(axis='y', linestyle='--', alpha=0.3)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, 'Fig_service_rate_comparison.png'), dpi=300, bbox_inches='tight')
    plt.show()


def plot_empty_risk_heatmap(sim_no, sim_yes, station_ids, safe_inv, omega='A', save=True):
    """空桩风险热力图"""
    fig, axes = plt.subplots(1, 2, figsize=(16, 8), sharey=True)

    for ax, sim, title in zip(axes, [sim_no, sim_yes], ['No Dispatch', 'With Dispatch']):
        E = sim[omega]['E']  # (24, 30)
        im = ax.imshow(E.T, aspect='auto', cmap='YlOrRd', interpolation='nearest',
                       extent=[0, NUM_HOURS, NUM_STATIONS - 0.5, -0.5])
        ax.set_xlabel('Hour', fontsize=11, fontweight='bold')
        ax.set_title(f'Empty-Dock Risk ({title}, Order {omega})',
                     fontsize=12, fontweight='bold')
        ax.set_xticks(range(0, 25, 2))

        cbar = plt.colorbar(im, ax=ax, shrink=0.8)
        cbar.set_label('Gap below safety stock', fontsize=10)

    axes[0].set_ylabel('Station Index', fontsize=11, fontweight='bold')
    axes[0].set_yticks(range(NUM_STATIONS))
    axes[0].set_yticklabels([f'{sid}' for sid in station_ids], fontsize=7)

    plt.suptitle('Empty-Dock Risk Heatmap Comparison', fontsize=14, fontweight='bold')
    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, f'Fig_empty_risk_heatmap_{omega}.png'),
                    dpi=300, bbox_inches='tight')
    plt.show()


def plot_gantt_chart(dispatch_plan, station_ids, save=True):
    """调度任务甘特图"""
    if not dispatch_plan:
        print("[可视化] 无调度任务, 跳过甘特图")
        return

    fig, ax = plt.subplots(figsize=(12, max(4, len(dispatch_plan) * 0.6 + 1)))

    colors = plt.cm.Set2(np.linspace(0, 1, len(dispatch_plan)))

    for i, task in enumerate(dispatch_plan):
        dep_h = task['depart_hour']
        arr_h = task['arrive_hour']
        frm = station_ids[task['from_station']]
        to = station_ids[task['to_station']]
        qty = task['quantity']

        # 空驶段
        if task.get('tau_empty', 0) > 0:
            ax.barh(i, task['tau_empty'], left=dep_h - task['tau_empty'],
                    height=0.5, color='lightgray', edgecolor='black', linewidth=0.5,
                    alpha=0.6)

        # 运输段
        ax.barh(i, arr_h - dep_h, left=dep_h, height=0.5,
                color=colors[i], edgecolor='black', linewidth=0.8, alpha=0.85)

        ax.text(dep_h + (arr_h - dep_h) / 2, i,
                f'{frm}→{to} ({qty})', ha='center', va='center',
                fontsize=8, fontweight='bold')

    ax.set_xlabel('Hour', fontsize=11, fontweight='bold')
    ax.set_ylabel('Task', fontsize=11, fontweight='bold')
    ax.set_title('Dispatch Schedule Gantt Chart', fontsize=13, fontweight='bold', pad=12)
    ax.set_xlim(5, 23)
    ax.set_xticks(range(6, 23))
    ax.set_yticks(range(len(dispatch_plan)))
    ax.set_yticklabels([f'Task {i+1}' for i in range(len(dispatch_plan))], fontsize=9)
    ax.grid(axis='x', linestyle='--', alpha=0.3)
    ax.axvline(x=6, color='green', linestyle='--', linewidth=1.2, label='Window Start (6:00)')
    ax.axvline(x=22, color='red', linestyle='--', linewidth=1.2, label='Window End (22:00)')
    ax.legend(fontsize=9, loc='lower right', frameon=True)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(FIG_DIR, 'Fig_gantt_chart.png'), dpi=300, bbox_inches='tight')
    plt.show()
