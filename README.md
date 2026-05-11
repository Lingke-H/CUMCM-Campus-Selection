
# 2025 CUMCM Pre-A: Intelligent Shared-Bike Dispatching Optimization for a University Town

> [中文版见下方 / Chinese version below](#中文版)

**Project Title:** An Intelligent Shared-Bike Dispatching Framework Based on Semi-Parametric Demand Forecasting and Mixed-Integer Programming  

This repository contains the complete source code, raw datasets, mathematical modeling documentation, visualization scripts, and the final LaTeX manuscript for our submission to the 2025 CUMCM (China Undergraduate Mathematical Contest in Modeling) Preliminary Round, Problem A.

The project tackles the **tidal phenomenon** in shared-bike usage across 30 stations in the Ningbo University Town — where synchronized campus schedules cause severe spatiotemporal supply-demand mismatches during morning and evening peaks. Our goal is to build a full quantitative decision pipeline from pattern discovery and demand forecasting to dispatch optimization, under the extreme constraint of having only **7 days of hourly data**.

---

## 1. Project Overview

The operational efficiency of a shared-bike system hinges on properly allocating bikes across time and space. University towns suffer especially from synchronous commuting patterns. The two core challenges are:

* **Extreme Data Scarcity:** Only one week (7 days) of hourly borrow/return records are available, with the last day reserved as a test set — far too little for conventional time-series models.
* **Spatiotemporal Coupling:** Borrow peaks and return peaks are asymmetric in both time and space. Weekdays and weekends exhibit systematically different patterns, making one-size-fits-all dispatching infeasible.

We developed a **four-stage decision framework — "Pattern Recognition → Demand Forecasting → Dispatch Optimization → Generalization Testing"** — progressing from statistical-test-driven pattern mining, through a semi-parametric forecasting model, to a mixed-integer programming dispatcher solved by a rolling heuristic, and finally validated under a station-expansion scenario with full sensitivity analysis.

---

## 2. Methodology & Core Algorithms

### Part I: Borrow/Return Pattern Recognition (Question 1)

* **Peak Hour Identification:** Applied 3-hour centered moving average smoothing, then a **dual-threshold rule** combining a relative 80th-percentile gate with an absolute global-mean floor to avoid the "quantile trap" on low-volume days. Identified **morning-evening twin peaks** (7:00–9:00 & 17:00–19:00) lasting 2–3 hours each.
* **Spatial Functional Zoning:** Combined **Amap (Gaode) POI data** with **Voronoi tessellation** to classify stations into educational, commercial, transit-hub, and residential zones at both macro (land use) and micro (500 m POI counts) scales.
* **Weekday / Weekend Hypothesis Testing:** **Mann-Whitney U tests** (α = 0.05) confirmed systematic differences; weekends exhibit a significant **"delayed peak shift"** of 1–2 hours.
* **Robustness checks** on smoothing windows and quantile thresholds confirm the stability of all key findings.

### Part II: Semi-Parametric Demand Forecasting (Question 2)

With only one same-type historical day available, we rejected classic time-series approaches in favor of a **"Nearest Similar-Day Baseline + Functional-Zone Correction + Station Credibility Shrinkage"** semi-parametric framework.

* **Nearest similar-day baseline** preserves raw hourly resolution for maximum station-level fidelity.
* **Functional-zone templates** compensate for stations with sparse or unreliable baseline data.
* **Credibility weights** ($w_s$) govern the blend between station-specific curves and zone templates, calibrated via pseudo-validation over a finite candidate grid.
* **Performance:** The model outperforms the naïve copy-baseline on **28 out of 30** stations. Combined MAE = **1.77**, RMSE = **2.38**, total volume relative error = **1.06%**.

### Part III: Mixed-Integer Programming Dispatch (Question 3)

* Modeled **two extreme intra-hour orderings** (borrow-first vs. return-first) for conservative risk estimation.
* Formulated an **MIP** minimizing total daily cost = transport cost + handling cost + empty/full penalty, subject to vehicle capacity, station bounds, time-window [6:00, 22:00], and vehicle-position continuity constraints.
* Solved by a **rolling greedy heuristic** prioritizing tasks by net penalty reduction.
* **Result (Day 5 case study):** Total cost reduced by **3.77%** (~¥1,034); service rate improved from 94.70% to **95.09%**; unmet requests cut by **51** (~7.4%).

### Part IV: Station Expansion & Sensitivity Analysis (Question 4)

* **Pressure-relief siting:** Selected 5 new stations to relieve the highest-penalty zones, scored by demand-relief benefit, spatial coverage, and zone-match quality.
* **Demand-conserving redistribution:** Total city-wide demand is held constant; only spatially redistributed via distance-decay weights across 35 stations.
* **Single-factor sensitivity analysis** on $c_{km}$, $\alpha$, $\beta$ shows transport cost has the largest impact; the benefit of new stations (ΔCost ≈ ¥100–150) is robust across all parameter scenarios and management-preference settings ($\rho$).

---

## 3. Repository Structure

| Directory / File | Description |
| :--- | :--- |
| `data/` | Raw competition datasets: station info (Attachment 1), hourly borrow/return records (Attachment 2), dispatch cost parameters (Attachment 3), and a date-mapping file. |
| `docs/` | Competition rules, problem statement, paper template, and AI tool usage regulations. |
| `question_1/` | **Q1: Pattern Recognition.** Peak identification (`q1/`), spatial zoning & POI analysis (`q2/`), weekday/weekend testing (`q3/`), preprocessed data (`data/`), and figures (`figures/`). |
| `question_2/` | **Q2: Demand Forecasting.** Semi-parametric model (`basic_model/`), six-dimensional sensitivity analysis (`sensitivity_analysis/`), and visualization scripts & outputs (`visualization/`). |
| `question_3/` | **Q3: Dispatch Optimization.** Config, data loader, inventory simulation, dispatch optimizer, main runner, visualization, and result CSVs + figures. |
| `question_4/` | **Q4: Station Expansion.** Site selection scoring, demand redistribution, sensitivity analysis, main runner, and result CSVs + figures. |
| `paper/` | Complete LaTeX source (`paper.tex`) and all manuscript figures. |
| `AI工具使用详情.tex/.pdf` | AI tool usage disclosure (required supplementary material). |

---

## 4. Reproduction

### Requirements

- Python 3.13+
- `pip install pandas numpy scipy matplotlib`
- LaTeX: TeX Live 2025+ with `xelatex`

### Quick Start

```bash
# Q1 — Pattern recognition
python question_1/q1/q1_basic_model.py

# Q2 — Demand forecasting
python question_2/basic_model/basic_model.py

# Q3 — Dispatch optimization (requires Q2 outputs)
python question_3/main.py

# Q4 — Station expansion (requires Q2 + Q3 outputs)
python question_4/main.py

# Compile paper
cd paper && xelatex paper.tex && xelatex paper.tex
```

---

## 5. Conclusion

Our analysis demonstrates that even under extreme data scarcity, a carefully designed semi-parametric framework can achieve reliable demand forecasts and meaningful dispatch cost savings. The four-stage pipeline is directly transferable to other shared-mobility systems with similar tidal characteristics. For full mathematical derivations and engineering conclusions, please refer to the manuscript in `paper/paper.tex`.

<a id="中文版"></a>
# 2025 全国大学生数学建模竞赛（CUMCM）预赛 A 题：共享单车站点智能调度优化

**项目名称：** 基于半参数需求预测与混合整数规划的共享单车智能调度框架  

本仓库包含我们提交至 2025 年全国大学生数学建模竞赛（CUMCM）预赛 A 题的完整源代码、原始数据集、数学建模思路文档、可视化脚本以及最终的 LaTeX 排版论文。

本项目旨在解决宁波大学城 30 个共享单车站点在高校作息驱动下产生的**潮汐现象**——早晚高峰期间，教学区、交通枢纽等热门站点无车可借，而偏远站点车辆严重积压。我们的核心目标是在**有限数据条件**（仅 7 天逐小时记录）下，建立一套从规律发现、需求预测到调度决策的完整量化框架，在运营成本与用户满意度之间取得最优平衡。

---

## 1. 项目概述

共享单车系统的运营效率取决于车辆在时间和空间上的合理分配。大学城区域由于人群作息高度同步，供需错配尤为严重，传统人工经验调度成本高且响应滞后。本项目面临的核心挑战有二：

* **数据极度稀缺：** 附件仅提供一周（7 天）的逐站点、逐小时借还记录，且最后一天指定为测试集，无法支撑传统时间序列模型的训练。
* **供需时空耦合：** 借出高峰与归还高峰在时间和空间上不对称，工作日与休息日模式存在系统性差异，单一调度策略难以全天候适用。

本项目开发了一个**"规律识别 → 需求预测 → 调度优化 → 推广检验"的四阶段决策框架**，从统计检验驱动的规律挖掘出发，经由半参数预测模型生成需求输入，最终通过混合整数规划与滚动启发式算法求解最优调度方案，并在新增站点场景下验证模型的可扩展性与参数鲁棒性。

---

## 2. 方法论与核心算法

### 第一部分：借还规律识别与时空特征剖析（问题一）

为系统揭示共享单车借还行为的时间节律和空间异质性，我们从时间序列分析、空间功能分区和统计假设检验三个维度展开。

* **高峰时段识别：** 对逐日逐小时的全市借还总量进行 **3 小时中心移动平均平滑**，消除随机波动后，设计**"相对分位数 + 绝对全局均值"双重阈值判定法**。该方法同时保证了对相对波峰的捕捉和对绝对业务量下限的约束，避免了休息日低谷期的"分位数陷阱"。识别出工作日呈现**早晚双峰**（7:00-9:00 与 17:00-19:00），各持续 2–3 小时。
* **空间功能分区：** 结合**高德 POI 数据**与 **Voronoi 空间分割**，将 30 个站点按周边设施类型划分为文教区、商业区、交通枢纽区、居住区等功能分区。从宏观（土地利用）和微观（500m 半径 POI 统计）两个尺度剖析**借出量 Top-5 与 Bottom-5 站点**的差异化特征。
* **工作日 / 休息日差异检验：** 通过 **Mann-Whitney U 检验**在显著性水平 α = 0.05 下验证工作日与休息日借还模式的系统性差异，并发现休息日存在显著的**"错峰延时"现象**——高峰时段整体后移约 1–2 小时。
* **鲁棒性验证：** 对平滑窗口（不平滑 / 3h / 5h）和分位数阈值进行灵敏度分析，确认核心高峰识别结论的稳定性。

> *示例可视化：全市借还热力图*
> ![Heatmap](question_1/figures/Fig2_Heatmap.png)

### 第二部分：半参数需求预测框架（问题二）

面对仅有 7 天数据、同类日样本仅 1 天的极端约束，我们摒弃传统时间序列思路，构建了一个**"最近同类日基线 + 功能分区层修正 + 站点可信度收缩"**的半参数预测框架。

* **最近同类日基线：** 根据目标日的日期属性（工作日 / 休息日），选取其之前最近的同类日作为基线，保留原始小时分辨率而不做额外平滑，以保真站点局部行为差异。
* **功能分区层修正：** 同一功能分区内站点共享平均日内结构作为修正模板。当某站点基线日数据信息量不足时（零值多、总量低、峰值过于集中），模板提供分区层面的结构补偿。
* **站点可信度收缩：** 设计可信度权重 $w_s$，综合考虑基线日总量、零值占比和峰值集中度。高可信度站点更多保留自身基线曲线，低可信度站点则向功能分区模板收缩。权重经截断区间限制，并通过有限候选参数组的**伪验证校准**确定。
* **可行性修正：** 连续预测值经非负化、整数化和温和截断后输出最终预测矩阵。
* **预测表现：** 模型在 30 个站点中 **28 个**上优于直接复制基线，综合 MAE **1.77**，RMSE **2.38**，总量相对误差 **1.06%**。库存轨迹验证表明预测值驱动的库存演化趋势与真实值高度吻合，能准确预警空满桩风险。

> *示例可视化：典型站点逐小时拟合（借出）*
> ![Hourly Fit](question_2/visualization/basic_model/results/06_selected_hourly_fit_borrow.png)

### 第三部分：混合整数规划调度优化（问题三）

将问题二的预测结果作为需求输入，建立以最小化日总费用为目标的调度优化模型。

* **库存演化建模：** 附件仅提供小时级汇总数据，无法判断小时内借还顺序。我们同时构造**"借出先发生"与"归还先发生"**两种极端情形进行库存推演，取两者中惩罚成本较大者作为保守评估，避免用净流量抵消低估空满桩风险。
* **混合整数规划模型：** 目标函数综合运输成本（$c_{km} \times$ 距离）、搬运成本（$c_{move} \times$ 车辆数）与空满桩惩罚（$\alpha$、$\beta$ 系数）。约束包括车辆载量上限、站点容量上下界、调度时间窗 [6:00, 22:00]、车辆位置连续性等。
* **滚动启发式求解：** 设计逐时段滚动策略，每个时段扫描所有站点，按**预期惩罚减少量减去运输与搬运成本**的净收益排序，贪心选取正收益最大的调度任务执行。
* **调度效果：** 以第 5 天工作日为案例，相比无调度基准，日总费用下降 **3.77%**（约 1,034 元），用户需求满足率从 94.70% 提升至 **95.09%**，无法借还车次数减少 **51 次**（约 7.4%）。

> *示例可视化：调度前后服务率对比*
> ![Service Rate](question_3/figures/Fig_service_rate_comparison.png)

### 第四部分：新增站点推广与灵敏度分析（问题四）

在问题三框架上进行网络扩展与参数灵敏度分析，验证模型的可推广性。

* **减压型选址逻辑：** 新增 5 个站点的目标不是填补空间空白，而是优先缓解问题三中高惩罚、高未满足需求的区域。候选点的综合选址得分由需求减压收益、空间覆盖收益和功能区匹配收益三部分加权构成。
* **需求守恒重分配：** 新增站点不凭空创造需求，而是从服务半径内的原站点按空间衰减权重分流。全城总借出 / 归还请求量保持不变，仅在 35 个站点间重新分配。
* **容量与初始库存配置：** 新增站点容量从现有站点容量分布中择优离散化配置；初始库存按同类站点平均值确定，但不低于安全库存，全系统总车量守恒。
* **单因素灵敏度分析：** 对运输成本单价 $c_{km}$、空桩惩罚系数 $\beta$、满桩惩罚系数 $\alpha$ 分别进行扰动，发现运输成本对总费用影响最显著。新增站点带来的成本节约（ΔCost 约 100–150 元）在各参数情景下保持稳定。
* **管理偏好情景：** 通过调节 $\rho$ 参数（成本优先 $\rho_L$ vs 服务优先 $\rho_H$），验证新增站点方案在不同管理偏好下均能带来正向收益。

> *示例可视化：30 站 vs 35 站成本对比*
> ![Cost Comparison](question_4/figures/cost_comparison_30_vs_35.png)

---

## 3. 仓库目录结构

本仓库的目录结构与竞赛问题及分析工作流严格对应。

| 目录 / 文件 | 描述 |
| :--- | :--- |
| `data/` | 竞赛原始数据集：站点基础信息（附件 1）、每小时借还记录（附件 2）、调度成本参数（附件 3）及日期映射。 |
| `docs/` | 竞赛规则、试题原件、论文模板、诚信承诺书、AI 工具使用规定等支撑文档。 |
| `question_1/` | **问题一：借还规律识别。** 包含高峰时段识别（`q1/`）、空间功能分区与 POI 分析（`q2/`）、工作日 / 休息日差异检验（`q3/`）、数据预处理（`data/`）及可视化图表（`figures/`）。 |
| `question_2/` | **问题二：需求预测。** 包含半参数预测模型代码（`basic_model/`）、六维灵敏度分析（`sensitivity_analysis/`）及完整的可视化脚本与输出（`visualization/`）。 |
| `question_3/` | **问题三：调度优化。** 包含配置（`config.py`）、数据加载（`data_loader.py`）、库存仿真（`simulation.py`）、调度优化器（`dispatch_optimizer.py`）、主程序（`main.py`）、可视化（`visualization.py`）及运行结果（`results/`、`figures/`）。 |
| `question_4/` | **问题四：站点扩展与灵敏度。** 包含选址评分（`site_selection.py`）、需求重分配（`demand_redistribution.py`）、灵敏度分析（`sensitivity.py`）、主程序（`main.py`）及运行结果（`results/`、`figures/`）。 |
| `paper/` | LaTeX 论文完整源代码（`paper.tex`）及所有论文插图。 |
| `AI工具使用详情.tex` | AI 工具使用详情 LaTeX 源码（按竞赛规定提交的支撑材料）。 |
| `AI工具使用详情.pdf` | AI 工具使用详情编译版本。 |

---

## 4. 运行指南与复现

### 依赖环境

- **Python** 3.13+
- 核心依赖库：

```bash
pip install pandas numpy scipy matplotlib
```

- 问题一空间分析额外依赖：`requests`（高德 API 调用）
- LaTeX 编译：需安装 TeX Live 2025+ 并使用 `xelatex` 引擎

### 模型运行说明

* **问题一 — 规律识别：**
  - 高峰时段识别：运行 `question_1/q1/q1_basic_model.py`
  - 鲁棒性分析：运行 `question_1/q1/q1_robustness.py`
  - 空间功能分区：运行 `question_1/q2/q2_basic_model.py`
  - 工作日 / 休息日差异检验：运行 `question_1/q3/q3.py`

* **问题二 — 需求预测：**
  - 基础模型运行：运行 `question_2/basic_model/basic_model.py`，输出预测结果与评价指标至 `question_2/basic_model/results/`
  - 六维灵敏度分析：运行 `question_2/sensitivity_analysis/run_all_sensitivity.py`
  - 可视化图表生成：脚本位于 `question_2/visualization/` 子目录

* **问题三 — 调度优化：**
  - 请确保问题二的预测结果已生成。运行 `question_3/main.py`，输出调度方案（`dispatch_plan.csv`）和前后对比（`comparison_pred.csv`、`comparison_real.csv`）至 `question_3/results/`

* **问题四 — 站点扩展：**
  - 请确保问题二和问题三的结果已生成。运行 `question_4/main.py`，输出选址详情（`new_sites_detail.csv`）、扩展后对比（`comparison_30_vs_35.csv`）及灵敏度结果至 `question_4/results/`

* **论文编译：**

```bash
cd paper && xelatex paper.tex && xelatex paper.tex
```

---

## 5. 结论与实际意义

本项目的核心贡献在于：在**极度有限的数据条件**下（仅 7 天历史记录），通过统计检验驱动的规律挖掘和半参数预测框架，成功构建了从需求预测到调度优化的完整决策链。

分析结果揭示了大学城共享单车调度中的关键权衡——在运营成本与服务质量之间存在帕累托前沿：调度方案的经济收益（约 3.77% 成本缩减）与服务改善（需求满足率提升 0.39 个百分点）在现有站网下已接近边际收益递减区；而新增 5 个减压型站点能够有效突破该瓶颈，在多种参数情景和管理偏好下均带来稳定正向收益。

本仓库提供的四阶段分析框架，能够直接推广至其他具有类似潮汐特征的共享出行系统。有关数学推导细节与更深入的工程结论，请参阅论文源码（`paper/paper.tex`）。

---
