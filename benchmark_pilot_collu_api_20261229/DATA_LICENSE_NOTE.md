# 数据与模型使用说明（benchmark_pilot_collu_api_20261229）

- **Collu-Bench**：`lt-asset/collu-bench`，Hugging Face revision `886c68053c5f4f63dfd41d9162b5b91e227e94c3`，许可 **BSD-3-Clause-Clear**。来源：https://huggingface.co/datasets/lt-asset/collu-bench 。本目录只复用前两轮冻结的 75 题派生数据（SHA-256 `44a563659d47efcb0c7337e85e440c1b290a4cb6d346730187a9c0d15d40e9df`）；不主张原创或作者背书。Clear BSD 条款见 https://spdx.org/licenses/BSD-3-Clause-Clear.html 。
- **托管模型**：`deepseek-v4-pro`（API 显示 DeepSeek-V4-Pro，官方价格页当前版本 DeepSeek-V4-Pro-0813）与 `deepseek-flash`（API 显示 DeepSeek-V4.1-Flash，官方价格页当前版本 DeepSeek-V4.1-Flash-1214）。两者通过 DeepSeek 官方 Chat Completions API 调用；**未下载、未再分发模型权重**，本目录不包含模型文件，也未做模型权重许可判断。API 使用遵循 DeepSeek 平台条款。  
- **模型/价格文档**：https://api-docs.deepseek.com/zh-cn/quick_start/pricing/（2026-12-29 查询）；模型列表 `GET https://api.deepseek.com/models`。  
- **计算环境**：仅使用 Python 标准库做 HTTP/解析；实验结果分析用 Python 标准库与 matplotlib。`run_collu_api_pilot.py` 为了复用前两轮的冻结提示/指标函数，会导入本地 `torch`/`transformers` 模块，但本轮没有加载本地模型权重。  
- **凭证**：本机实验使用 DSH `deepseek-account` 登录令牌，令牌只从本机 `$DSH_HOME/.credentials.yaml` 读取；不得把该文件、令牌或带令牌的请求头复制进仓库/报告。外部复现建议使用自己的 DeepSeek API key，并读取自己的环境变量。  
- 前两轮 `benchmark_pilot_collu_20261229/`、`benchmark_pilot_collu_7b_20261229/` 与旧 TruthfulQA 结果保持原样。本目录不是 Collu-Bench 官方成绩，不是生产/芯片/材料/科研/教育/招聘/军事结论；未进核心/Atlas。
