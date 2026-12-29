# Caption Templates (7 Categories)

A complete caption includes **5 elements** (verified by human review; automated checks only measure length):
1. **Headline claim** (sentence 1: the conclusion)
2. **What is plotted** (axes, encoding, baseline/threshold)
3. **Sample size & conditions** (`n`, dataset/split, parameters)
4. **Uncertainty definition** (SD, SE, 95% CI, IQR, or explicitly marked illustrative)
5. **Abbreviations** (define any non-standard symbol)

> Advisory length: English `2–4 sentences` (`>= 80` chars default); Chinese `40–180` chars (pass `--min-caption-chars 40`).

## 1. Comparison (Point + Interval)
- **EN**: `Figure 1. Method C outperforms the 50% baseline across synthetic benchmarks. Points show point estimates and horizontal bars denote 95% bootstrap CIs (n = 200 trials per method); dashed vertical line marks the 50% reference.`
- **ZH**: `图 1 不同方法在合成基准上的得分比较。圆点表示点估计值，水平误差线表示 95% 自助法置信区间（每组 n = 200），虚线表示 50% 参考基线。`

## 2. Distribution (Violin + Box + Raw Points)
- **EN**: `Figure 2. Latency distributions separate clearly across workloads. Violins show kernel density, boxes mark median and IQR, and jittered markers show individual runs (n noted below each group); Group D had no valid measurements (N/A).`
- **ZH**: `图 2 不同负载下的延迟分布。小提琴轮廓表示核密度，箱体表示中位数与四分位距，散点表示单次观测（各组样本量见横轴），缺失组标注为 N/A。`

## 3. Trend (Line / Step + Band)
- **EN**: `Figure 3. Accuracy rises monotonically with training steps before plateauing at step 50. Solid curves show mean values across 5 seeds and shaded bands indicate ±1 SD; dashed horizontal line marks the target threshold (0.85).`
- **ZH**: `图 3 指标随训练步数的变化趋势。实线表示 5 次随机种子的均值，阴影带表示 ±1 标准差，水平虚线标注目标阈值 0.85。`

## 4. Relationship / Confusion Matrix
- **EN**: `Figure 4. Classification confusion matrix on the held-out test split (n = 300). Cell annotations show exact integer counts and row-normalized percentages; rows with zero observations are marked '—'.`
- **ZH**: `图 4 独立测试集混淆矩阵（n = 300）。单元格标注样本计数与按行归一化占比，零样本行以“—”表示。`

## 5. Composition (Part-to-Whole)
- **EN**: `Figure 5. Breakdown of failure modes before and after protocol hardening (n = 20 unseen tasks). Horizontal bars sum to 100% per version.`
- **ZH**: `图 5 优化前后各类失败原因占比构成（n = 20 道未见验证题）。每条水平堆叠柱总计 100%。`

## 6. Workflow / Framework Diagram
- **EN**: `Figure 6. End-to-end figure build and QA pipeline. Solid arrows show required data flow from manifest validation to registry generation; dashed arrows denote optional manuscript verification.`
- **ZH**: `图 6 论文图表构建与质检流水线框架。实线箭头表示必经数据流，虚线箭头表示可选成稿核查环节。`

## 7. Sensitivity / Scenario Analysis
- **EN**: `Figure 7. Sensitivity of total cost to demand scaling under fixed capacity (100 units). Bold curve marks the nominal baseline; shaded fan spans the 10th–90th percentile across 100 Monte Carlo draws.`
- **ZH**: `图 7 固定容量（100 单位）下总成本对需求缩放的敏感性分析。粗线为基准情景，阴影扇形覆盖 100 次蒙特卡洛模拟的第 10–90 百分位区间。`
