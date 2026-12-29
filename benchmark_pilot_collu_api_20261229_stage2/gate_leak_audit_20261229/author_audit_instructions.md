# 作者单人审计 · 填写说明（[作者待填写]）

**状态：工作簿已准备，作者尚未填写。** harness 不能代替作者做判断、计时或口述；本文件只给操作说明。

## 顺序

1. **先不要打开** `badcase_taxonomy.json`、`gate_leak_evidence.json`、`author_audit_key.json`。  
2. 打开 `author_audit_dossier.md`，先完成 19 个 leak 条目（L01–L19），再完成 12 个复核队列条目（R01–R12）。  
3. 每项计时（不要预先把时间写进去）；把判断填进 `author_audit_form.csv` 对应行。  
4. 全部完成后，再打开密钥/预审文件对照；把分歧与理由写在 `notes_or_disagreement_reason`。  
5. 最后填写你自己的口述自检日期与录音编号（见 `author_5q_collu_api_pilot.md`），未录音/未口述就标未完成。  

## 判断口径

- **gate_leak（L）**：官方完整测试判它错，但它通过了 visible 测试。请判断：  
  - 候选是否确实违反题目规范（yes/no/uncertain）；  
  - 若 hidden 测试要求的行为不能从题面推出，visible/hidden 是否公平（fair/unfair/uncertain）；  
  - 你的处置：接受官方标签 / 拒绝官方标签 / 需要纠正规范或测试；不要求你改代码。  
- **review_queue（R）**：I1 因 visible 测试失败把题送审。请盲审：  
  - 是否接受该候选、拒绝、或改选其他候选；  
  - 失败断言是否公平；  
  - 理由与耗时。  
- 不确定就写 uncertain，不要为了“漂亮”硬判；没有实际计时就留空，不要填估计值冒充实测。

## 记录位置

- 空白记录表：[author_audit_form.csv](author_audit_form.csv)  
- 证据与候选代码：[author_audit_dossier.md](author_audit_dossier.md)  
- 完成后才看：[author_audit_key.json](author_audit_key.json)、[badcase_taxonomy.json](badcase_taxonomy.json)  
- 汇总/预审表：[gate_leak_summary.csv](gate_leak_summary.csv)  

## 重要

这是**作者单人非盲/半盲自查**，不是外部真人复核，不是人审协议的执行记录；不能外推人力成本或当成“真人已验证”。未填写的条目在最终交付中一律标 `[作者待填写]`。
