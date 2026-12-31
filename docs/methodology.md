# SpecBench 方法论深度提炼（arXiv:2612.13254v1）

本文提炼 Alibaba Group 发布的 **SpecBench**（`arXiv:2612.13254v1`，2026 年 12 月）的核心实验数据、失败根因、工程定律、评估公式与规约写作规则，并说明 `spec-gate` 如何将这些实证结论转化为可执行的日常工程门禁。

---

## 1. 基准概况（Benchmark Snapshot）

| 维度 | 指标 |
| --- | --- |
| 任务规模 | **150** 个真实规格化编码任务，横跨 **5** 种语言：**67** Python、**28** TypeScript、**24** Rust、**17** Java、**14** Go |
| 测试与能力 | **16,597** 个测试（**54%** `atomic` / **44%** `integration`），共 **1,962** 个能力（capability） |
| 单任务中位数 | **97** 个测试（**45.5** atomic、**43.0** integration）、**3,796** 词规约、**12.5** 个能力、**8.0** 条跨视图不变量（cross-view invariants） |
| 评测配置 | **6** 个前沿模型 × `mini-swe-agent v2.4.6` 与 CLI 代理（`Claude Code v2.1.259` / `Codex CLI v0.154.0`） |
| 最佳闭源配置 | `Claude Opus 5 + mini-swe-agent`：**Pass 91.9%**，**FCR 73.2%**，**Resolved 8.7%（13/150）** |
| 最佳开源权重 | `Kimi K3 + Claude Code`：**FCR 62.0%** |
| 未解难题 | **118/150** 个任务未被任何评测配置完全解决 |

> **核心结论**：前沿模型已经擅长把“大部分单元测试写绿”，但距离“把规约承诺的每个能力都完整交付”仍有巨大鸿沟。

---

## 2. 评估公式（Metrics）

设程序实现为 $P$，全部测试集合为 $T$，能力集合为 $C$，每个能力 $c \in C$ 对应测试子集 $T_c \subseteq T$，单个测试通过指示函数为 $r(t, P) \in \{0, 1\}$：

$$\text{Pass}(P) = \frac{1}{|T|} \sum_{t \in T} r(t, P)$$

$$\text{FCR}(P) = \frac{1}{|C|} \sum_{c \in C} \prod_{t \in T_c} r(t, P)$$

$$\text{Res}(P) = \prod_{t \in T} r(t, P)$$

三个指标的关系与意义：

- **`Pass(P)`（测试通过率）**：对每个测试等权平均。当某个能力下 10 个测试过了 9 个、挂了 1 个边界或交接测试时，`Pass` 仍高达 90%。
- **`FCR(P)`（Full-Capability Rate，全能力完成率）**：一个能力只有在其**全部**测试（包括 atomic、integration 与错误语义测试）均通过时才计为 1。这是“可用性”而非“进度”的度量。
- **`Res(P)`（Resolved，完全解决率）**：整个任务 100% 测试全过才为 1，用于衡量端到端零缺陷交付率。

在 `spec-gate` 中，`python -m specgate fcr` 会同时输出这三项指标，并支持 `--min-fcr <float>` 在 CI 中直接卡门禁。

---

## 3. 五大失败根因（5 Failure Root Causes）

### 根因一：通过率虚高掩盖未完成能力（The Pass-Rate / FCR Gap）

- 在所有测试通过率 **≥95%** 的运行中，仍有 **84.9%（519/611）** 至少失败 **1 个能力**。
- 在各评测配置下，`FCR` 系统性地落后 `Pass Rate` **19–32 个百分点（pp）**。
- 以最强配置 `Claude Opus 5 + mini-swe-agent` 为例：`Pass 91.9%` 看似接近完成，但 `FCR` 只有 `73.2%`，真正完全解决的任务仅 `8.7%（13/150）`。

### 根因二：跨组件交接失败（Hand-Off Failures）

- 集成测试占全部测试的 **44.5%**，但在仅差 1–2 个测试就通过的能力中，占了失败的 **52.1%**。
- 在标注的多组件集成失败案例中，**60.0%** 发生在其依赖的所有底层原子测试（`atomic`）**全部通过**的情况下。
- 代理自写测试时存在严重结构偏差：跨能力测试仅占 **18.3%**，仅为 SpecBench（**36.1%**）的一半左右。

这意味着局部函数正确不代表系统正确；状态传递、回滚、错误传播和跨视图一致性（如 API 与 CLI 视图）是最容易失守的交接面。

### 根因三：错误实现与边界缺失（Failure Anatomy）

对 1,000 个抽样失败案例归因，其中 **948** 个可明确归类：

| 一级分类 | 占比 | 二级细分 |
| --- | --- | --- |
| **代码存在但行为错误**（Code exists, wrong behavior） | **71.5%** | 错值（wrong value）**41.4%**、错状态（wrong state）**14.0%**、错错误语义（wrong error）**12.1%**、崩溃（crash）**4.0%** |
| **未实现**（Not implemented） | **22.7%** | 其中非法输入 / 错误条件未实现占 **38.0%**，边界值未实现占 **21.2%** |
| **缺失接口**（Missing interface） | **5.8%** | 公共符号、方法或签名与规约不符 |

此外，在全部 **1,800** 次运行中有 **91** 次零分运行（其中 **59** 次集中在 Rust / Java 这类强类型编译语言），首要原因是**公共接口不匹配（36/91）**。

### 根因四：同源阅读盲区（Same-Reading Blind Spot）

