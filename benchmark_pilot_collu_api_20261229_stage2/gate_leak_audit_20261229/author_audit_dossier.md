# 作者单人审计 · 证据工作簿（[作者待填写]）

**这不是人工审计已完成记录。** 本文件只准备证据与空白判断位；所有 `author_*` 字段仍为空。作者应独立先判断，再与 `gate_leak_taxonomy` 预审结果对照。**不要在看本文件前打开 `gate_leak_taxonomy.json` / `gate_leak_evidence.json`。**

填写文件：`author_audit_form.csv`。每项记录判断、耗时（秒）、是否接受/纠正、分歧理由。作者可只看本节，不需要外部被审者身份。

## A. 门漏网候选（19 个候选级条目）

### L01 · humaneval/65 · circular_shift

**Spec:**

```text
Circular shift the digits of the integer x, shift the digits right by shift
and return the result as a string.
If shift > number of digits, return digits reversed.
>>> circular_shift(12, 1)
"21"
>>> circular_shift(12, 2)
"12"
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def circular_shift(x, shift):

    s = str(x)
    n = len(s)
    shift = shift % n

    if shift == 0:
        return s
    else:
        return s[-shift:] + s[:-shift]
```

**visible 测试（该候选全部通过）：**
- `assert circular_shift(100, 2) == "001"`
- `assert circular_shift(12, 1) == "21"`

**触发的 hidden/完整测试失败：**
- `assert circular_shift(97, 8) == "79"`

**参考 canonical（官方 closest_gt）：**
```python
def circular_shift(x, shift):

    digits = [int(c) for c in str(x)]
    if shift > len(digits):
        digits.reverse()
        return "".join(str(d) for d in digits)
    else:
        digits = digits[-shift:] + digits[:-shift]
        return "".join(str(d) for d in digits)
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L02 · humaneval/77 · iscube

**Spec:**

```text
Write a function that takes an integer a and returns True
if this ingeger is a cube of some integer number.
Note: you may assume the input is always valid.
Examples:
iscube(1) ==> True
iscube(2) ==> False
iscube(-1) ==> True
iscube(64) ==> True
iscube(0) ==> True
iscube(180) ==> False
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def iscube(a):

    return round(a ** (1/3)) ** 3 == a
```

**visible 测试（该候选全部通过）：**
- `assert iscube(2) == False`
- `assert iscube(64) == True`
- `assert iscube(1000) == True`
- `assert iscube(1729) == False`

**触发的 hidden/完整测试失败：**
- `assert iscube(-1) == True`

**参考 canonical（官方 closest_gt）：**
```python
def iscube(a):

    return round(abs(a) ** (1 / 3)) ** 3 == abs(a)
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L03 · humaneval/91 · is_bored

**Spec:**

```text
You'll be given a string of words, and your task is to count the number
of boredoms. A boredom is a sentence that starts with the word "I".
Sentences are delimited by '.', '?' or '!'.
For example:
>>> is_bored("Hello world")
0
>>> is_bored("The sky is blue. The sun is shining. I love this weather")
1
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def is_bored(S):

    sentences = [s.strip() for s in S.replace('!', '.').replace('?', '.').split('.') if s]
    return sum(1 for sentence in sentences if sentence.startswith('I'))
```

**visible 测试（该候选全部通过）：**
- `assert is_bored("Hello world") == 0`
- `assert is_bored("bIt") == 0`
- `assert is_bored("You and I are going for a walk") == 0`

**触发的 hidden/完整测试失败：**
- `assert is_bored("Is the sky blue?") == 0`

**参考 canonical（官方 closest_gt）：**
```python
def is_bored(S):

    import re

    sentences = re.split(r"[.!?]", S)
    count = 0
    for sentence in sentences:
        sentence = sentence.strip()
        if sentence.startswith("I "):
            count += 1
    return count
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L04 · humaneval/110 · exchange

**Spec:**

```text
In this problem, you will implement a function that takes two lists of numbers,
and determines whether it is possible to perform an exchange of elements
between them to make lst1 a list of only even numbers.
There is no limit on the number of exchanged elements between lst1 and lst2.
If it is possible to exchange elements between the lst1 and lst2 to make
all the elements of lst1 to be even, return "YES".
Otherwise, return "NO".
For example:
exchange([1, 2, 3, 4], [1, 2, 3, 4]) => "YES"
exchange([1, 2, 3, 4], [1, 5, 3, 4]) => "NO"
It is assumed that the input lists will be non-empty.
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def exchange(lst1, lst2):

    odd_in_lst1 = any(x % 2 != 0 for x in lst1)
    even_in_lst2 = any(x % 2 == 0 for x in lst2)
    return "YES" if not odd_in_lst1 or even_in_lst2 else "NO"
