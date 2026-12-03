<div align="center">

# DeepSeek Flash 1017 · 思考强度实测

**在真实计费端点上，量化 DeepSeek V4.1 Flash 的 5 档 reasoning effort 对成本、时延与准确率的影响**

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Calls](https://img.shields.io/badge/API%20calls-267-informational.svg)](#实验规模)
[![Spend](https://img.shields.io/badge/total%20spend-%240.24-informational.svg)](#实验规模)
[![Paper](https://img.shields.io/badge/paper-PDF-b31b1b.svg)](https://github.com/Gongkddz/deepseek-flash-reasoning-effort/releases/latest)

[结论](#结论速览) · [实验设计](#实验设计) · [完整结果](#完整结果) · [论文](#论文) · [复现](#复现)

</div>

---

> **English summary.** We measured how the reasoning-effort control of a production endpoint
> (DeepSeek V4.1 Flash 1017 behind OpenRouter, $0.02/$0.20 per million input/output tokens)
> trades tokens for accuracy. Across 267 paid calls on 14 task instances, thinking tokens carried
> 98% of output volume, effort moved cost 1.9× and latency 2.2× between `low` and `max`, and the
> measured pass rate on a 9-item analytical suite stayed at 100% across every thinking level.
> The single measurable accuracy step sits between `off` and `low`. Full manuscript in
> [`paper/`](paper/), raw calls in [`data/`](data/).

---

## 结论速览

| 问题上，结论非常直接 |
|---|
| **思考强度主要是一个成本/时延旋钮，而非能力旋钮。** |
| `low → max`：输出 token ×2.43、成本 ×1.91、时延 ×2.22，9 项任务的通过率维持在 100%。 |
| **唯一有效的台阶在 `off → low`。** 关闭思考后通过率降到 86.1%，错误集中在行号定位（0/4）和多步算术（3/4）。 |
| **简单代码生成关掉思考最划算。** 隐藏单元测试同样 100% 通过，输出 token 183 对 993，成本只有 1/5，速度快 3.3 倍。 |
| **`medium` 在这条路由上等价于 `low`。** 官方文档把 medium 映射为 high，实测 830 对 834 token，两者应视为同一档。 |
| **前沿任务上思考买不到洞察。** 需要矩阵快速幂的计数题，各档全对率 17%–33%，成本却相差 11.7 倍。 |
| **上下文比思考便宜 10 倍。** 10 万 token 上下文 $0.002，1 万思考 token 同样 $0.002，但前者带来真实信息。 |

## 为什么做这个实验

线上服务里，"思考强度"是软件唯一能设置的旋钮，也是账单里唯一会自乘的量。已有的 test-time
compute 研究比较的是开放权重与实验室预算；而调用方拿到的是几个离散标签、一张价目表和一个路由层。
这份仓库记录的是：**在真实计费端点上，每个标签到底买到了什么。**

实验对象是 DeepSeek V4.1 Flash 1017（`deepseek/deepseek-v4.1-flash-1017`，1.05M 上下文，
稀疏 MoE），经 OpenRouter 的 Sail Research 端点调用，标价 **$0.02 / M 输入、$0.20 / M 输出**
（缓存命中 $0.001 / M）。所有数字来自 267 次真实付费调用，总花费约 **$0.243**。

## 实验设计

**三套任务，共 14 个任务实例。**

| 套件 | 规模 | 判分方式 |
|---|---|---|
| 单轮分析套件 | 9 题 × 5 档 × 4 次 = 180 次调用 | 精确答案比对（整数/字段/序列） |
| 代码生成套件 | 4 题 × 5 档 × 3 次 = 60 次调用 | 隐藏单元测试，全过才得分 |
| 前沿算法题 | 1 题 × 5 档 × 6 次 = 30 次调用 | 隐藏测试 + 4 轮测试反馈修复 |

单轮套件覆盖多步算术、组合计数、行号级 bug 定位、长上下文两段信息 join、工具编排计划、
约束推理、严格 JSON 抽取、程序手工追踪、DP 计数。代码生成套件是区间归并、时长解析、
字典序拓扑排序、最大余数分配。前沿题要求 $n \le 10^9$ 的 101-avoiding 二进制串计数，答案模 $10^9+7$。

**成本模型。** 单次调用 $C = p_{\text{in}} n_{\text{in}} + p_{\text{out}} n_{\text{out}}$；
agent 轨迹按 `C_T = Σ_t [ p_in (B_t + Σ_{s<t}(R_s + A_s)) + p_out (R_t + A_t) ]` 计算，
因为带 tools 的请求要把历次 `reasoning_content` 回传，这些 token 在后续每一步都会被重新计费。

## 完整结果

### 单轮分析套件（每档 36 次调用）

| 档位 | 通过率 | 输出 token | 时延 | $/千次调用 |
|---|---:|---:|---:|---:|
| off | 86.1% | 785 | 5.75 s | $0.253 |
| low | 100% | 834 | 6.28 s | $0.263 |
| medium | 100% | 830 | 6.43 s | $0.263 |
| high | 100% | 1142 | 8.09 s | $0.325 |
| max | 100% | 2029 | 13.94 s | $0.502 |

### 代码生成套件（每档 12 次调用）

| 档位 | 通过率 | 输出 token | 时延 | $/千次调用 |
|---|---:|---:|---:|---:|
| off | 100% | **183** | **2.42 s** | **$0.039** |
| low | 100% | 993 | 7.95 s | $0.201 |
| medium | 100% | 826 | 6.23 s | $0.168 |
| high | 100% | 1040 | 7.48 s | $0.211 |
| max | 100% | 1828 | 13.79 s | $0.368 |

### 前沿算法题（每档 6 次，off 为 3 次）

| 档位 | 全对 | 平均测试得分 | 输出 token | 时延 | $/次 |
|---|---:|---:|---:|---:|---:|
| off | 0/3 | 0.73 | 2 475 | 20.4 s | $0.00055 |
| low | 2/6 | 0.60 | 32 083 | 184.4 s | $0.00645 |
| medium | 1/6 | 0.30 | 34 147 | 199.5 s | $0.00687 |
| high | 2/6 | 0.60 | 31 876 | 203.9 s | $0.00640 |
| max | 2/6 | 0.33 | 44 204 | 294.7 s | $0.00888 |

### 15 步 agent 轨迹投影

| 档位 | 每步思考 token | 总输入 token | 总输出 token | $/任务 |
|---|---:|---:|---:|---:|
| off | 0 | 351 000 | 3 000 | $0.0076 |
| low | 823 | 448 000 | 16 800 | $0.0123 |
| high | 1 131 | 480 000 | 21 500 | $0.0139 |
| max | 2 018 | 573 000 | 34 800 | $0.0184 |

<div align="center">
<img src="docs/fig_effort.png" width="760" alt="Effort scaling across tokens, cost, latency and the frontier task">
</div>

## 结论与操作建议

| 任务形态 | 建议档位 | 依据 |
|---|---|---|
| 字段抽取、格式转换、分类、单函数实现 | `off` | 便宜 5 倍、快 3 倍，隐藏测试通过率不变；需加输出校验 |
| 多步计算、调试定位、严格格式、长上下文 join、工具编排 | `low`（= `medium`） | 通过率 86.1% → 100%，这是唯一有质量台阶的地方 |
| 多文件改造、需自查的复杂实现 | `high` | 为"返工代价高"的工作多买一次检查 |
| 可等待的最终审查 | `max` | 当一次性的复核保险，不指望它更聪明 |
| 把 `medium` 当"比 low 高一档" | 不成立 | 该端点实测与 low 等价 |

## 论文

完整论文（Elsevier CAS 单栏版式，Times New Roman，7 页）随 Release 提供：
**[下载 PDF](https://github.com/Gongkddz/deepseek-flash-reasoning-effort/releases/latest)** · 源码 [`paper/main.tex`](paper/main.tex) ·
中文技术报告 [`docs/report-zh.md`](docs/report-zh.md)。

论文把上面的数据组织成一条完整论证：端点与标签的真实语义、任务集与判分协议、成本模型、
三个套件的测量结果、agent 轨迹成本、成本-能力前沿与操作规则、边界条件。所有数字可回溯到
[`data/`](data/) 下的原始调用记录。

## 复现

```bash
# 1. 环境（仅绘图需要第三方包；harness 本身只用标准库）
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. 凭证（不要提交到仓库）
export OPENROUTER_API_KEY=...        # Windows PowerShell: $env:OPENROUTER_API_KEY="..."

# 3. 跑实验（约 267 次调用，$0.24）
python harness/run.py none,low,medium,high,max 4
python harness/codegen.py none,low,medium,high,max 3

# 4. 汇总与作图
python harness/analyze.py
python harness/plot.py
python harness/plot_composition.py
```

脚本默认调用 `https://openrouter.ai/api/v1/chat/completions`，模型串为
`@preset/ds-flash-cheap`，并把请求固定到 Sail Research 端点。换端点或换模型时请同步修改
`harness/run.py` 与 `harness/codegen.py` 顶部的常量，价格表也要跟着改，否则成本列会失真。

## 仓库结构

```
.
├── paper/                 论文 LaTeX 源码、插图、CAS 模板
│   ├── main.tex
│   ├── figs/
│   └── README.md          编译说明（XeLaTeX + Times New Roman）
├── harness/               实验与判分代码
│   ├── tasks.py           9 个单轮任务 + 判分器
│   ├── run.py             单轮套件批量调用
│   ├── codegen.py         代码生成 + 隐藏测试 + 修复循环
│   ├── analyze.py         汇总统计与帕累托点
│   ├── plot.py            四联图
│   └── plot_composition.py token 构成图
├── data/
│   ├── results.jsonl      单轮套件逐次调用记录（180 条）
│   ├── codegen_all.json   代码生成 + 前沿任务逐次记录（87 条）
│   └── summary.json       按档位聚合的统计
└── docs/
    ├── report-zh.md       中文技术报告
    └── fig_effort.png     四联图
```

## 数据说明

`data/results.jsonl` 每行一次调用：

| 字段 | 含义 |
|---|---|
| `task` | 任务标识 |
| `effort` | 档位（`none` 表示关思考） |
| `rep` | 第几次重复 |
| `correct` | 是否通过判分 |
| `in` / `out` / `reasoning` | 输入、输出、其中思考 token 数 |
| `latency` | 秒 |
| `cost` | 按 $0.02/$0.20 计价的美金 |
| `content` | 模型原始回答（截断 2000 字符） |

`data/codegen_all.json` 额外记录 `score`（隐藏测试通过比例）与 `rounds`（修复轮数），
由多次运行的 `codegen_results.jsonl` 按 (task, effort, rep) 合并去重得到。

## 局限

- 任务上限约在"单次调用 2000 输出 token 可解"，9 项单轮与 4 项代码生成全部饱和在 100%，
  精度轴存在天花板，因此测到的差异是下界。
- 每档 3–6 次重复，只能分辨约 15 个百分点的差异。
- 单一端点、单一模型快照、默认采样参数；换端点后标签映射与价格都可能变化。
- 轨迹成本是投影：用实测单次 token 套固定步数结构，真实轨迹的步数与上下文增长会不同。

## 引用

```bibtex
@misc{gongkddz2026effort,
  title  = {Reasoning-effort scaling in a production language-model endpoint},
  author = {Gongkddz},
  year   = {2026},
  note   = {DeepSeek V4.1 Flash 1017 across five control levels},
  url    = {https://github.com/Gongkddz/deepseek-flash-reasoning-effort}
}
```

## 许可

原创代码与数据采用 [MIT](LICENSE)。论文排版所用的 Elsevier CAS 模板来自 Elsevier 的官方
LaTeX 包（LPPL 1.3c），字体与第三方组件说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
论文正文中的联系方式为作者公开投稿信息。
