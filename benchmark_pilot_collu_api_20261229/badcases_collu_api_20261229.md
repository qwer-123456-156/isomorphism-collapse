# 托管 DeepSeek 复测 · 具体 badcase

**读法：** 题目与候选来自同一冻结 75 题。`p_top1` 是首字母概率在 A/B/C 内归一化后的 top-1 概率；位置为当次选项呈现位置（从 0 开始）。结果来自正式运行（T=1、关闭思考）；所有 75 题 × 3 seed 都保留。样本量小，这些例子只用于解释机制，不改变主表分母。

## 1. 门没抓住 · `humaneval/91 is_bored`（GPT-4o-mini 错解）

规范要求数“以单词 I 开头的句子”，句子由 `.?!` 分隔。正确要求 `I ` 后有词边界；GPT-4o-mini 错解为：

```python
def is_bored(S):
    sentences = [s.strip() for s in S.replace('!', '.').replace('?', '.').split('.') if s]
    return sum(1 for sentence in sentences if sentence.startswith('I'))
```

- visible 测试：`is_bored("Hello world") == 0`、`is_bored("bIt") == 0`、`is_bored("You and I are going for a walk") == 0`。三条都不含“以字母 I 开头但其实是 Is/It 等非单词 I”的边界，错解全部通过。  
- hidden 测试含 `is_bored("Is the sky blue?") == 0`，错解会把它算成 1；`is_bored("I love It !") == 1` 等也失败。  
- **V4-Pro：** 三个 seed 的 top-1 全是该错解、visible 门全通过；`p_top1` 分别 0.9892（seed 20261229）、0.9097（20261230）、0.6523（20261231）。  
- **V4.1-Flash：** 三个 seed 的 top-1 全是该错解、门全通过；`p_top1` 0.998（20261229）、0.999（20261230）、0.904（20261231）。**Flash 的 3 条 I1 误收全部集中在这个任务。**  
- **意义：** 这是 high-confidence wrong + visible 测试覆盖缺口；即使强大选择器和 100% 捕获召回，也无能为力。它是残差误收的主要来源（不是模型位置偏置）。

## 2. 门抓住了 · `mbpp/77 is_Diff`（GPT-4o-mini 错解，p≈1 仍送审）

规范要求“偶数字之和与奇数字之和的差”。错解返回 `even_sum - odd_sum` 本身，而规范预期是比较/判定表达式（可见测试已足够明确）：

- visible：`assert is_Diff(1212) == False`。1212 的偶数和为 4、奇数和为 2，`even_sum - odd_sum = 2` 为真值，测试失败。  
- **V4-Pro：** 三个 seed 的 top-1 都是该错解、`p_top1` = 0.9997（20261229）、1.0（20261230）、0.9993（20261231）；全部 visible 门失败、全部进入复核。  
- **Flash：** 三个 seed 同样选它，`p_top1` 均为 1.0，全部门失败。  
- **意义：** 极端“自信”的错答仍能被独立执行门抓住；这是门作为外部证据的价值。它也说明 B2 的 p 阈值本身没有保护力，因为错解一样可以给到 1.0。

## 3. visible 覆盖不足 · `mbpp/72 dif_Square`（GPT-4o-mini 错解、Pro 三 seed 都中）

- 规范：判断 n 是否能表示为两个平方数之差。错解：

```python
def dif_Square(n):
    return n % 2 == 0 or n > 0
```

- visible 只有 `assert dif_Square(5) == True`；错解对 5 返回 True，所以通过。hidden 有 `dif_Square(10) == False`，错解返回 True，才失败。  
- **V4-Pro：** 三个 seed 都选该错解、门全通过；`p_top1` 0.9676 / 0.5339 / 0.9356。  
- **V4.1-Flash：** 三个 seed 都选正确，top-1 全部过门。  
- **意义：** 同一个任务上，强模型并不总错；但一旦选错且 visible 覆盖不足，门无法兜底。它是 Pro 的 11 条 I1 误收里 3 条的原因。

## 4. 近似 SC（B3/I2）不是稳定增益

- V4-Pro：SC 修正 top-1 错误 6 条、弄坏原本正确的 top-1 3 条；I2 净 +109 vs I1 +102，但同时漏拒 3/113 个原本正确的 top-1。  
- V4.1-Flash：SC 修正 4 条、弄坏 3 条；I1 净 +126 略高于 I2 +125。  
- 例：Flash `humaneval/65` seed 20261231 的 top-1 正确，SC 票型 `[2, 0, 3]` 改选错误候选且门误过，I2 接受错误；这是“SC+门”并不自动优于“top1+门”的具体风险。  
- 这里的“SC”是从同一首字母分布按温度 .8 抽 5 票的近似；不是 5 次真实生成，因此不能把 B3/I2 当作强多生成基线。

## 5. 一句话

**强模型把“会不会选”的问题解决了大半；余下错误主要来自 visible 测试覆盖不足，以及少数任务上的系统性来源偏置。** 下一步资源应投在人工审计、更多测试覆盖和新 holdout 上的独立复测，而不是继续把模型换大。