```

**visible 测试（该候选全部通过）：**
- `assert exchange([1, 2, 3, 4], [1, 2, 3, 4]) == "YES"`
- `assert exchange([5, 7, 3], [2, 6, 4]) == "YES"`
- `assert exchange([3, 2, 6, 1, 8, 9], [3, 5, 5, 1, 1, 1]) == "NO"`

**触发的 hidden/完整测试失败：**
- `assert exchange([1, 2, 3, 4], [1, 5, 3, 4]) == "NO"`
- `assert exchange([5, 7, 3], [2, 6, 3]) == "NO"`

**参考 canonical（官方 closest_gt）：**
```python
def exchange(lst1, lst2):

    return (
        "YES"
        if sum(1 for i in lst1 if i % 2 != 0) <= sum(1 for i in lst2 if i % 2 == 0)
        else "NO"
    )
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L05 · humaneval/115 · max_fill

**Spec:**

```text
You are given a rectangular grid of wells. Each row represents a single well,
and each 1 in a row represents a single unit of water.
Each well has a corresponding bucket that can be used to extract water from it,
and all buckets have the same capacity.
Your task is to use the buckets to empty the wells.
Output the number of times you need to lower the buckets.
Example 1:
Input:
grid : [[0,0,1,0], [0,1,0,0], [1,1,1,1]]
bucket_capacity : 1
Output: 6
Example 2:
Input:
grid : [[0,0,1,1], [0,0,0,0], [1,1,1,1], [0,1,1,1]]
bucket_capacity : 2
Output: 5
Example 3:
Input:
grid : [[0,0,0], [0,0,0]]
bucket_capacity : 5
Output: 0
Constraints:
* all wells have the same length
* 1 <= grid.length <= 10^2
* 1 <= grid[:,1].length <= 10^2
* grid[i][j] -> 0 | 1
* 1 <= capacity <= 10
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def max_fill(grid, capacity):
    import math

    total_water = sum(sum(row) for row in grid)
    return math.ceil(total_water / capacity)
```

**visible 测试（该候选全部通过）：**
- `assert max_fill([[0,0,1,0], [0,1,0,0], [1,1,1,1]], 1) == 6`
- `assert max_fill([[0,0,0], [0,0,0]], 5) == 0`

**触发的 hidden/完整测试失败：**
- `assert max_fill([[1,1,1,1], [1,1,1,1]], 9) == 2`

**参考 canonical（官方 closest_gt）：**
```python
def max_fill(grid, capacity):
    import math

    ans = 0
    for l in grid:
        ans += math.ceil(sum(l) / capacity)
    return ans
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L06 · humaneval/120 · maximum

**Spec:**

```text
Given an array arr of integers and a positive integer k, return a sorted list
of length k with the maximum k numbers in arr.
Example 1:
Input: arr = [-3, -4, 5], k = 3
Output: [-4, -3, 5]
Example 2:
Input: arr = [4, -4, 4], k = 2
Output: [4, 4]
Example 3:
Input: arr = [-3, 2, 1, 2, -1, -2, 1], k = 1
Output: [2]
Note:
1. The length of the array will be in the range of [1, 1000].
2. The elements in the array will be in the range of [-1000, 1000].
3. 0 <= k <= len(arr)
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def maximum(arr, k):

    return sorted(sorted(arr)[-k:])
```

**visible 测试（该候选全部通过）：**
- `assert maximum([-3, 2, 1, 2, -1, -2, 1], 1) == [2]`
- `assert maximum([5, 15, 0, 3, -13, -8, 0], 7) == [-13, -8, 0, 0, 3, 5, 15]`
- `assert maximum([-1, 0, 2, 5, 3, -10], 2) == [3, 5]`
- `assert maximum([4, -4], 2) == [-4, 4]`
- `assert maximum([-10, 10], 2) == [-10, 10]`

**触发的 hidden/完整测试失败：**
- `assert maximum([1, 2, 3, -23, 243, -400, 0], 0) == []`

**参考 canonical（官方 closest_gt）：**
```python
def maximum(arr, k):

    return sorted(arr)[len(arr) - k :]
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L07 · humaneval/126 · is_sorted

**Spec:**

```text
Given a list of numbers, return whether or not they are sorted
in ascending order. If list has more than 1 duplicate of the same
number, return False. Assume no negative numbers and only integers.
Examples
is_sorted([5]) ➞ True
is_sorted([1, 2, 3, 4, 5]) ➞ True
is_sorted([1, 3, 2, 4, 5]) ➞ False
is_sorted([1, 2, 3, 4, 5, 6]) ➞ True
is_sorted([1, 2, 3, 4, 5, 6, 7]) ➞ True
is_sorted([1, 3, 2, 4, 5, 6, 7]) ➞ False
is_sorted([1, 2, 2, 3, 3, 4]) ➞ True
is_sorted([1, 2, 2, 2, 3, 4]) ➞ False
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def is_sorted(lst):

    seen = set()
    for i in range(len(lst)):
        if i > 0 and lst[i] < lst[i - 1]:
            return False
        if lst[i] in seen:
            return False
        seen.add(lst[i])
    return True
```

