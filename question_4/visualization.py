"""
问题四：可视化模块
按照 solution_for_task_4.md §六 实现:
  1. 原30站点 + 新增5站点空间分布图
  2. 新增前后总成本与需求满足率对比图
  3. 新增站点收益瀑布图
  4. 参数灵敏度折线图
  5. rho 场景对比图
"""
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from config import FIG_DIR

# 学术风格
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['axes.spines.top'] = True
plt.rcParams['axes.spines.right'] = True
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['xtick.direction'] = 'in'
plt.rcParams['ytick.direction'] = 'in'

COLORS = ['#005293', '#C8102E', '#009B77', '#FFB81C', '#5B2C6F', '#1ABC9C']


def plot_station_map(stations_df, selected_sites, station_ids, R=None, save=True):
    """
    原30站点 + 新增5站点空间分布图 (md §六 图1)
    """
    fig, ax = plt.subplots(figsize=(11, 8.5))

    lons = stations_df['经度'].values
    lats = stations_df['纬度'].values

    # 原站点: 大小与压力成正比
    if R is not None:
        sizes = 80 + 300 * R / max(R.max(), 1e-9)
    else:
        sizes = 120

    sc = ax.scatter(lons, lats, s=sizes, c='#005293', alpha=0.7, edgecolors='black',
                    linewidths=0.8, zorder=3, label='Original Stations (30)')

    for i, sid in enumerate(station_ids):
        ax.annotate(sid, (lons[i], lats[i]), fontsize=6, ha='center', va='bottom',
                    xytext=(0, 4), textcoords='offset points')

    # 新增站点
    for k, site in enumerate(selected_sites):
        cap = site.get('capacity', 30)
        ax.scatter(site['lon'], site['lat'], s=200, c='#C8102E', marker='*',
                   edgecolors='black', linewidths=0.8, zorder=5)
        ax.annotate(f"N{k+1}\n(C={cap})", (site['lon'], site['lat']),
                    fontsize=7, fontweight='bold', ha='center', va='bottom',
                    xytext=(0, 8), textcoords='offset points', color='#C8102E')

    ax.set_xlabel('Longitude', fontsize=12)
    ax.set_ylabel('Latitude', fontsize=12)
    ax.set_title('Station Network: Original 30 + New 5 Sites', fontsize=14, pad=12)

    legend_elements = [
        mpatches.Patch(facecolor='#005293', edgecolor='black', alpha=0.7,
                       label='Original (30)'),
        plt.Line2D([0], [0], marker='*', color='w', markerfacecolor='#C8102E',
                   markeredgecolor='black', markersize=14, label='New Sites (5)'),
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=10,
              framealpha=0.9, edgecolor='gray')

    plt.tight_layout()
    if save:
        fig.savefig(os.path.join(FIG_DIR, 'station_map_35.png'), dpi=200,
                    bbox_inches='tight')
        plt.close(fig)
    return fig


