# 需要作者明确确认的语义判断

下面这些不是“代码能否跑通”的事实检查，而是我们为了让题面、测试和候选接口一致而做的解释选择。**即使脚本全部 PASS，这些也需要你确认。**  
完整逐题规则见 [repair_rules.json](../collu_interface_normalization_20261230/repair_rules.json) 和 [contract_specs.json](../collu_contract_pilot_20261230/contract_specs.json)。

| 题 | 需要确认的选择 | 我们的暂定处理 |
|---|---|---|
| `mbpp/16` | “find sequences of lowercase letters joined with underscore”是整个字符串，还是任意子串？ | 整串只含小写字母组和单个下划线；返回 bool。 |
| `mbpp/70` | 返回 bool 还是原测试的英文消息？ | 返回 bool；L2 测试侧把 bool 映射回原测试消息。 |
| `mbpp/125` | “difference between #0 and #1”是带方向的 `#0 - #1`，还是绝对值？ | `#0 - #1` 的最大值。 |
| `mbpp/137` | “ratio of zeroes”是什么分母，是否四舍五入？ | `zeros/len(nums)`；测试对 2 位小数接受（0.15 是 2/13 的舍入）。 |
| `mbpp/160` | 多解时选哪个 `(x,y)`？返回 tuple 还是格式化字符串？ | 返回 `(x,y)` 或 `None`；选最小非负整数 x。 |
| `mbpp/285` | “a followed by two to three b”是整串匹配还是子串匹配？ | 子串匹配；返回 bool。 |
| `mbpp/454` | “word containing z”是否就是包含 `z`？返回 bool 还是原字符串？ | 返回 bool；`z` 出现在文本中即可。 |
| `mbpp/576` | `is_Sub_Array(A,B)` 是检查 A 在 B 里，还是 B 在 A 里？A 还是 B 为 contiguous？ | **B 是 A 的连续子数组**；测试里的几个例子不区分方向，这是假设。 |
| `mbpp/620` | “largest subset”返回子集本身还是大小？ | 返回大小；可用有效子集列表去重后取长度（仅 L2b）。 |
| `mbpp/626` | 负数半径的返回值是什么？题目是否指 max triangle area=r²？ | 删除未定义的负数 hidden 测试；只检查非负 r 的 area。 |
| `mbpp/633` | 测试函数名 `pair_OR_Sum` 与题面 `pair_xor_Sum` 不一致，哪个对？ | 期望值实际是 XOR 和；只修测试函数名，不改语义。 |
| `mbpp/643` | “z not at the start or end of a word”中的 word 边界如何定义？ | 返回 bool；把 z 视为不能在 word 的首尾。 |
| `mbpp/721` | “all existing paths”是否只允许向右/向下？平均是除以 2n-1 吗？ | 只允许向右/向下；平均为总路径和/(2n-1)。 |
| `mbpp/737` | 首字母元音是否大小写不敏感？返回 bool 还是字符串？ | 大小写不敏感；返回 bool。 |
| `mbpp/742` | “area of a tetrahedron”是正四面体的总表面积吗？精确比较是否合适？ | 按正四面体表面积解释；测试改为 1e-12 容差。 |
| `mbpp/743` | 官方测试期望长度 9 和 13，来自 10 元素输入；无法恢复旋转参数 | **建议排除本题**；不做伪修复。 |
| `mbpp/757` | 返回 int 还是字符串计数？reverse pairs 是任意 i<j 吗？ | 返回 int；计数所有 i<j 的反转字符串对。 |
| `mbpp/760` | “one distinct element”返回 bool 还是 `"YES"/"NO"`？ | 返回 bool。 |
| `mbpp/777` | “non-repeated elements”是求唯一出现一次的值，还是所有 distinct 值？ | 所有 distinct 值各加一次（例如测试期望 71 而不是 57）。 |
| `mbpp/781` | 返回 `"Even"/"Odd"`、bool，还是除数个数？ | 返回 `"Even"/"Odd"`；L2b 也接受 bool/整数计数的奇偶转换。 |
| `mbpp/787` | “a followed by three b”是恰好三个还是至少三个？是子串吗？ | 子串；`a` 后紧接至少三个 `b`，返回 bool。 |
| `mbpp/793` | `last` 返回 0 基还是 1 基？ | 0 基最后位置；删除额外长度参数。 |
| `mbpp/794` | “a followed by anything, ending in b”是子串还是整串？ | 子串，且该子串以文本结尾；返回 bool。 |

## 机械但重要的事实修正

以下项目由原测试/题面/候选签名对照直接决定，仍列在签核表中，但通常不需要重新解释语义：

- 函数名大小写或测试函数名拼写：`mbpp/167, 633, 763, 777, 781, 782, 803, 804`（其中 `633` 语义由期望值验证为 XOR）。
- 删除测试中的多余长度参数：`mbpp/57, 70, 119, 125, 245, 468, 471, 576, 597, 620, 721, 734, 743, 751, 760, 763, 777, 793, 804`。
- 仅改变返回表示的题：`mbpp/70, 160, 454, 643, 737, 757, 760, 781, 285, 16` 等；这些仍会改变“什么算通过”，所以也请确认。