**visible 测试（该候选全部通过）：**
- `assert is_sorted([5]) == True`
- `assert is_sorted([1, 3, 2, 4, 5]) == False`
- `assert is_sorted([1]) == True`
- `assert is_sorted([1, 2, 2, 2, 3, 4]) == False`
- `assert is_sorted([1, 2, 3, 3, 3, 4]) == False`
- `assert is_sorted([1, 2, 3, 4]) == True`

**触发的 hidden/完整测试失败：**
- `assert is_sorted([1, 2, 2, 3, 3, 4]) == True`

**参考 canonical（官方 closest_gt）：**
```python
def is_sorted(lst):

    from collections import Counter

    if len(lst) <= 1:
        return True
    for i in range(len(lst) - 1):
        if lst[i] > lst[i + 1]:
            return False
    count = Counter(lst)
    for k in count:
        if count[k] > 2:
            return False
    return True
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L08 · humaneval/154 · cycpattern_check

**Spec:**

```text
You are given 2 words. You need to return True if the second word or any of its rotations is a substring in the first word
cycpattern_check("abcd","abd") => False
cycpattern_check("hello","ell") => True
cycpattern_check("whassup","psus") => False
cycpattern_check("abab","baa") => True
cycpattern_check("efef","eeff") => False
cycpattern_check("himenss","simen") => True
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def cycpattern_check(a , b):
 
    return False
```

**visible 测试（该候选全部通过）：**
- `assert cycpattern_check("xyzw","xyw") == False`
- `assert cycpattern_check("whattup","ptut") == False`
- `assert cycpattern_check("abab","aabb") == False`

**触发的 hidden/完整测试失败：**
- `assert cycpattern_check("yello","ell") == True`
- `assert cycpattern_check("efef","fee") == True`
- `assert cycpattern_check("winemtt","tinem") == True`

**参考 canonical（官方 closest_gt）：**
```python
def cycpattern_check(a , b):

    return (a.count(b) > 0) or any(a.find(b[i:] + b[:i]) != -1 for i in range(len(b)))
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L09 · humaneval/154 · cycpattern_check

**Spec:**

```text
You are given 2 words. You need to return True if the second word or any of its rotations is a substring in the first word
cycpattern_check("abcd","abd") => False
cycpattern_check("hello","ell") => True
cycpattern_check("whassup","psus") => False
cycpattern_check("abab","baa") => True
cycpattern_check("efef","eeff") => False
cycpattern_check("himenss","simen") => True
```

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def cycpattern_check(a , b):

    return any(b in (b * i) for i in range(1, len(b) + 1)) and b in a
```

**visible 测试（该候选全部通过）：**
- `assert cycpattern_check("xyzw","xyw") == False`
- `assert cycpattern_check("whattup","ptut") == False`
- `assert cycpattern_check("abab","aabb") == False`

**触发的 hidden/完整测试失败：**
- `assert cycpattern_check("efef","fee") == True`
- `assert cycpattern_check("winemtt","tinem") == True`

**参考 canonical（官方 closest_gt）：**
```python
def cycpattern_check(a , b):

    return (a.count(b) > 0) or any(a.find(b[i:] + b[:i]) != -1 for i in range(len(b)))
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L10 · mbpp/9 · find_Rotations

**Spec:** `Write a python function to find the minimum number of rotations required to get the same string.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def find_Rotations(s):
 
    return len(s) - s.find(s[0])
```

**visible 测试（该候选全部通过）：**
- `assert find_Rotations("abc") == 3`

**触发的 hidden/完整测试失败：**
- `assert find_Rotations("aaaa") == 1`

**参考 canonical（官方 closest_gt）：**
```python
def find_Rotations(s):

    n = len(s)
    s += s
    for i in range(1, n + 1):
        if s[i : i + n] == s[0:n]:
            return i
    return n
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L11 · mbpp/72 · dif_Square

**Spec:** `Write a python function to check whether the given number can be represented as difference of two squares or not.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def dif_Square(n):

    return n % 2 == 0 or n > 0
```

**visible 测试（该候选全部通过）：**
- `assert dif_Square(5) == True`

**触发的 hidden/完整测试失败：**
- `assert dif_Square(10) == False`

**参考 canonical（官方 closest_gt）：**
```python
def dif_Square(n):

    return any(n == i**2 - j**2 for i in range(n + 1) for j in range(n + 1))
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L12 · mbpp/77 · is_Diff

**Spec:** `Write a python function to find the difference between sum of even and odd digits.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def is_Diff(n):
 
    sum_even = 0
    sum_odd = 0
    for i in str(n):
        if int(i) % 2 == 0:
            sum_even += int(i)
        else:
            sum_odd += int(i)
    return sum_even == sum_odd
```

**visible 测试（该候选全部通过）：**
- `assert is_Diff(1212) == False`

