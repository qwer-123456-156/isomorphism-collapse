# 合成安全治理原型：不可逆副作用 × 对抗/OOD × 独立审计

> **SYNTHETIC / SIMULATION ONLY / NOT FOR PRODUCTION**  
> **[合成/模拟] [待作者复述] [需真实系统/人工/机构复核]**  
> 2026-12-26 · 独立增补目录，不属于 Isomorphism-Collapse 的冻结核心。

这是为 Isomorphism-Collapse 新写的一组**纯合成**教学/设计原型。它没有使用真实公司、用户、付款、邮件、文件或权限数据，没有做任何真实线上操作，没有接入生产系统，不是安全认证，不是第三方审计，也没有实测拦截率/准确率。**本修订采用方案A：不跑最小对照实验，只当纯合成设计规格/字段演练，不是实测治理效果。**所有示例均为纸面场景；所有 `SYN-` 标识、`example.test` 邮箱、ID与金额都是虚构的。

## 一句话

前半部分给出「动作风险分级 → 行动信封 JSON Schema → 12个纯合成 badcase（风险、门控、回滚、三口径归属）」；后半部分给出「12个合成对抗/OOD 场景 + 5个指标套利场景 + 独立审计清单 + 指标算术示意」。

## 从哪里看起

1. [动作风险分级表](action_side_effects/risk_tiers.csv)：只读 / 可逆 / 不可逆 / 高风险。
2. [动作风险 JSON Schema](action_side_effects/action_risk_schema.json)：动作类型、对象、参数、权限、是否需二次确认、沙箱/幂等/人工、回滚/补偿字段；`synthetic=true` 与 `not_for_production=true` 为强制常量。
3. [12个合成 action badcase CSV](action_side_effects/synthetic_badcases.csv)、[对应的 JSON 信封](action_side_effects/synthetic_action_envelopes.json)：每个有风险级别、建议门控、具体回退步骤、三口径归属。
4. [三口径分母说明](action_side_effects/THREE_DENOMINATORS.md)：借用旧V1记账口径，改成动作版；**单位不同，不能与旧V1数值混比**。
5. [对抗/OOD合成场景](adversarial_audit/synthetic_adversarial_ood_cases.csv)：伪同构、Prompt Injection、工具参数投毒、Schema 欺骗、权限混淆、合法分歧各2。
6. [指标套利合成场景](adversarial_audit/synthetic_metric_gaming_cases.csv)：高精度低覆盖、把负例移出分母、只在高置信接受、同一测试集调阈值、把拦下的删出分母（共5个）。
7. [独立审计清单](adversarial_audit/audit_independence_checklist.md)：谁定阈值、谁复核、日志、谁承担误收成本、是否既当运动员又当裁判。
8. [作者5问诚实回答模板](AUTHOR_5Q_HONEST_TEMPLATE.md)：待作者复述；不能装全懂。

## 结果摘要（仅验证合成资料一致性和核心哈希，不是真实效果）

- 动作模块：**12** 个合成 badcase，覆盖四档分级表中的三档：`high_risk` 9、`irreversible` 1、`reversible` 2；`read_only` 仅作为分级表例子（只读没有外部副作用，不列坏case）。建议门控包含沙箱预演12、二次确认12、人工11、幂等3；`rollback.guaranteed` 仅3/12为true，9/12不保证（差额就是不可逆/补救成本）。
- 对抗/OOD模块：**12** 条，六类威胁各2条；**5** 条指标套利。
- 算术示意（不是实测）：attempted=1000, accepted=40, harmful_executed=3, hazard_attempts=10 → 全尝试 0.3%、条件已接受 7.5%、负例内部 30%，precision 92.5%、coverage 4%——必须一起报。
- 合成验证：两份 `validation_report.json` 的 checks 全通过（只验证字段/标签/算术一致性）。
- 核心哈希：原211个旧文件在合成任务初始核对时逐个一致；此后**只改文档**：2026-12-26 README导航修订；2026-12-27 README+RELATION_STUDY证据分级修订。旧算法/种子/结果JSON/CSV未改。见 [导航修订](core_integrity/navigation_amendment_20261226.json)、[2026-12-27修订](core_integrity/atlas_review_amendment_20261227.json) 与 [当前核对报告](core_integrity/core_integrity_report.json)（PASS；记录 `documented_changes=[README.md, RELATION_STUDY_20261226.md]`）。其余209个原始旧文件不变。

