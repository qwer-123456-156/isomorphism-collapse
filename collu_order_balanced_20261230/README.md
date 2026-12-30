# 候选呈现顺序循环平衡扩展

**状态：** PREREGISTERED；结果待运行。  
**日期：** 2026-12-30。  
**目的：** 在原 fresh holdout 的 120 题上补齐候选顺序的循环移位，使每个候选在每个 presentation position 上等暴露，检验原结果和接口归一化覆盖提升是否依赖特定顺序。  
**范围：** 仅 DeepSeek `deepseek-v4-pro` / `deepseek-flash`；每模型 474 次额外调用；不改题目、候选、提示、测试或原始记录。  
**预算：** 每模型上限 ¥1.00。

详细设计见 [PROTOCOL_20261230.md](PROTOCOL_20261230.md)，调用脚本见 [run_order_extension.py](run_order_extension.py)。结果与限制将在运行后写入本目录。