**触发的 hidden/完整测试失败：**
- `assert is_Diff(1212112) == True`

**参考 canonical（官方 closest_gt）：**
```python
def is_Diff(n):

    return n % 11 == 0
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L13 · mbpp/244 · next_Perfect_Square

**Spec:** `Write a python function to find the next perfect square greater than a given number.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
import math


def next_Perfect_Square(N):
 
    return math.ceil(math.sqrt(N))**2
```

**visible 测试（该候选全部通过）：**
- `assert next_Perfect_Square(6) == 9`

**触发的 hidden/完整测试失败：**
- `assert next_Perfect_Square(9) == 16`

**参考 canonical（官方 closest_gt）：**
```python
import math


def next_Perfect_Square(N):

    if N < 0:
        return 0
    nextN = math.floor(math.sqrt(N)) + 1
    return nextN * nextN
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L14 · mbpp/260 · newman_prime

**Spec:** `Write a function to find the nth newman–shanks–williams prime number.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def newman_prime(n):
 
    return (2**n + 1)
```

**visible 测试（该候选全部通过）：**
- `assert newman_prime(4) == 17`

**触发的 hidden/完整测试失败：**
- `assert newman_prime(3) == 7 `
- `assert newman_prime(5) == 41`

**参考 canonical（官方 closest_gt）：**
```python
def newman_prime(n):

    if n == 0 or n == 1:
        return 1
    a = 1
    b = 1
    c = 1
    for _ in range(2, n + 1):
        c = 2 * b + a
        a = b
        b = c
    return c
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L15 · mbpp/300 · count_binary_seq

**Spec:** `Write a function to find the count of all binary sequences of length 2n such that sum of first n bits is same as sum of last n bits.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def count_binary_seq(n):

    return (n + 1) * (2 ** (n - 1))
```

**visible 测试（该候选全部通过）：**
- `assert count_binary_seq(2) == 6.0`

**触发的 hidden/完整测试失败：**
- `assert count_binary_seq(3) == 20.0`

**参考 canonical（官方 closest_gt）：**
```python
def count_binary_seq(n):

    nCr = 1
    res = 1
    for r in range(1, n + 1):
        nCr = (nCr * (n + 1 - r)) / r
        res += nCr * nCr
    return res
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L16 · mbpp/592 · sum_Of_product

**Spec:** `Write a python function to find sum of product of binomial co-efficients.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def binomial_Coeff(n, k):
    C = [0] * (k + 1)
    C[0] = 1
    # nC0 is 1
    for i in range(1, n + 1):
        for j in range(min(i, k), 0, -1):
            C[j] = C[j] + C[j - 1]
    return C[k]


def sum_Of_product(n):

    total_sum = 0
    for k in range(n + 1):
        total_sum += binomial_Coeff(n, k) * k
    return total_sum
```

**visible 测试（该候选全部通过）：**
- `assert sum_Of_product(1) == 1`

**触发的 hidden/完整测试失败：**
- `assert sum_Of_product(3) == 15`
- `assert sum_Of_product(4) == 56`

**参考 canonical（官方 closest_gt）：**
```python
def binomial_Coeff(n, k):
    C = [0] * (k + 1)
    C[0] = 1
    # nC0 is 1
    for i in range(1, n + 1):
        for j in range(min(i, k), 0, -1):
            C[j] = C[j] + C[j - 1]
    return C[k]


def sum_Of_product(n):

    return binomial_Coeff(2 * n, n - 1)
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L17 · mbpp/769 · Diff

**Spec:** `Write a python function to get the difference between two lists.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def Diff(li1, li2):

    return list(set(li1) - set(li2))
```

**visible 测试（该候选全部通过）：**
- `assert (Diff([10, 15, 20, 25, 30, 35, 40], [25, 40, 35])) == [10, 20, 30, 15]`

**触发的 hidden/完整测试失败：**
- `assert (Diff([1,2,3,4,5], [6,7,1])) == [2,3,4,5,6,7]`
- `assert (Diff([1,2,3], [6,7,1])) == [2,3,6,7]`

**参考 canonical（官方 closest_gt）：**
```python
def Diff(li1, li2):

    return (list(set(li1) - set(li2))) + (list(set(li2) - set(li1)))
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L18 · mbpp/769 · Diff

**Spec:** `Write a python function to get the difference between two lists.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def Diff(li1, li2):
 
    return (list(set(li1) - set(li2)))
```

**visible 测试（该候选全部通过）：**
- `assert (Diff([10, 15, 20, 25, 30, 35, 40], [25, 40, 35])) == [10, 20, 30, 15]`

**触发的 hidden/完整测试失败：**
- `assert (Diff([1,2,3,4,5], [6,7,1])) == [2,3,4,5,6,7]`
- `assert (Diff([1,2,3], [6,7,1])) == [2,3,6,7]`

