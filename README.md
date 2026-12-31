# spec-gate

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-stdlib%20only-brightgreen.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Methodology: SpecBench](https://img.shields.io/badge/grounded%20in-SpecBench%20arXiv%3A2612.13254v1-purple.svg)](docs/methodology.md)

**English Summary:** `spec-gate` is a SpecBench-grounded specification-driven coding methodology, portable Agent Skills suite (compatible with Claude Code and OpenAI Codex), and zero-dependency Python 3.10+ CLI (`specgate`) that enforces 8-part EARS specs, clean-context black-box test auditing, stub/reference validation, and capability-level FCR (Full-Capability Rate) gating.

面向 AI 编码代理（Claude Code、OpenAI Codex 等）与研发团队的**规约驱动开发方法论、可移植 Agent Skills 与能力级 FCR 门禁工具链**。基于 Alibaba Group 发布的 **SpecBench**（`arXiv:2612.13254v1`，2026 年 12 月）实证发现构建，专门解决高测试通过率掩盖能力缺陷、跨组件交接失败（hand-off failures）以及“同源阅读盲区”（same-reading blind spot）。

---

## 适用人群

- **使用 AI 编码代理的研发工程师**：需要把模糊需求转为无歧义的 EARS 规约，避免代理提前改代码和自测自欺。
- **平台 / 工程效能团队**：希望在 CI 中引入能力级 `FCR` 门禁，而不是只看容易虚高的测试通过率（`Pass Rate`）。
- **Agent Skills 作者与评估者**：需要一套跨 Claude Code 与 OpenAI Codex 的可移植技能结构和 3-gate 质量验证流程。

---

## 为什么需要 spec-gate？（SpecBench 核心洞察）

SpecBench 在 5 种语言（67 Python、28 TS、24 Rust、17 Java、14 Go）上构建了 **150 个任务、16,597 个测试（54% atomic / 44% integration）、1,962 个能力**；单任务中位数为 **97 个测试（45.5 atomic、43.0 integration）、3,796 词规约、12.5 个能力、8.0 条跨视图不变量**。在 `mini-swe-agent v2.4.6` 与 CLI 代理（`Claude Code v2.1.259`、`Codex CLI v0.154.0`）上评测 6 个前沿模型后，暴露出五个关键事实：

| 现象 | SpecBench 实证数据 | 对工程实践的含义 |
| --- | --- | --- |
| **高通过率掩盖大量未完成能力** | 最强配置 `Claude Opus 5 + mini-swe-agent`：`Pass 91.9%`，但 `FCR 73.2%`，`Resolved 8.7% (13/150)`；**118/150** 任务未被任何配置完全解决；最佳开源权重 `Kimi K3 + Claude Code` FCR 为 **62.0%**。**84.9% (519/611)** 通过率 ≥95% 的运行仍至少失败 1 个能力，`FCR` 落后 `Pass Rate` **19–32 pp**。 | 不能只用 `Pass Rate` 验收；必须按能力全过率（`FCR`）做门禁。 |
| **跨组件交接是头号隐形杀手** | 集成测试占全部测试 **44.5%**，但在仅差 1–2 个测试的能力中占失败的 **52.1%**；**60.0%** 的多组件集成失败发生在其底层全部原子测试都通过之后。代理自己写的测试中跨能力测试仅占 **18.3%**（SpecBench 为 **36.1%**）。 | 必须显式标注 `atomic` / `integration` 与 `depends_on`，检测 hand-off failure。 |
| **“同源阅读盲区”使自测失效** | **1,771/1,800** 次运行由代理自行提交；**79.2%** 在提交前通过 100% 自测，但平均 FCR 仅 **60%**（总体 **59%**）。代理在 **7%–19%** 的工具调用后就开始改代码；单测失败中自测仅覆盖 **31.5%** 的失败需求，且在 **200/299** 案例里断言了同样的错误输出。 | 必须隔离“实现上下文”与“黑盒测试生成上下文”。 |
| **错误实现远多于完全漏写** | 在 1,000 个抽样失败的 **948** 个可归因案例中：**71.5%** 代码存在但错误（错值 **41.4%**、错状态 **14.0%**、错错误语义 **12.1%**、崩溃 **4.0%**）；**22.7%** 未实现（其中非法输入/错误条件 **38.0%**、边界值 **21.2%**）；**5.8%** 缺失接口。**91/1,800** 次零分运行（59 次发生在 Rust/Java），首要原因是公共接口不匹配（**36/91**）。 | 规约必须锁定公共 API、显式错误路径和边界值，先锁接口再写逻辑。 |
| **盲目加预算不提升完成度** | 额外步数仅在 **2/12** 配置中超越中位 FCR；额外测试运行仅在 **3/12** 配置中有效。单次成本差异巨大：`Opus 5` **$11.20**（73.2% FCR） vs `GPT 5.6 Sol` **$1.08**（66.6% FCR） vs `Qwen 3.8 Max` **$13.02**（59.7% FCR）。 | 提效靠规约纪律与独立验证，不靠堆步数与重试。 |

深入解读、数学公式与 Table 6 写法规范见 [docs/methodology.md](docs/methodology.md)；零基础交互式图解见 [docs/spec-gate-eli5.html](docs/spec-gate-eli5.html)（可离线打开）。

---

## 4 个核心模块

1. **规范与模板（`spec/` + `template/`）**：8 段式 EARS `spec.md` 规范，禁止模糊情态词（`can` / `may` / `should` / `typically` / `in most cases`），强制使用 `must` / `shall` / `returns` / `raises`，只写公共契约。
2. **可移植 Agent Skills（`skills/`）**：遵循开放 Agent Skills 格式（兼容 `anthropics/skills` + `.claude/` 与 `openai/skills` + `AGENTS.md`）：
   - `spec-author`：把模糊需求转化为可通过 `lint` 的 8 段式 EARS 规约。
   - `spec-implement`：分段通读规约、先锁定公共 API，再逐能力实现并核对跨视图交接。
   - `spec-verify`：在独立干净上下文中生成黑盒测试（严禁先读实现源码），标注 `@capability` 与 `depends_on`。
   - `fcr-gate`：执行 `FCR` 门禁、识别 hand-off failure，并按 SpecBench 失败分类法排障。
3. **零依赖验证 CLI（`specgate/`）**：纯 Python 3.10+ 标准库实现四个子命令：`lint`、`audit`、`stub-check`、`fcr`（支持直接执行 unittest 与导入 `--junit-xml` + `--manifest`）。
4. **端到端演示（`examples/kv-ledger/`）**：包含 `spec.md`、`reference/`（FCR=100%）、`stub/`（通过率=0%）、`buggy_submission/`（复现高 `Pass Rate`、低 `FCR` 与 Hand-Off Failure）和独立黑盒测试套件。

---

## 目录结构

架构对齐 `anthropics/skills`（`CLAUDE.md` / `.claude/` 渐进式披露约定）与 `openai/skills`（`AGENTS.md` 跨代理入口映射约定）：

```text
spec-gate/
├── AGENTS.md                        # OpenAI Codex / 跨代理入口地图（<90 行）
├── CLAUDE.md                        # Anthropic Claude Code 入口地图（<90 行，含渐进披露规则）
├── README.md                        # 本文件
├── LICENSE                          # MIT License (2026, 3199227401)
├── pyproject.toml                   # PEP 621 包配置（零第三方依赖）
├── .github/workflows/ci.yml         # CI：单元测试 + lint + audit + stub-check + fcr
├── docs/
│   ├── methodology.md               # SpecBench 方法论深度提炼（中文 + 术语对照）
│   ├── roadmap.md                   # M1–M4 里程碑与 Issue 拆解
│   └── spec-gate-eli5.html          # 零基础 ELI5+ 交互式图解页面（离线独立 HTML）
├── spec/
│   └── ears-spec-standard.md        # 8 段式 EARS spec.md 规范标准（英文）
├── template/
│   ├── spec.md                      # 可直接复制且通过 lint 的 8 段式 EARS 模板
│   └── skill/SKILL.md               # Open Agent Skills 起始模板
├── skills/                          # 可移植技能（可挂载至 .claude/skills 或 Codex skills）
│   ├── spec-author/                 # SKILL.md + references/writing-rules.md
│   ├── spec-implement/              # SKILL.md + references/handoff-checklist.md
│   ├── spec-verify/                 # SKILL.md + references/oracle-decoupling.md
│   └── fcr-gate/                    # SKILL.md + references/failure-taxonomy.md
├── specgate/                        # 零依赖 Python 3.10+ CLI 与库
│   ├── __init__.py                  # 导出 @capability 装饰器
│   ├── __main__.py                  # python -m specgate 入口
│   ├── spec_lint.py                 # 8 段式 EARS 规约静态检查
│   ├── api_audit.py                 # 黑盒测试 AST 审计
│   ├── stub_check.py                # 3-gate：非平凡性(stub 0%) & 可解性(ref 100%)
│   ├── fcr.py                       # 能力级 FCR 计算、hand-off 检测与 JUnit 解析
│   └── cli.py                       # argparse 命令行入口
├── examples/kv-ledger/              # 端到端双视图事务 KV 账本示例
└── tests/                           # 单元测试（python -m unittest）
```

---

## 快速开始（Quick Start）

仅需 Python 3.10+（零第三方依赖，无需 `pip install` 即可直接运行）：

```bash
# 1. 运行 specgate 自身单元测试
python -m unittest discover -s tests -v

# 2. 校验 8 段式 EARS 规约（示例与模板均应 0 错误）
python -m specgate lint examples/kv-ledger/spec.md
python -m specgate lint template/spec.md

# 3. 审计黑盒测试是否仅使用公开 API 且完整标注 @capability
python -m specgate audit examples/kv-ledger/spec.md examples/kv-ledger/tests/test_blackbox.py

# 4. 执行 3-gate 检查：纯接口 stub 必须 0% 通过，参考实现必须 100% 通过
python -m specgate stub-check --spec examples/kv-ledger/spec.md --tests examples/kv-ledger/tests/test_blackbox.py --stub-path examples/kv-ledger/stub --ref-path examples/kv-ledger/reference

# 5. 计算能力级 FCR（参考实现：100% 通过、门禁通过）
python -m specgate fcr --tests examples/kv-ledger/tests/test_blackbox.py --target-path examples/kv-ledger/reference --min-fcr 1.0

# 6. 对比 buggy_submission（高 Pass Rate、低 FCR、检出 Hand-Off Failure）
python -m specgate fcr --tests examples/kv-ledger/tests/test_blackbox.py --target-path examples/kv-ledger/buggy_submission
```

同样支持通过 `--junit-xml` 与 `--manifest` 接入多语言测试结果（Go / TypeScript / Rust / Java）：

```bash
python -m specgate fcr --junit-xml report.xml --manifest manifest.json --min-fcr 0.9 --json
```

退出码约定：`0` 通过，`1` 门禁失败，`2` 参数错误或文件缺失。所有子命令均支持 `--json` 输出结构化结果。

---

## 路线图（M1–M4）

完整验收标准与 Issue 拆解见 [docs/roadmap.md](docs/roadmap.md)。

| 里程碑 | 主题 | 状态 / 目标 |
| --- | --- | --- |
| **M1** | Foundation & MVP | 8 段式 EARS 规范、4 个核心 Skills、零依赖 `specgate` CLI、`kv-ledger` 示例与 CI |
| **M2** | Multi-Language Adapters | Go / TypeScript / Rust / Java 的 JUnit/Manifest 生成器与跨语言示例 |
| **M3** | Independent Oracle Automation | 干净上下文 Spec-to-Test 运行配方与反记忆化 Spec Mutation 检查器 |
| **M4** | CI/CD Gate & Ecosystem Plugins | GitHub Action composite wrapper、PR 报告模板与第二套多视图真实示例 |

---

## 致谢与许可

- 方法论实证数据引用自 SpecBench（`arXiv:2612.13254v1`，Alibaba Group，2026 年 12 月）。
- 本项目采用 [MIT License](LICENSE)（Copyright © 2026 `3199227401`）。