- 在 1,800 次运行中，**1,771/1,800** 由代理自行判定完成并提交。
- **79.2%** 的代理在提交前通过了 **100%** 自己写的测试，但这些提交的平均 `FCR` 只有 **60%**，与整体平均 **59%** 几乎没有区分度。
- 代理往往在仅完成 **7%–19%** 的工具调用后就开始修改代码，尚未通读全文规约就固化了错误心智模型。
- 在单测失败案例中，代理自测仅在 **31.5%** 的情况覆盖了实际失败的那条需求；并且在 **200/299** 的案例里，自测**断言了与实现相同的错误输出**。

同一段上下文同时负责“理解规约写代码”和“理解规约写测试”，只会把同一次误读复制两份。

### 根因五：堆预算不等于提质量（Diminishing Returns of Spend）

- 增加额外步数（extra steps）仅在 **2/12** 的配置中超越中位 FCR。
- 增加额外测试运行（extra test runs）仅在 **3/12** 的配置中超越中位 FCR。
- 成本与 FCR 不成正比：`Claude Opus 5` 平均 **$11.20/run**（**73.2%** FCR），而 `GPT 5.6 Sol` 仅 **$1.08/run**（**66.6%** FCR），`Qwen 3.8 Max` 反而高达 **$13.02/run**（**59.7%** FCR）。

---

## 4. 五条工程定律（5 Engineering Laws）

1. **能力全过定律**：用 `FCR` 而非 `Pass Rate` 做验收门禁；一个能力内只要有 1 条边界或集成测试失败，该能力视为未交付。
2. **先读全、先锁接口定律**：动笔实现前必须分段通读全部 8 段规约，第一步先锁定公共 API 与异常类型，杜绝 Rust/Java/强契约场景下的接口失配零分。
3. **交接显式化定律**：每实现一个能力，必须同步核对状态模型、错误语义与跨视图不变量；测试必须显式覆盖跨能力交接（target ≥35% integration）。
4. **验证解耦定律（Oracle Decoupling）**：黑盒测试必须由**未读实现源码**的独立上下文基于 `spec.md` 生成，并用 AST 审计拦截私有符号访问。
5. **反记忆化与三道门禁定律**：规约变更（spec mutation）可击穿预训练记忆；测试套件本身必须通过 **3-gate QC**：
   - **可解性（Solvability）**：参考实现（reference）100% 通过。
   - **非平凡性（Non-triviality）**：仅保留公共签名抛 `NotImplementedError` 的 stub 必须 0% 通过（100% 失败）。
   - **规约对齐（Spec alignment）**：静态审计 + 人工复核，确保测试只断言规约声明的公共契约。

---

## 5. Table 6 规约写作规则（Writing Rules Summary）

SpecBench Table 6 的核心写作准则被直接固化在 [spec/ears-spec-standard.md](../spec/ears-spec-standard.md) 与 `specgate lint` 中：

| 规则维度 | 要求 | `spec-gate` 落地方式 |
| --- | --- | --- |
| **8 段结构完整** | 必须包含 Product Overview、Non-Goals、Example Workflows（≥2）、Capabilities（≥2，如 `C01`/`C02`）、State Model、Error Handling、Cross-View Invariants（≥5）、Public API | `specgate lint` 强制检查 8 个 `##` 标题及最小条目数 |
| **EARS 规范动词** | 需求条款必须使用 `must` / `shall` / `returns` / `raises` 表达确定性行为 | 每个能力小节至少包含 1 个规范动词 |
| **禁用模糊情态词** | 禁止在需求段出现 `can` / `may` / `should` / `typically` / `in most cases` | `specgate lint` 按词边界正则报错（跳过行内代码与代码块） |
| **显式失败路径** | 明确无效输入、边界条件、冲突状态与抛出的异常类型/状态码 | `Error Handling` 必选章节 + `spec-verify` 重点测边界与非法输入 |
| **只写公共事实** | 只描述外部可观察行为，不泄漏内部算法、私有辅助函数、文件布局或 `repr` 格式 | `specgate lint` 对 `internal algorithm`、`private helper`、`file layout`、`repr formatting` 发出警告 |
| **规约覆盖上游默认** | 当任务故意修改某个已知库的默认行为（spec mutation）时，必须明确写清偏离点 | `spec-author` 与 `spec-verify` 以 `spec.md` 为唯一真相源 |
| **能力与类型标注** | 每个测试标注所属能力 ID、`atomic`/`integration` 及依赖的 `depends_on` | `@capability("C01", kind="integration", depends_on=(...))` |

---

## 6. spec-gate 如何打破“同源阅读盲区”

`spec-gate` 用一条四步闭环把代理的“写代码 → 自测 → 自提交”拆分为互不污染的阶段：

1. **`spec-author` + `specgate lint`**：先把模糊需求变成零模糊词、结构完整的 8 段式 EARS `spec.md`，消除“规约本身就含糊”导致的双重解读。
2. **`spec-verify`（干净上下文） + `specgate audit`**：在独立子代理或新会话中生成测试，**硬性禁止读取实现源码**；再用 AST 审计拦截任何私有 `_` 符号、未声明子模块或非 `self`/`cls` 私有属性访问，并确保每个 `test_*` 都有合法 `@capability` 标签。
3. **`specgate stub-check`**：用接口级 `stub` 验证测试非平凡性（必须 0% 通过），用参考实现验证可解性（必须 100% 通过），防止写出永远通过的空测试或与规约矛盾的坏测试。
4. **`spec-implement` + `specgate fcr`**：先通读规约、锁定公共 API，再逐能力实现并按 `FCR` 验收；只要某个 `integration` 测试在全部 `depends_on` 的 `atomic` 测试通过后失败，立即报出 **Hand-Off Failure**，把 60% 最难察觉的跨组件缺陷直接暴露在报告首页。