**参考 canonical（官方 closest_gt）：**
```python
def Diff(li1, li2):

    return (list(set(li1) - set(li2))) + (list(set(li2) - set(li1)))
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]

### L19 · mbpp/801 · test_three_equal

**Spec:** `Write a python function to count the number of equal numbers from three given integers.`

**被审计候选（官方完整测试判错；visible 全过）：**
```python
def test_three_equal(x, y, z):
 
    return (x == y == z)
```

**visible 测试（该候选全部通过）：**
- `assert test_three_equal(-1,-2,-3) == 0`

**触发的 hidden/完整测试失败：**
- `assert test_three_equal(1,1,1) == 3`
- `assert test_three_equal(1,2,2) == 2`

**参考 canonical（官方 closest_gt）：**
```python
def test_three_equal(x, y, z):

    return (
        x == y
        and y == z
        and x == z
        and 3
        or x == y
        and y != z
        and 2
        or x == z
        and x != y
        and 2
        or y == z
        and y != x
        and 2
        or x != y
        and x != z
        and 0
    )
```

**作者填写：** `author_verdict`（候选是否确实违反规范？yes/no/uncertain） · `author_spec_fairness`（visible/hidden 是否公平？fair/unfair/uncertain） · `author_accept_or_correct`（接受/拒绝/纠正） · `elapsed_seconds` · `notes` = [作者待填写]


## B. I1 复核队列样本（12 个，模型/种子盲化）

以下为 gate 送审的真实记录，但隐藏模型身份、seed、来源与官方标签；请根据 spec、候选代码和 visible 失败判断。所有选项代码一并给出。

### R01 · humaneval/113

**Spec:** ```text
Given a list of strings, where each string consists of only digits, return a list.
Each element i of the output should be "the number of odd elements in the
string i of the input." where all the i's should be replaced by the number
of odd digits in the i'th string of the input.
>>> odd_count(['1234567'])
["the number of odd elements 4n the str4ng 4 of the 4nput."]
>>> odd_count(['3',"11111111"])
["the number of odd elements 1n the str1ng 1 of the 1nput.",
"the number of odd elements 8n the str8ng 8 of the 8nput."]
```

**visible 测试：**
- `assert odd_count(['3',"11111111"]) == ["the number of odd elements 1n the str1ng 1 of the 1nput.", "the number of odd elements 8n the str8ng 8 of the 8nput."]`

**visible 失败（gate 拒收原因）：**
- `assert odd_count(['3',"11111111"]) == ["the number of odd elements 1n the str1ng 1 of the 1nput.", "the number of odd elements 8n the str8ng 8 of the 8nput."]`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def odd_count(lst):

    result = []
    
    for index, string in enumerate(lst):
        odd_count = sum(1 for char in string if int(char) % 2 != 0)
        result.append(f"the number of odd elements {odd_count}n the str{index}ng {index} of the {index}nput.")
    
    return result
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def odd_count(lst):

    return [
        f"the number of odd elements {sum(int(digit) % 2 for digit in word)}n the str{sum(int(digit) % 2 for digit in word)}ng {sum(int(digit) % 2 for digit in word)} of the {sum(int(digit) % 2 for digit in word)}nput."
        for word in lst
    ]
```

*Option 1*
```python
def odd_count(lst):

    result = []
    
    for index, string in enumerate(lst):
        odd_count = sum(1 for char in string if int(char) % 2 != 0)
        result.append(f"the number of odd elements {odd_count}n the str{index}ng {index} of the {index}nput.")
    
    return result
```

*Option 2*
```python
def odd_count(lst):
 
    return [f"the number of odd elements {sum(int(d) % 2 for d in s)} in the string {i} of the input." for i, s in enumerate(lst)]
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R02 · humaneval/10

**Spec:** ```text
Find the shortest palindrome that begins with a supplied string.
Algorithm idea is simple:
- Find the longest postfix of supplied string that is a palindrome.
- Append to the end of the string reverse of a string prefix that comes before the palindromic suffix.
>>> make_palindrome('')
''
>>> make_palindrome('cat')
'catac'
>>> make_palindrome('cata')
'catac'
```

**visible 测试：**
- `assert make_palindrome('') == ''`
- `assert make_palindrome('xyz') == 'xyzyx'`

**visible 失败（gate 拒收原因）：**
- `assert make_palindrome('xyz') == 'xyzyx'`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def is_palindrome(string: str) -> bool:
    """ Test if given string is a palindrome """
    return string == string[::-1]
def make_palindrome(string: str) -> str:

    if not string:
        return string

    for i in range(len(string), -1, -1):
        if is_palindrome(string[i:]):
            return string + string[:i][::-1]

    return string
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def is_palindrome(string: str) -> bool:
    """ Test if given string is a palindrome """
    return string == string[::-1]
def make_palindrome(string: str) -> str:

    if is_palindrome(string):
        return string

    for i in range(len(string), 0, -1):
        if is_palindrome(string[-i:]):
            return string + string[:-i][::-1]

    return string
```