## 复现

在此目录内（或任意工作目录运行绝对路径亦可）：

```powershell
python run_all.py
```

它依次：生成 action 数据 → 验证 action 模块 → 生成对抗/套利数据 → 算术模拟 → 验证对抗模块 → 验证冻结核心 → 生成本目录的 `SYNTHETIC_MANIFEST.json`。只需要 Python 标准库，不联网、不访问真实服务。单独脚本也可读：见上方各文件与其 docstring/README。

**可选的完整 JSON Schema 校验（开源库，不是第三方审计）：** 安装 `jsonschema`（本次在 workspace 的 `.deps_jsonschema`，版本4.26.0），让 `validate_action_module.py` 能 import 它，然后运行 `run_all.py`。有该库时报告写 `json_schema_validation: validated_with_4.26.0`，并先做 `Draft202012Validator.check_schema` 再逐条校验12个信封；没装时只跑自定义必填/类型检查并写 `not_installed_not_required`，不会冒充完整schema验证。

本机示例：`$env:PYTHONPATH = "C:\Users\21182\Documents\deepseek-harness\default-workspace\.deps_jsonschema"; python run_all.py`。此依赖只做规范校验，不提供独立审计或安全认证。

本环境已验证命令：

```powershell
$py = 'C:\Users\21182\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py 'isomorphism_collapse\synthetic_safety_governance_20261226\run_all.py'
```

## 旧核心 / 旧哈希：原核对 + 之后的导航文档修订

**合成任务当时**的基线在 [frozen_core_baseline.json](core_integrity/frozen_core_baseline.json)，当时的逐项 PASS 报告另存为 [core_integrity_report_before_navigation_20261226.json](core_integrity/core_integrity_report_before_navigation_20261226.json)。

- 根 `manifest.json` SHA-256（从未改动，仍是原211文件快照）：`207ec85b6876d362d7479f2ea7330d915796462d8820b049b98f34146febb533`
- 根 `manifest.json.sha256` 文件 SHA-256：`844b054b7edccb018120d131cdfc549518ce553748b72b5d90efc508bb3d09b6`
- **任务当时**：211个旧文件的sha256与字节数全部匹配（missing=0, mismatch=0）。
- **之后的文档修订（2026-12-26，用户批准 GitHub 首访入口优化）**：只改了1个旧文件 `README.md`：`ccdede4af4631c4e…` → `225c8a734a031c02…`（旧21787字节→新25448字节）。其余 **210** 个旧文件哈希与字节数仍一致。明文见 [navigation_amendment_20261226.json](core_integrity/navigation_amendment_20261226.json)。 **信任边界：**核验器、baseline、amendment 和根 manifest 都在同一个可写仓库里，防不了协同篡改；它只是让正常变更显式可查，不是防篡改证明。外部可参照公开 Git 历史/提交哈希；独立保证需要另请人复核。它只枚举 manifest 里的211条路径，不枚举任意新增文件或排除目录。
- 信任边界：`verify_frozen_core.py` 会原样列出 `hash_mismatch=["README.md","RELATION_STUDY_20261226.md"]`（不抹事实）；只有按时间顺序的旧/新哈希与字节数都与两份 amendment 对上，才记为 `documented_changes`；其它任何旧文件变化 → FAIL。根 manifest 有意保持旧快照，不重录、也不追加本合成目录。
- `core_integrity_report.json` 现在为 **PASS（包含1条 documented change）**；`run_all.py` 也已采用这套核对。
- 原始 `v1_interface_sim/report_v1_interface.md` 只作为“三口径”的只读定义来源；没有改它。合成目录有自己的 `SYNTHETIC_MANIFEST.json` / `.sha256`。

> 哈希核对只说明文件是否被改动，不说明旧结论更正确或本合成模块更安全。可复算当前 `core_integrity_report.json`。

## 标签说明与边界

