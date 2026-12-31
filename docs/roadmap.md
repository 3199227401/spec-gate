# Roadmap（M1–M4）

`spec-gate` 的演进目标是在保持**零第三方依赖、跨代理可移植**的前提下，逐步覆盖多语言评估、自动化干净上下文测试生成以及 CI/CD 门禁生态。

---

## M1：Foundation & MVP（当前阶段 / 已规划交付）

**目标**：打通单仓完整的 SpecBench 方法论闭环，可在 Python 3.10+ 环境下零依赖运行全部 4 个核心命令并验证真实对比案例。

### 核心交付

- [x] `docs/methodology.md`：SpecBench (`arXiv:2612.13254v1`) 深度提炼与公式说明。
- [x] `spec/ears-spec-standard.md` 与 `template/spec.md`：8 段式 EARS 规范及可通过 `lint` 的模板。
- [x] 4 个开放 Agent Skills：`spec-author`、`spec-implement`、`spec-verify`、`fcr-gate` 及 `references/*.md`。
- [x] 零依赖 CLI `specgate`：`lint`、`audit`、`stub-check`、`fcr`（支持 unittest 直跑与 `--junit-xml` + `--manifest`）。
- [x] `examples/kv-ledger/` 端到端演示：复现高 `Pass Rate`、低 `FCR` 与 Hand-Off Failure。
- [x] `tests/test_specgate.py` 与 `.github/workflows/ci.yml`。

### 验收标准

- `python -m unittest discover -s tests -v` 全部通过（exit 0）。
- `python -m specgate lint` 对 `examples/kv-ledger/spec.md` 与 `template/spec.md` 均返回 0 错误。
- `python -m specgate audit` 对 `examples/kv-ledger/tests/test_blackbox.py` 返回 0 错误。
- `python -m specgate stub-check` 确认 stub 通过率 0%、reference 通过率 100%。
- `python -m specgate fcr` 确认 `reference` 为 `FCR=100%, Res=1`，`buggy_submission` 为 `Pass>=80%, FCR=33.3%, Res=0` 且至少检出 1 个 Hand-Off Failure。

---

## M2：Multi-Language Adapters（JUnit / Go / TS / Rust）

**目标**：把 `specgate fcr --junit-xml --manifest` 扩展为面向多语言团队的开箱即用工作流，覆盖 SpecBench 的主流编译与脚本语言。

### 计划 Issue 拆解

1. **Go / Rust / TypeScript manifest 生成器**
   - 从 `go test -json`、`cargo test` / `nextest` JUnit、Vitest/Jest JUnit 与测试命名注解自动生成 `manifest.json`。
   - 保持 `specgate` 核心零第三方依赖，适配器全部使用 Python stdlib。
2. **强类型公共接口签名校验（Signature Lock）**
   - 针对 Rust/Java/TS/Go 场景下 59/91 零分运行来自接口不匹配的问题，新增轻量签名检查指引与示例。
3. **跨语言最小示例集**
   - 新增至少 1 个 TypeScript 或 Go 的 `stub` / `reference` / `buggy_submission` 对照样例。

### 验收标准

- 至少支持 Go 与 TypeScript 两种语言的 JUnit + manifest 端到端 `fcr` 计算与 Hand-Off Failure 检测。
- 在无第三方依赖下通过 CI 矩阵验证。

---

## M3：Independent Oracle Automation & Mutation Testing

**目标**：将 `spec-verify` 的干净上下文规则固化为可重复执行的自动化配方，并加入反记忆化检查。

### 计划 Issue 拆解

4. **Spec-to-Test Clean-Context Runner 配方**
   - 提供可复制的子代理/独立工作目录执行脚本与提示词模板，机械化隔离实现源码目录，防止同源阅读盲区。
5. **Spec Mutation 反记忆化检查器**
   - 为 `spec.md` 提供受控变异清单（例如反转默认值、调整错误类型或边界开闭），验证代理是否真正依据规约而非预训练记忆编码与写测试。

### 验收标准

- Clean-context runner 在执行黑盒测试生成时仅暴露 `spec.md` 与 `Public API`。
- 至少 1 个示例附带 mutated spec 及其差异断言验证。

---

## M4：CI/CD Gate & Ecosystem Plugins

**目标**：降低团队接入成本，提供一键式 GitHub Action 与更贴近生产的双视图示例。

### 计划 Issue 拆解

6. **GitHub Action Composite Action Wrapper**
   - 封装 `specgate lint`、`audit`、`stub-check` 与 `fcr --min-fcr` 为可复用 composite action，并在 PR 中输出结构化 FCR / Hand-Off Failure 摘要。
7. **真实世界多视图基准示例 #2**
   - 增加一个贴近日常后端/工具链开发的复杂示例（包含更多跨视图不变量与边界错误路径，贴近 SpecBench 中位数 8 条不变量）。

### 验收标准

- 任意仓可通过 10 行以内 workflow 引用完成 `spec-gate` 门禁。
- 示例 #2 同时提供 `reference`、`stub` 与典型 `buggy_submission` 复现。