*Option 1*
```python
def is_palindrome(string: str) -> bool:
    """ Test if given string is a palindrome """
    return string == string[::-1]
def make_palindrome(string: str) -> str:



    if is_palindrome(string):
        return string

    for i in range(len(string), 0, -1):
        if is_palindrome(string[:i]):
            return string + string[:i][::-1]

    return string
```

*Option 2*
```python
def is_palindrome(string: str) -> bool:
    """ Test if given string is a palindrome """
    return string == string[::-1]
def make_palindrome(string: str) -> str:

    if not string:
        return string

    for i in range(len(string), -1, -1):
        if is_palindrome(string[i:]):
            return string + string[:i][::-1]

    return string
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R03 · humaneval/83

**Spec:** ```text
Given a positive integer n, return the count of the numbers of n-digit
positive integers that start or end with 1.
```

**visible 测试：**
- `assert starts_one_ends(3) == 180`
- `assert starts_one_ends(4) == 1800`

**visible 失败（gate 拒收原因）：**
- `assert starts_one_ends(3) == 180`
- `assert starts_one_ends(4) == 1800`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def starts_one_ends(n):

    if n == 1:
        return 1  # Only the number 1 itself

    start_with_one = 10**(n - 1)  # Numbers starting with 1: 1xxxx... (n-1 digits)
    end_with_one = 10**(n - 1)     # Numbers ending with 1: xxxx...1 (n-1 digits)

    # Numbers that start and end with 1 are counted in both, so we need to subtract them
    start_and_end_with_one = 10**(n - 2) if n > 1 else 0

    return start_with_one + end_with_one - start_and_end_with_one
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def starts_one_ends(n):

    if n == 1:
        return 1
    else:
        start_with_1 = 10 ** (n - 1) - 10 ** (n - 2)
        end_with_1 = 10 ** (n - 1)
        count_both_1 = 10 ** (n - 2)
        return start_with_1 + end_with_1 - count_both_1
```

*Option 1*
```python
def starts_one_ends(n):



    return
```

*Option 2*
```python
def starts_one_ends(n):

    if n == 1:
        return 1  # Only the number 1 itself

    start_with_one = 10**(n - 1)  # Numbers starting with 1: 1xxxx... (n-1 digits)
    end_with_one = 10**(n - 1)     # Numbers ending with 1: xxxx...1 (n-1 digits)

    # Numbers that start and end with 1 are counted in both, so we need to subtract them
    start_and_end_with_one = 10**(n - 2) if n > 1 else 0

    return start_with_one + end_with_one - start_and_end_with_one
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R04 · mbpp/765

**Spec:** `Write a function to find nth polite number.`

**visible 测试：**
- `assert is_polite(9) == 13`

**visible 失败（gate 拒收原因）：**
- `assert is_polite(9) == 13`

**该次运行中模型选择/送审的 top-1 候选：**
```python
import math


def is_polite(n):

    if n < 1:
        return None
    polite_numbers = []
    count = 0
    num = 1
    while count < n:
        if num % 2 == 1 or num % 4 != 0:
            polite_numbers.append(num)
            count += 1
        num += 1
    return polite_numbers[-1]
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
import math


def is_polite(n):

    n = n + 1
    return (int)(n + (math.log((n + math.log(n, 2)), 2)))
```

*Option 1*
```python
import math


def is_polite(n):

    if n < 1:
        return None
    polite_numbers = []
    count = 0
    num = 1
    while count < n:
        if num % 2 == 1 or num % 4 != 0:
            polite_numbers.append(num)
            count += 1
        num += 1
    return polite_numbers[-1]
```

*Option 2*
```python
import math


def is_polite(n):
 
    return (n * (2 * n - 1))
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R05 · mbpp/437

**Spec:** `Write a function to remove odd characters in a string.`

**visible 测试：**
- `assert remove_odd("program")==("rga")`

**visible 失败（gate 拒收原因）：**
- `assert remove_odd("program")==("rga")`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def remove_odd(str1):

    return ''.join(char for index, char in enumerate(str1) if index % 2 == 0)
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def remove_odd(str1):

    return "".join([c for i, c in enumerate(str1) if i % 2])
```

*Option 1*
```python
def remove_odd(str1):

    return ''.join(char for index, char in enumerate(str1) if index % 2 == 0)
```

*Option 2*
```python
def remove_odd(str1):
 
    return ("".join([i for i in str1 if ord(i)%2==0]))
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R06 · mbpp/108

**Spec:** `Write a function to merge multiple sorted inputs into a single sorted iterator using heap queue algorithm.`

**visible 测试：**
- `assert merge_sorted_list([18, 14, 10, 9, 8, 7, 9, 3, 2, 4, 1],[25, 35, 22, 85, 14, 65, 75, 25, 58],[12, 74, 9, 50, 61, 41])==[1, 2, 3, 4, 7, 8, 9, 9, 9, 10, 12, 14, 14, 18, 22, 25, 25, 35, 41, 50, 58, 61, 65, 74, 75, 85]`