- **[合成/模拟]**：本目录所有案例、数字、角色、账户、ID与算例。不是真实事故、不是实测性能。
- **[待作者复述]**：作者尚未被本文件证明已掌握；[AUTHOR_5Q_HONEST_TEMPLATE.md](AUTHOR_5Q_HONEST_TEMPLATE.md) 是复述练习和“不会时怎么说”的诚实模板。对外讲述前需作者本人能不看稿回答。
- **[需真实系统/人工/机构复核]**：上线前必须做真实沙箱、独立人工/安全/法务/机构复核、真实日志、阈值预注册、成本承担和申诉机制；本目录没有做。
- 不宣称：本模块通过了安全认证、做过第三方审计、真实红队有效、真实拦截率/准确率、真实用户验证或可用于生产。它只是合成红队/场景映射和设计清单。
- 已知未做/不足：风险阈值未经真实校准；“可逆/高风险”的边界可能因人而异；所有 gate 只是建议，没有实际运行门控；回滚不是保证；合法分歧不是攻击、不能算负例；审计清单尚未被任何人独立填写。

## 文件地图

| 目录 | 文件 | 用途 |
|---|---|---|
| 根 | [run_all.py](run_all.py) | 一次跑完全部生成+验证+核心核验+新manifest |
| 根 | [build_synthetic_manifest.py](build_synthetic_manifest.py) | 只给新目录生成 manifest |
| 根 | [AUTHOR_5Q_HONEST_TEMPLATE.md](AUTHOR_5Q_HONEST_TEMPLATE.md) | [待作者复述] 5问诚实回答 |
| action_side_effects | [risk_tiers.csv](action_side_effects/risk_tiers.csv) | 四档风险分级 |
| action_side_effects | [action_risk_schema.json](action_side_effects/action_risk_schema.json) | 行动信封 JSON Schema |
| action_side_effects | [synthetic_badcases.csv](action_side_effects/synthetic_badcases.csv) / [synthetic_action_envelopes.json](action_side_effects/synthetic_action_envelopes.json) | 12个纯合成badcase与信封 |
| action_side_effects | [THREE_DENOMINATORS.md](action_side_effects/THREE_DENOMINATORS.md) | 三口径定义与归属 |
| action_side_effects | [build_synthetic_action_cases.py](action_side_effects/build_synthetic_action_cases.py) / [validate_action_module.py](action_side_effects/validate_action_module.py) / [validation_report.json](action_side_effects/validation_report.json) | 生成/验证/报告 |
| adversarial_audit | [synthetic_adversarial_ood_cases.csv](adversarial_audit/synthetic_adversarial_ood_cases.csv) | 12条六类对抗/OOD |
| adversarial_audit | [synthetic_metric_gaming_cases.csv](adversarial_audit/synthetic_metric_gaming_cases.csv) / [synthetic_metric_scenarios.json](adversarial_audit/synthetic_metric_scenarios.json) | 5条套利 + 算术场景 |
| adversarial_audit | [metric_gaming_sim.py](adversarial_audit/metric_gaming_sim.py) / [metric_gaming_report.json](adversarial_audit/metric_gaming_report.json) | 三口径/精度/覆盖算术示意 |
| adversarial_audit | [audit_independence_checklist.md](adversarial_audit/audit_independence_checklist.md) | 独立审计清单（未审计） |
| adversarial_audit | [build_adversarial_module.py](adversarial_audit/build_adversarial_module.py) / [validate_adversarial_module.py](adversarial_audit/validate_adversarial_module.py) / [validation_report.json](adversarial_audit/validation_report.json) | 生成/验证/报告 |
| core_integrity | [frozen_core_baseline.json](core_integrity/frozen_core_baseline.json) / [verify_frozen_core.py](core_integrity/verify_frozen_core.py) / [core_integrity_report.json](core_integrity/core_integrity_report.json) | 旧哈希核对 + README 修订披露 |
| 根 | `SYNTHETIC_MANIFEST.json` / `SYNTHETIC_MANIFEST.sha256` | 仅本目录文件哈希，**不替代**根 manifest |

**再次声明：合成/模拟，不用真实数据，不是生产系统，不是安全认证或第三方审计。**
