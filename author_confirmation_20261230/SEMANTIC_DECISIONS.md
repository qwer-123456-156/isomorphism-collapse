# 已确认的语义判断

**状态（2026-12-30）：** 项目委托方（用户）已明确确认下列全部选择；`mbpp/743` 排除。完整签字记录与总原则见 [CONFIRMATION_RECORD.md](CONFIRMATION_RECORD.md)，逐题签核见 [author_review_form.csv](author_review_form.csv)。  
确认者是项目委托方，不是 MBPP 原始出题作者，也不是独立第三方审稿人。最终严格契约和测试见 [strict_contracts.json](../collu_author_confirmed_20261230/strict_contracts.json) 与 [严格标签报告](../collu_author_confirmed_20261230/REPORT_20261230.md)。

| 题 | 已确认的语义选择 | 最终处理 |
|---|---|---|
| `mbpp/16` | “find sequences of lowercase letters joined with underscore”是整个字符串，还是任意子串？ | **整个字符串**只含小写字母组和单个下划线；返回 `bool`。 |
| `mbpp/70` | 返回 bool 还是原测试的英文消息？ | 返回 `bool`；测试侧在确认类型后映射回原测试文案。 |
| `mbpp/125` | “difference between #0 and #1”是带方向的 `#0 - #1`，还是绝对值？ | 最大 `#0 - #1`；不取绝对值。 |
| `mbpp/137` | “ratio of zeroes”是什么分母，是否四舍五入？ | `zeros/len(nums)`；测试比较允许 2 位小数容差。 |
| `mbpp/160` | 多解时选哪个 `(x,y)`？返回 tuple 还是格式化字符串？ | 返回 `(x,y)` 或 `None`；选最小非负整数 x。 |
| `mbpp/285` | “a followed by two to three b”是整串匹配还是子串匹配？ | 子串匹配；返回 `bool`。 |
| `mbpp/454` | “word containing z”是否就是包含 `z`？返回 bool 还是原字符串？ | 存在 `z` 即真；返回 `bool`。 |
| `mbpp/576` | `is_Sub_Array(A,B)` 是检查 A 在 B 里还是 B 在 A 里？ | **B 是 A 的连续子数组**；返回 `bool`。现有样例不能充分区分方向，这是确认的项目契约。 |
| `mbpp/620` | “largest subset”返回子集本身还是大小？ | 返回大小 `int`；最终测试不接受“有效列表→长度”的宽松转换。 |
| `mbpp/626` | 负数半径的返回值是什么？ | 删除未定义的负数 hidden 测试；只检查非负整形半径的 area。 |
| `mbpp/633` | 测试函数名 `pair_OR_Sum` 与题面 `pair_xor_Sum` 不一致，哪个对？ | 期望值实际是 XOR 和；只修测试函数名。 |
| `mbpp/643` | “z not at the start or end of a word”中的 word 边界如何定义？ | 返回 `bool`；单词按空白分隔；z 不能是单词第一个或最后一个字符。现有样例对边界覆盖有限。 |
| `mbpp/721` | “all existing paths”是否只允许向右/向下？ | 只允许向右/向下；平均除以 `2n-1`。 |
| `mbpp/737` | 首字母元音是否大小写不敏感？返回 bool 还是字符串？ | 大小写不敏感；返回 `bool`，不接受 regex match 对象。 |
| `mbpp/742` | “area of a tetrahedron”是正四面体的总表面积吗？ | 正四面体总表面积；浮点比较用 `1e-12` 容差。 |
| `mbpp/743` | 官方测试长度不一致 | **排除本题**；不造修复。 |
| `mbpp/757` | 返回 int 还是字符串计数？ | 返回 `int`；统计 i<j 的反转字符串对。 |
| `mbpp/760` | “one distinct element”返回 bool 还是 `"YES"/"NO"`？ | 返回 `bool`。 |
| `mbpp/777` | “non-repeated elements”是仅出现一次，还是所有 distinct 值？ | 所有 distinct 值各加一次（例如测试期望 71）。 |
| `mbpp/781` | 返回 `"Even"/"Odd"`、bool，还是除数个数？ | **返回 `"Even"/"Odd"` 字符串**；不接受 bool 或整数计数的奇偶转换。 |
| `mbpp/787` | “a followed by three b”是恰好三个还是至少三个？ | 子串；a 后紧跟至少三个 b；返回 `bool`。现有样例不能充分区分“至少三个”和“恰好三个”。 |
| `mbpp/793` | `last` 返回 0 基还是 1 基？ | 0 基最后位置；删除额外长度参数。 |
| `mbpp/794` | “a followed by anything, ending in b”是子串还是整串？ | 子串，且该子串在输入文本末尾结束；返回 `bool`，不接受 list 或 match 对象。 |

## 机械但重要的事实修正

以下项目由原测试/题面/候选签名对照直接决定，也已在签核表中确认：

- 函数名大小写或测试函数名拼写：`mbpp/167, 633, 763, 777, 781, 782, 803, 804`（其中 `633` 语义由期望值验证为 XOR）。
- 删除测试中的多余长度参数：`mbpp/57, 70, 119, 125, 245, 468, 471, 576, 597, 620, 721, 734, 743, 751, 760, 763, 777, 793, 804`；`743` 最终排除，不执行修复。
- 返回表示变更题：`mbpp/70, 160, 454, 643, 737, 757, 760, 781, 285, 16`。这些变更会改变 pass 判定，必须记录在数据集变更文档中。

## 边界

- 宽松 L2/L2b 仅供事后敏感性对照，不作为最终标签。
- 确认固定了契约，但没有增加测试覆盖，也没有形成独立验证。
