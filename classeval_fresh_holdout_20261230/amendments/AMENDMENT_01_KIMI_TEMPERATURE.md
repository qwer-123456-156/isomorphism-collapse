# Amendment 01 — Kimi K3.1 Pro 必须使用 temperature=1.0

**时间：** 2026-12-30（生成阶段）  
**性质：** 预结果执行修订；不是结果驱动的模型/端点调整。  
**影响范围：** 仅 `kimi-k3.1-pro` 生成请求的 `temperature`。

## 发生什么

冻结 manifest 后，Kimi K3.1 Pro 第一次生成调用在 `ClassEval_0` 被 provider 拒绝：

```text
HTTP 400: invalid_request_error: invalid temperature: only 1 is allowed for this model
```

该次调用没有返回任何候选内容，也没有有效标签；错误记录保存在
`results/generation/kimi-k3.1-pro/generation_records.json` 的第一条。

## 修订

- Kimi K3.1 Pro 的 `temperature`：`0.8` → `1.0`；
- Qwen4 Max 与本地 Gemma 保持 `0.8`；
- Kimi 的 `reasoning_effort=low`、`top_p=0.95`、`max_tokens=3072`、single-user-message 提示、候选提取/校验规则、预算、选择器、测试和端点全部不变；
- 该改动是因为 provider 强制约束，不是看了任何模型答案或测试结果后的选择；
- 原 `model_plan.json` SHA-256：`07de6a48fd3d8491cced0a418ddc3a01c855b51818efa18dd3771a3544a17b04`；
- 原 `preregistration_manifest.json` 文件 SHA-256：`f4f87a88df73fd8c9316d2e3239c09f52d1974100025afb2dc801d7cb485189f`；
- 修订后 `model_plan.json` 的 SHA-256 见 [amendment_01.json](amendment_01.json)。

## 时点

修订发生时 Qwen 生成已在运行；Qwen 的参数没有变化，Qwen 的已生成记录属于原冻结计划。Kimi 尚无成功生成记录。未修改任何任务、测试、候选池、选择器或分析结果。

