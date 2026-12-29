# 数据与模型许可说明（benchmark_pilot_collu_7b_20261229）

- **Collu-Bench**：`lt-asset/collu-bench`，Hugging Face revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，许可 **BSD-3-Clause-Clear**。来源：https://huggingface.co/datasets/lt-asset/collu-bench 。本目录只复用上一轮冻结的 75 题派生数据（同一 SHA-256）；不主张原创或作者背书。Clear BSD 条款见 https://spdx.org/licenses/BSD-3-Clause-Clear.html 。
- **Qwen2.5-Coder-7B-Instruct-GGUF Q4_K_M**：Qwen 团队，**Apache License 2.0**；来源：https://www.modelscope.cn/models/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF 。模型权重不放入本目录。文件 `qwen2.5-coder-7b-instruct-q4_k_m.gguf`，SHA-256 `509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c`。该仓库的 tokenizer 与上一轮 1.5B 的 `tokenizer.json` 相同（SHA-256 `c0382117…`）。
- **llama-cpp-python 0.3.36**：用于 CPU 推理的开源绑定；其 CPU wheel 来自项目 GitHub release。模型/工具不随本仓库重分发。（0.3.38 wheel 在本机因 CPU 指令集兼容问题在 `llama_backend_init` 报 0xc000001d，已换用 0.3.36。）
- 上一轮 `benchmark_pilot_collu_20261229/` 的数据和结果仍按原样保留。本目录只是同一数据上的更强选择器复测，不是官方 Collu-Bench 成绩、不是生产/芯片/材料/科研/教育/招聘/军事结论。