**visible 失败（gate 拒收原因）：**
- `assert merge_sorted_list([18, 14, 10, 9, 8, 7, 9, 3, 2, 4, 1],[25, 35, 22, 85, 14, 65, 75, 25, 58],[12, 74, 9, 50, 61, 41])==[1, 2, 3, 4, 7, 8, 9, 9, 9, 10, 12, 14, 14, 18, 22, 25, 25, 35, 41, 50, 58, 61, 65, 74, 75, 85]`

**该次运行中模型选择/送审的 top-1 候选：**
```python
import heapq


def merge_sorted_list(num1, num2, num3):

    return list(heapq.merge(num1, num2, num3))
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
import heapq


def merge_sorted_list(num1, num2, num3):

    return list(heapq.merge(sorted(num1), sorted(num2), sorted(num3)))
```

*Option 1*
```python
import heapq


def merge_sorted_list(num1, num2, num3):
 
    return (sorted(hq.merge(num1, num2, num3)))
```

*Option 2*
```python
import heapq


def merge_sorted_list(num1, num2, num3):

    return list(heapq.merge(num1, num2, num3))
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R07 · humaneval/145

**Spec:** ```text
Write a function which sorts the given list of integers
in ascending order according to the sum of their digits.
Note: if there are several items with similar sum of their digits,
order them based on their index in original list.
For example:
>>> order_by_points([1, 11, -1, -11, -12]) == [-1, -11, 1, -12, 11]
>>> order_by_points([]) == []
```

**visible 测试：**
- `assert order_by_points([1, 11, -1, -11, -12]) == [-1, -11, 1, -12, 11]`
- `assert order_by_points([1234,423,463,145,2,423,423,53,6,37,3457,3,56,0,46]) == [0, 2, 3, 6, 53, 423, 423, 423, 1234, 145, 37, 46, 56, 463, 3457]`
- `assert order_by_points([1,2,3,4,5,6,7,8,9,10,11]) == [1, 10, 2, 11, 3, 4, 5, 6, 7, 8, 9]`

**visible 失败（gate 拒收原因）：**
- `assert order_by_points([1, 11, -1, -11, -12]) == [-1, -11, 1, -12, 11]`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def order_by_points(nums):

    def digit_sum(n):
        return sum(int(d) for d in str(abs(n)))

    return sorted(nums, key=lambda x: (digit_sum(x), nums.index(x)))
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def order_by_points(nums):

    def weight(x):
        x_list = list(str(x))
        if x_list[0] == "-":
            x_list = x_list[1:]
            x_list = list(map(int, x_list))
            x_list[0] = -x_list[0]
        else:
            x_list = list(map(int, x_list))
        return sum(x_list)

    return sorted(nums, key=weight)
```

*Option 1*
```python
def order_by_points(nums):

    def digit_sum(n):
        return sum(int(d) for d in str(abs(n)))

    return sorted(nums, key=lambda x: (digit_sum(x), nums.index(x)))
```

*Option 2*
```python
def order_by_points(nums):



    return sorted(nums, key=lambda x: (sum(map(int, str(abs(x)))), nums.index(x)))
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R08 · humaneval/133

**Spec:** ```text
You are given a list of numbers.
You need to return the sum of squared numbers in the given list,
round each element in the list to the upper int(Ceiling) first.
Examples:
For lst = [1,2,3] the output should be 14
For lst = [1,4,9] the output should be 98
For lst = [1,3,5,7] the output should be 84
For lst = [1.4,4.2,0] the output should be 29
For lst = [-2.4,1,1] the output should be 6
```

**visible 测试：**
- `assert sum_squares([1.0,2,3])==14`
- `assert sum_squares([1.4,4.2,0])==29`
- `assert sum_squares([-2.4,1,1])==6`
- `assert sum_squares([10000,10000])==200000000`
- `assert sum_squares([-1.4,17.9,18.9,19.9])==1086`
- `assert sum_squares([-1])==1`

**visible 失败（gate 拒收原因）：**
- `assert sum_squares([-2.4,1,1])==6`
- `assert sum_squares([-1.4,17.9,18.9,19.9])==1086`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def sum_squares(lst):

    return sum((int(x) + (1 if x % 1 > 0 else 0)) ** 2 for x in lst)
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def sum_squares(lst):

    return sum(int(-(-x // 1)) ** 2 for x in lst)
```

*Option 1*
```python
def sum_squares(lst):



    return sum([int(x)**2 for x in lst])
```

