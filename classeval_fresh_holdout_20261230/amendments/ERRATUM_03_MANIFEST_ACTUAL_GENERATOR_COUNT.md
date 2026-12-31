# Erratum 03 — manifest 中本地生成器数量的措辞错误

**性质：** 文字勘误；不改变任何数据、模型、参数或结果。

预注册 manifest 的 `limitations_at_freeze` 与 `design_reference.frozen_changes`
两处写得像是有“two / two local/API ... plus one local”生成器。实际冻结的模型计划是：

| 生成器 | 类型 |
|---|---|
| `kimi-k3.1-pro` | 托管 API |
| `qwen4-max` | 托管 API |
| `gemma-2-2b-it-q4km` | 本地 CPU llama.cpp |

因此三个生成器中只有 **1 个本地小模型**、2 个托管 API 模型。实际调用、预算、
候选池和统计脚本均以 [model_plan.json](../model_plan.json) 为准；本勘误只修正
manifest 的文字计数，不改原 manifest 文件或其哈希。