def plot_cost_comparison(metrics_30, metrics_35, save=True):
    """
    新增前后总成本与需求满足率对比图 (md §六 图4)
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # 费用堆叠柱状图
    categories = ['Transport', 'Move', 'Full-Dock\nPenalty', 'Empty-Dock\nPenalty']

    vals_30 = [
        metrics_30['transport_cost'], metrics_30['move_cost'],
        metrics_30['cons_penalty_full'], metrics_30['cons_penalty_empty'],
    ]
    vals_35 = [
        metrics_35['transport_cost'], metrics_35['move_cost'],
        metrics_35['cons_penalty_full'], metrics_35['cons_penalty_empty'],
    ]

    x = np.arange(len(categories))
    width = 0.35
    ax1.bar(x - width/2, vals_30, width, label='30 Stations',
            color='#C8102E', alpha=0.8, edgecolor='black', linewidth=0.8)
    ax1.bar(x + width/2, vals_35, width, label='35 Stations',
            color='#005293', alpha=0.8, edgecolor='black', linewidth=0.8)

    ax1.set_xticks(x)
    ax1.set_xticklabels(categories, fontsize=10)
    ax1.set_ylabel('Cost (CNY)', fontsize=12)
    ax1.set_title('Cost Breakdown Comparison', fontsize=13)
    ax1.legend(fontsize=10)
    ax1.grid(axis='y', alpha=0.3)

    # 需求率对比
    labels = ['Overall SR', 'Borrow SR', 'Return SR']
    sr_30 = [
        metrics_30['cons_service_rate'],
        min(metrics_30['A_borrow_rate'], metrics_30['B_borrow_rate']),
        min(metrics_30['A_return_rate'], metrics_30['B_return_rate']),
    ]
    sr_35 = [
        metrics_35['cons_service_rate'],
        min(metrics_35['A_borrow_rate'], metrics_35['B_borrow_rate']),
        min(metrics_35['A_return_rate'], metrics_35['B_return_rate']),
    ]

    x2 = np.arange(len(labels))
    ax2.bar(x2 - width/2, sr_30, width, label='30 Stations',
            color='#C8102E', alpha=0.8, edgecolor='black', linewidth=0.8)
    ax2.bar(x2 + width/2, sr_35, width, label='35 Stations',
            color='#005293', alpha=0.8, edgecolor='black', linewidth=0.8)

    ax2.set_xticks(x2)
    ax2.set_xticklabels(labels, fontsize=10)
    ax2.set_ylabel('Service Rate (%)', fontsize=12)
    ax2.set_title('Service Rate Comparison', fontsize=13)
    ax2.legend(fontsize=10)
    ax2.grid(axis='y', alpha=0.3)
    ax2.set_ylim(bottom=max(0, min(min(sr_30), min(sr_35)) - 3))

    plt.tight_layout()
    if save:
        fig.savefig(os.path.join(FIG_DIR, 'cost_comparison_30_vs_35.png'), dpi=200,
                    bbox_inches='tight')
        plt.close(fig)
    return fig


def plot_waterfall(metrics_30, metrics_35, save=True):
    """
    新增站点收益瀑布图 (md §六 图6)
    """
    fig, ax = plt.subplots(figsize=(10, 6))

    base = metrics_30['cons_total_cost']
    d_transport = metrics_35['transport_cost'] - metrics_30['transport_cost']
    d_move = metrics_35['move_cost'] - metrics_30['move_cost']
    d_penalty_full = metrics_35['cons_penalty_full'] - metrics_30['cons_penalty_full']
    d_penalty_empty = metrics_35['cons_penalty_empty'] - metrics_30['cons_penalty_empty']

    labels = ['30-Station\nTotal', 'Transport\nΔ', 'Move\nΔ',
              'Full-Dock\nPenalty Δ', 'Empty-Dock\nPenalty Δ', '35-Station\nTotal']
    values = [base, d_transport, d_move, d_penalty_full, d_penalty_empty,
              metrics_35['cons_total_cost']]

    # 计算瀑布图的底部和高度
    bottoms = [0]
    for i in range(1, 5):
        bottoms.append(bottoms[-1] + values[i - 1] if i == 1 else bottoms[-1] + values[i - 1])
    bottoms = [0, base, base + d_transport, base + d_transport + d_move,
               base + d_transport + d_move + d_penalty_full, 0]

    colors = ['#005293', '#C8102E' if d_transport > 0 else '#009B77',
              '#C8102E' if d_move > 0 else '#009B77',
              '#C8102E' if d_penalty_full > 0 else '#009B77',
              '#C8102E' if d_penalty_empty > 0 else '#009B77',
              '#005293']

    for i, (label, val, bottom, color) in enumerate(zip(labels, values, bottoms, colors)):
        ax.bar(i, abs(val), bottom=bottom if i in [0, 5] else min(bottom, bottom + val),
               color=color, alpha=0.8, edgecolor='black', linewidth=0.8)
        # 标注数值
        y_pos = (bottom + val / 2) if i in [0, 5] else (min(bottom, bottom + val) + abs(val) / 2)
        sign = '+' if val > 0 and i not in [0, 5] else ''
        ax.text(i, y_pos, f'{sign}{val:.0f}', ha='center', va='center',
                fontsize=9, fontweight='bold')

    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel('Cost (CNY)', fontsize=12)
    ax.set_title('Cost Waterfall: 30 → 35 Stations', fontsize=13, pad=12)
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    if save:
        fig.savefig(os.path.join(FIG_DIR, 'waterfall_30_to_35.png'), dpi=200,
                    bbox_inches='tight')
        plt.close(fig)
    return fig


def plot_sensitivity_lines(sens_df, save=True):
    """
    成本参数灵敏度折线图 (md §六 灵敏度1)
    """
    params = sens_df['param'].unique()
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    for ax, param in zip(axes, params):
        sub = sens_df[sens_df['param'] == param].sort_values('multiplier')

        ax.plot(sub['multiplier'], sub['cost_30'], 'o-', color='#C8102E',
                label='30 Stations', linewidth=2, markersize=6)
        ax.plot(sub['multiplier'], sub['cost_35'], 's-', color='#005293',
                label='35 Stations', linewidth=2, markersize=6)

        ax2 = ax.twinx()
        ax2.plot(sub['multiplier'], sub['delta_cost'], '^--', color='#009B77',
                 label='ΔCost (30-35)', linewidth=1.5, markersize=5)
        ax2.set_ylabel('ΔCost (CNY)', fontsize=10, color='#009B77')

        ax.set_xlabel(f'{param} multiplier', fontsize=10)
        ax.set_ylabel('Total Cost (CNY)', fontsize=10)
        ax.set_title(f'Sensitivity: {param}', fontsize=12)
        ax.legend(loc='upper left', fontsize=8)
        ax2.legend(loc='upper right', fontsize=8)
        ax.grid(alpha=0.3)

    plt.tight_layout()
    if save:
        fig.savefig(os.path.join(FIG_DIR, 'sensitivity_cost_params.png'), dpi=200,
                    bbox_inches='tight')
        plt.close(fig)
    return fig


def plot_rho_comparison(rho_df, save=True):
    """
    rho 场景对比图 (md §六 灵敏度4)
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    x = np.arange(len(rho_df))
    width = 0.35
    labels = rho_df['label'].tolist()

    ax1.bar(x - width/2, rho_df['cost_30'], width, label='30 Stations',
            color='#C8102E', alpha=0.8, edgecolor='black')
    ax1.bar(x + width/2, rho_df['cost_35'], width, label='35 Stations',
            color='#005293', alpha=0.8, edgecolor='black')
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=10)
    ax1.set_ylabel('Total Cost (CNY)', fontsize=12)
    ax1.set_title('Total Cost by ρ Scenario', fontsize=13)
    ax1.legend(fontsize=10)
    ax1.grid(axis='y', alpha=0.3)

    ax2.bar(x - width/2, rho_df['sr_30'], width, label='30 Stations',
            color='#C8102E', alpha=0.8, edgecolor='black')
    ax2.bar(x + width/2, rho_df['sr_35'], width, label='35 Stations',
            color='#005293', alpha=0.8, edgecolor='black')
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=10)
    ax2.set_ylabel('Service Rate (%)', fontsize=12)
    ax2.set_title('Service Rate by ρ Scenario', fontsize=13)
    ax2.legend(fontsize=10)
    ax2.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    if save:
        fig.savefig(os.path.join(FIG_DIR, 'rho_comparison.png'), dpi=200,
                    bbox_inches='tight')
        plt.close(fig)
    return fig