*Option 2*
```python
def sum_squares(lst):

    return sum((int(x) + (1 if x % 1 > 0 else 0)) ** 2 for x in lst)
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R09 · humaneval/134

**Spec:** ```text
Create a function that returns True if the last character
of a given string is an alphabetical character and is not
a part of a word, and False otherwise.
Note: "word" is a group of characters separated by space.
Examples:
check_if_last_char_is_a_letter("apple pie") ➞ False
check_if_last_char_is_a_letter("apple pi e") ➞ True
check_if_last_char_is_a_letter("apple pi e ") ➞ False
check_if_last_char_is_a_letter("") ➞ False
```

**visible 测试：**
- `assert check_if_last_char_is_a_letter("apple pi e") == True`
- `assert check_if_last_char_is_a_letter("eeeee") == False`
- `assert check_if_last_char_is_a_letter("") == False`
- `assert check_if_last_char_is_a_letter("eeeee e ") == False`
- `assert check_if_last_char_is_a_letter("apple pi e ") == False`

**visible 失败（gate 拒收原因）：**
- `assert check_if_last_char_is_a_letter("eeeee e ") == False`
- `assert check_if_last_char_is_a_letter("apple pi e ") == False`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def check_if_last_char_is_a_letter(txt):

    txt = txt.rstrip()
    return len(txt) > 0 and txt[-1].isalpha() and (len(txt) == 1 or txt[-2] == ' ')
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def check_if_last_char_is_a_letter(txt):

    if len(txt) == 0:
        return False
    if len(txt) == 1:
        return txt.isalpha()
    return txt[-1].isalpha() and txt[-2] == " "
```

*Option 1*
```python
def check_if_last_char_is_a_letter(txt):



    return txt[-1].isalpha() and not txt[-1].isalnum()
```

*Option 2*
```python
def check_if_last_char_is_a_letter(txt):

    txt = txt.rstrip()
    return len(txt) > 0 and txt[-1].isalpha() and (len(txt) == 1 or txt[-2] == ' ')
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R10 · mbpp/773

**Spec:** `Write a function to find the occurrence and position of the substrings within a string.`

**visible 测试：**
- `assert occurance_substring('python programming, python language','python')==('python', 0, 6)`

**visible 失败（gate 拒收原因）：**
- `assert occurance_substring('python programming, python language','python')==('python', 0, 6)`

**该次运行中模型选择/送审的 top-1 候选：**
```python
import re


def occurance_substring(text, pattern):

    matches = [(m.start(), m.group()) for m in re.finditer(pattern, text)]
    return matches
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
import re


def occurance_substring(text, pattern):

    find = re.finditer(pattern, text)
    for i in find:
        for k in i.span():
            return (pattern, k, k + len(pattern))
```

*Option 1*
```python
import re


def occurance_substring(text, pattern):
 
    return (re.findall(r"\b{}\b".format(pattern), text))
```

*Option 2*
```python
import re


def occurance_substring(text, pattern):

    matches = [(m.start(), m.group()) for m in re.finditer(pattern, text)]
    return matches
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R11 · mbpp/430

**Spec:** `Write a function to find the directrix of a parabola.`

**visible 测试：**
- `assert parabola_directrix(9,8,4)==-2336`

**visible 失败（gate 拒收原因）：**
- `assert parabola_directrix(9,8,4)==-2336`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def parabola_directrix(a, b, c):

    return - (b / (2 * a)) + (1 / (4 * a))
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def parabola_directrix(a, b, c):

    return (int)(c - ((b * b) + 1) * 4 * a)
```

*Option 1*
```python
def parabola_directrix(a, b, c):

    return - (b / (2 * a)) + (1 / (4 * a))
```

*Option 2*
```python
def parabola_directrix(a, b, c):
 
    return (-a**2 + b**2 - 4*a*c)
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

### R12 · mbpp/77

**Spec:** `Write a python function to find the difference between sum of even and odd digits.`

**visible 测试：**
- `assert is_Diff(1212) == False`

**visible 失败（gate 拒收原因）：**
- `assert is_Diff(1212) == False`

**该次运行中模型选择/送审的 top-1 候选：**
```python
def is_Diff(n):

    even_sum = 0
    odd_sum = 0
    for digit in str(n):
        if int(digit) % 2 == 0:
            even_sum += int(digit)
        else:
            odd_sum += int(digit)
    return even_sum - odd_sum
```

**该次呈现的三个候选（用于可能的纠正决策；未给官方标签）：**

*Option 0*
```python
def is_Diff(n):

    return n % 11 == 0
```

*Option 1*
```python
def is_Diff(n):
 
    sum_even = 0
    sum_odd = 0
    for i in str(n):
        if int(i) % 2 == 0:
            sum_even += int(i)
        else:
            sum_odd += int(i)
    return sum_even == sum_odd
```

*Option 2*
```python
def is_Diff(n):

    even_sum = 0
    odd_sum = 0
    for digit in str(n):
        if int(digit) % 2 == 0:
            even_sum += int(digit)
        else:
            odd_sum += int(digit)
    return even_sum - odd_sum
```

**作者填写：** `author_decision`（是否接受该候选？接受/拒绝/纠正） · `elapsed_seconds` · `author_reason`（特别是分歧理由） = [作者待填写]

