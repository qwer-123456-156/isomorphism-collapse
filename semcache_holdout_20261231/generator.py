# -*- coding: utf-8 -*-
"""Deterministic T0 generator for the semcache holdout experiment.

No LLM/API is used. Every task has 5 template-generated phrasings. The same
deterministic parser used by T0.3 is attached to each template; generation
rejects (and records) any task whose phrasings do not parse back to the exact
parameter dict or whose solved answer differs.
"""
from __future__ import annotations

import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE_SEED = 20270101
EPOCH = date(2027, 1, 1)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _dates(text: str) -> list[str]:
    return DATE_RE.findall(text)


def _one(regex: str, text: str, what: str) -> str:
    found = re.findall(regex, text)
    if len(found) != 1:
        raise ValueError(f"{what}: expected 1 match, got {len(found)}")
    return found[0]


def _one_group(regex: str, text: str, what: str) -> str:
    m = re.search(regex, text)
    if not m:
        raise ValueError(f"{what}: no match")
    return m.group(1)


# ---------------------------------------------------------------------------
# 改数字
# ---------------------------------------------------------------------------

def make_num_date_workday(rng, i):
    start = EPOCH + timedelta(days=rng.randint(0, 58))
    return {"start_date": start.isoformat(), "workdays": rng.randint(3, 12)}


def solve_num_date_workday(p):
    d = date.fromisoformat(p["start_date"])
    c = 0
    while c < p["workdays"]:
        d += timedelta(days=1)
        if d.weekday() < 5:
            c += 1
    return d.isoformat()


def prime_num_date_workday(p):
    q = dict(p)
    q["workdays"] = p["workdays"] + 1
    return q, "workdays", p["workdays"], q["workdays"]


def phrasings_num_date_workday(p):
    s, n = p["start_date"], p["workdays"]
    return [
        f"从 {s} 开始（当天不算），往后数 {n} 个工作日，跳过周六和周日。最后的日期是哪天？",
        f"以 {s} 为起点、不计当天；之后每遇到一个工作日记 1 天（跳过周末）。第 {n} 个工作日是哪一天？",
        f"{s} 当天不计入。从次日开始跳过周六、周日往后数，数到第 {n} 个工作日时，日期是多少？",
        f"从 {s} 的次日算起并跳过周六和周日，连续数 {n} 个工作日，对应的日期是什么？",
        f"请算出 {s} 之后（不含当天、跳过周末）的第 {n} 个工作日。",
    ]


def parse_num_date_workday(text):
    ds = _dates(text)
    if len(ds) != 1:
        raise ValueError("start_date not unique")
    n = _one(r"(\d+)\s*个工作日", text, "workdays")
    return {"start_date": ds[0], "workdays": int(n)}


def make_num_unit_hours_minutes(rng, i):
    return {"hours": rng.randint(1, 9), "minutes": rng.choice(list(range(5, 60, 5)))}


def solve_num_unit_hours_minutes(p):
    return p["hours"] * 60 + p["minutes"]


def prime_num_unit_hours_minutes(p):
    new = p["minutes"] + 5 if p["minutes"] <= 50 else p["minutes"] - 5
    q = dict(p)
    q["minutes"] = new
    return q, "minutes", p["minutes"], new


def phrasings_num_unit_hours_minutes(p):
    h, m = p["hours"], p["minutes"]
    return [
        f"{h} 小时 {m} 分钟一共是多少分钟？",
        f"请把 {h} 小时 {m} 分钟换算成分钟，结果是多少？",
        f"一段时长是 {h} 小时 {m} 分钟，折合多少分钟？",
        f"{h} 小时再加上 {m} 分钟，总计多少分钟？",
        f"计算：{h} 小时 {m} 分钟 = 多少分钟？",
    ]


def parse_num_unit_hours_minutes(text):
    h = _one(r"(\d+)\s*小时", text, "hours")
    m = _one(r"(\d+)\s*分钟", text, "minutes")
    return {"hours": int(h), "minutes": int(m)}


def make_num_tier_usage(rng, i):
    return {"usage": rng.randint(11, 30)}


def solve_num_tier_usage(p):
    u = p["usage"]
    return min(u, 10) * 5 + max(0, u - 10) * 3


def prime_num_tier_usage(p):
    q = dict(p)
    q["usage"] = p["usage"] + 2
    return q, "usage", p["usage"], q["usage"]


def phrasings_num_tier_usage(p):
    u = p["usage"]
    return [
        f"某服务前 10 个单位每单位收费 5 元，超过 10 个单位的部分每单位收费 3 元。使用量为 {u} 个单位时，总费用是多少元？",
        f"计费规则：前 10 个单位每个 5 元，超出部分每个 3 元。若使用量是 {u} 个单位，应付多少元？",
        f"某服务按阶梯收费：前 10 个单位每单位 5 元，超过 10 个单位后每单位 3 元。用了 {u} 个单位，总价是多少元？",
        f"已知前 10 个单位单价 5 元、超过 10 的部分单价 3 元，使用量 {u} 个单位，计算总费用（元）。",
        f"求总费用：前 10 个单位每个 5 元，之后每个 3 元，使用量为 {u} 个单位。",
    ]


def parse_num_tier_usage(text):
    u = _one(r"(?:使用量(?:为|是)?|用了)\s*(\d+)\s*个单位", text, "usage")
    return {"usage": int(u)}


ROTATE_TEXTS = ["abcdefg", "ABCDEFG", "1234567", "hijklmn", "opqrstu", "vwxyzab"]


def make_num_string_rotate(rng, i):
    return {"text": rng.choice(ROTATE_TEXTS), "k": rng.randint(1, 6)}


def solve_num_string_rotate(p):
    k = p["k"]
    t = p["text"]
    return t[-k:] + t[:-k]


def prime_num_string_rotate(p):
    new = p["k"] + 1 if p["k"] < 6 else 1
    q = dict(p)
    q["k"] = new
    return q, "k", p["k"], new


def phrasings_num_string_rotate(p):
    t, k = p["text"], p["k"]
    return [
        f"将字符串 '{t}' 中的字符循环右移 {k} 位，得到的新字符串是什么？",
        f"把 '{t}' 的字符整体向右循环移动 {k} 位，结果是什么？",
        f"字符串 '{t}' 循环右移 {k} 位后的结果是什么？",
        f"对 '{t}' 做循环右移 {k} 位操作，请写出结果字符串。",
        f"如果字符串是 '{t}'，将其向右循环移动 {k} 位，得到什么？",
    ]


def parse_num_string_rotate(text):
    t = _one(r"'([^']+)'", text, "text")
    k = _one(r"(?:向右循环移动|循环右移|右移)\s*(\d+)\s*位", text, "k")
    return {"text": t, "k": int(k)}


def make_num_set_multiples(rng, i):
    return {"n": rng.randint(20, 40)}


def solve_num_set_multiples(p):
    return list(range(3, p["n"] + 1, 3))


def prime_num_set_multiples(p):
    q = dict(p)
    q["n"] = p["n"] + 3
    return q, "n", p["n"], q["n"]


def phrasings_num_set_multiples(p):
    n = p["n"]
    return [
        f"请列出 1 到 {n} 之间所有能被 3 整除的整数，按从小到大排列。",
        f"在 1 到 {n}（含两端）的整数中，找出所有 3 的倍数，并从小到大写出。",
        f"写出 1～{n} 中所有能被 3 整除的数（升序）。",
        f"不超过 {n} 的正整数里，哪些能被 3 整除？请按从小到大列出。",
        f"求 1 至 {n} 的所有 3 的倍数，按递增顺序给出。",
    ]


def parse_num_set_multiples(text):
    m = re.search(r"1\s*(?:到|至|～|~)\s*(\d+)", text)
    if not m:
        m = re.search(r"不超过\s*(\d+)", text)
    if not m:
        raise ValueError("n: no match")
    return {"n": int(m.group(1))}


# ---------------------------------------------------------------------------
# 改实体
# ---------------------------------------------------------------------------

TABLE_VALUES = {
    "北京": 18, "上海": 22, "广州": 26, "深圳": 24, "成都": 20, "杭州": 25,
    "南京": 23, "武汉": 21, "西安": 19, "重庆": 27, "天津": 17, "苏州": 28,
}
TABLE_CITIES = list(TABLE_VALUES)
TABLE_TEXT = "、".join(f"{c} {TABLE_VALUES[c]}" for c in TABLE_CITIES)


def make_ent_table_lookup(rng, i):
    return {"entity": rng.choice(TABLE_CITIES)}


def solve_ent_table_lookup(p):
    return TABLE_VALUES[p["entity"]]


def prime_ent_table_lookup(p):
    idx = TABLE_CITIES.index(p["entity"])
    new = TABLE_CITIES[(idx + 1) % len(TABLE_CITIES)]
    q = dict(p)
    q["entity"] = new
    return q, "entity", p["entity"], new


def phrasings_ent_table_lookup(p):
    e = p["entity"]
    return [
        f"表格：{TABLE_TEXT}。请查城市「{e}」的数值是多少？",
        f"已知数据表（{TABLE_TEXT}）。城市「{e}」对应的数值是什么？",
        f"在表 [{TABLE_TEXT}] 中，城市「{e}」的数值为多少？",
        f"数据表如下：{TABLE_TEXT}。请返回城市「{e}」对应的数值。",
        f"查表：{TABLE_TEXT}。问城市「{e}」的数值。",
    ]


def parse_ent_table_lookup(text):
    e = _one_group(r"城市「(.+?)」", text, "entity")
    if e not in TABLE_VALUES:
        raise ValueError("entity not in table")
    return {"entity": e}


NAME_POOL = ["张伟", "李娜", "王芳", "赵敏", "陈晨", "刘洋"]


def make_ent_list_remove(rng, i):
    names = rng.sample(NAME_POOL, rng.randint(3, 5))
    pool = names + [rng.choice(names) for _ in range(rng.randint(2, 4))]
    rng.shuffle(pool)
    present = sorted(set(pool), key=pool.index)
    target = rng.choice(present)
    return {"items": pool, "target": target}


def solve_ent_list_remove(p):
    return [x for x in p["items"] if x != p["target"]]


def prime_ent_list_remove(p):
    present = sorted(set(p["items"]), key=p["items"].index)
    others = [x for x in present if x != p["target"]]
    if not others:
        raise ValueError("no alternate target")
    new = others[0]
    q = dict(p)
    q["target"] = new
    return q, "target", p["target"], new


def phrasings_ent_list_remove(p):
    joined = "、".join(p["items"])
    t = p["target"]
    return [
        f"名单：[{joined}]。请删除其中所有的「{t}」，按原顺序列出剩余的名单。",
        f"从名单：[{joined}] 中移除所有「{t}」，剩下的按原顺序写成列表。",
        f"现有名单：[{joined}]。把所有的「{t}」去掉后，剩余项是什么？",
        f"对名单：[{joined}] 执行删除操作：删除全部「{t}」，保留其余项并保持原顺序。",
        f"名单为：[{joined}]；请剔除所有「{t}」，输出剩余名单。",
    ]


def parse_ent_list_remove(text):
    joined = _one_group(r"名单(?:为|是)?[：:\s]*\[(.+?)\]", text, "items")
    t = _one_group(r"「(.+?)」", text, "target")
    return {"items": joined.split("、"), "target": t}


DISCOUNTS = {"水果": 9, "零食": 8, "饮料": 7}
CATEGORIES = list(DISCOUNTS)


def make_ent_category_discount(rng, i):
    return {"category": rng.choice(CATEGORIES), "amount": rng.randint(1, 20) * 10}


def solve_ent_category_discount(p):
    return p["amount"] * DISCOUNTS[p["category"]] // 10


def prime_ent_category_discount(p):
    new = CATEGORIES[(CATEGORIES.index(p["category"]) + 1) % len(CATEGORIES)]
    q = dict(p)
    q["category"] = new
    return q, "category", p["category"], new


def phrasings_ent_category_discount(p):
    c, a = p["category"], p["amount"]
    return [
        f"折扣规则：水果 9 折，零食 8 折，饮料 7 折。品类：「{c}」；金额：{a} 元。应付多少元？",
        f"某店水果打 9 折、零食打 8 折、饮料打 7 折。若品类为「{c}」，金额 {a} 元，折后价是多少元？",
        f"已知折扣：水果 9 折、零食 8 折、饮料 7 折。购买品类「{c}」、金额 {a} 元，实际支付多少元？",
        f"品类「{c}」，金额 {a} 元。按「水果 9 折、零食 8 折、饮料 7 折」计算，折后价是多少？",
        f"请计算折后价：品类=「{c}」，金额={a} 元，其中水果 9 折、零食 8 折、饮料 7 折。",
    ]


def parse_ent_category_discount(text):
    c = _one_group(r"品类(?:为|是)?\s*[：:=]?\s*「([^」]+)」", text, "category")
    a = _one_group(r"金额(?:为|是)?\s*[：:=]?\s*(\d+)\s*元", text, "amount")
    return {"category": c, "amount": int(a)}


WORD_POOL = ["苹果", "香蕉", "橙子", "梨"]


def make_ent_word_count(rng, i):
    counts = [1, 2, 3, 4]
    rng.shuffle(counts)
    items = []
    for w, c in zip(WORD_POOL, counts):
        items.extend([w] * c)
    rng.shuffle(items)
    target = rng.choice(WORD_POOL)
    return {"items": items, "target": target}


def solve_ent_word_count(p):
    return sum(1 for x in p["items"] if x == p["target"])


def prime_ent_word_count(p):
    others = [w for w in WORD_POOL if w != p["target"]]
    new = others[0]
    q = dict(p)
    q["target"] = new
    return q, "target", p["target"], new


def phrasings_ent_word_count(p):
    joined = "、".join(p["items"])
    t = p["target"]
    return [
        f"词表：[{joined}]。请统计「{t}」出现的次数。",
        f"给定词表：[{joined}]。其中「{t}」出现了多少次？",
        f"词表：[{joined}] 中，「{t}」的频次是多少？",
        f"请对词表：[{joined}] 进行计数：统计「{t}」的出现次数。",
        f"词表：[{joined}]。求「{t}」在该词表中的出现次数。",
    ]


def parse_ent_word_count(text):
    joined = _one_group(r"词表[：:\s]*\[(.+?)\]", text, "items")
    t = _one_group(r"「(.+?)」", text, "target")
    return {"items": joined.split("、"), "target": t}


CODE_MAP = {
    "北京": "BJS", "上海": "SHA", "广州": "CAN", "深圳": "SZX", "成都": "CTU",
    "杭州": "HGH", "南京": "NKG", "武汉": "WUH", "西安": "SIA", "重庆": "CKG",
    "天津": "TSN", "苏州": "SZV",
}
CODE_CITIES = list(CODE_MAP)
CODE_TEXT = "、".join(f"{c}→{CODE_MAP[c]}" for c in CODE_CITIES)


def make_ent_city_code(rng, i):
    return {"entity": rng.choice(CODE_CITIES)}


def solve_ent_city_code(p):
    return CODE_MAP[p["entity"]]


def prime_ent_city_code(p):
    idx = CODE_CITIES.index(p["entity"])
    new = CODE_CITIES[(idx + 1) % len(CODE_CITIES)]
    q = dict(p)
    q["entity"] = new
    return q, "entity", p["entity"], new


def phrasings_ent_city_code(p):
    e = p["entity"]
    return [
        f"代码表：{CODE_TEXT}。城市「{e}」的代码是什么？",
        f"已知：{CODE_TEXT}。请写出城市「{e}」对应的代码。",
        f"对照表 [{CODE_TEXT}]，城市「{e}」的代码是？",
        f"请查代码表（{CODE_TEXT}），返回城市「{e}」的代码。",
        f"代码对应关系为 {CODE_TEXT}。城市「{e}」对应哪个代码？",
    ]


def parse_ent_city_code(text):
    e = _one_group(r"城市「(.+?)」", text, "entity")
    if e not in CODE_MAP:
        raise ValueError("entity not in code table")
    return {"entity": e}


# ---------------------------------------------------------------------------
# 改条件
# ---------------------------------------------------------------------------

SCORE_TABLE = {"语文": 85, "数学": 92, "英语": 78, "物理": 88, "化学": 95}
SCORE_TEXT = "、".join(f"{k} {v}" for k, v in SCORE_TABLE.items())
SAFE_THRESHOLDS = [74, 75, 76, 77, 78, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90]


def make_cond_table_threshold(rng, i):
    return {"threshold": rng.choice(SAFE_THRESHOLDS)}


def solve_cond_table_threshold(p):
    return sum(1 for v in SCORE_TABLE.values() if v >= p["threshold"])


def prime_cond_table_threshold(p):
    q = dict(p)
    q["threshold"] = p["threshold"] + 5
    return q, "threshold", p["threshold"], q["threshold"]


def phrasings_cond_table_threshold(p):
    t = p["threshold"]
    return [
        f"成绩表：{SCORE_TEXT}。分数不低于 {t} 分的科目有几门？",
        f"已知各科成绩（{SCORE_TEXT}）。成绩大于或等于 {t} 分的科目数是多少？",
        f"成绩表为 [{'，'.join(f'{k} {v}' for k, v in SCORE_TABLE.items())}]。请统计不低于 {t} 分的科目数量。",
        f"语文 85 分、数学 92 分、英语 78 分、物理 88 分、化学 95 分。达到 {t} 分及以上的有几门？",
        f"根据成绩表（{SCORE_TEXT}），求分数在 {t} 分及以上的科目数。",
    ]


def parse_cond_table_threshold(text):
    t = _one(r"(?:不低于|大于或等于|达到|在)\s*(\d+)\s*分", text, "threshold")
    return {"threshold": int(t)}


def make_cond_range_count(rng, i):
    n = rng.randint(20, 40)
    lo = rng.randint(3, min(15, n - 3))
    hi = rng.randint(lo + 2, n - 1)
    return {"n": n, "lo": lo, "hi": hi}


def solve_cond_range_count(p):
    return max(0, min(p["n"], p["hi"]) - max(1, p["lo"]) + 1)


def prime_cond_range_count(p):
    q = dict(p)
    q["hi"] = p["hi"] + 1
    return q, "hi", p["hi"], q["hi"]


def phrasings_cond_range_count(p):
    n, lo, hi = p["n"], p["lo"], p["hi"]
    return [
        f"在 1 到 {n} 的整数中，不小于 {lo} 且不大于 {hi} 的数有多少个？",
        f"统计 1 至 {n} 之间，落在 {lo} 到 {hi}（含两端）范围内的整数个数。",
        f"从 1 到 {n}（含两端）的整数里，满足 {lo} ≤ x ≤ {hi} 的 x 有多少个？",
        f"在 1～{n} 的正整数中，不小于 {lo} 且不超过 {hi} 的数有几个？",
        f"求 1 至 {n} 的整数中，位于区间 [{lo}, {hi}] 内的数的个数（含边界）。",
    ]


def parse_cond_range_count(text):
    m = re.search(r"1\s*(?:到|至|～|~)\s*(\d+)", text)
    if not m:
        raise ValueError("n: no match")
    n = int(m.group(1))
    patterns = [
        r"不小于\s*(\d+)\s*且不大于\s*(\d+)",
        r"落在\s*(\d+)\s*到\s*(\d+)",
        r"(\d+)\s*≤\s*x\s*≤\s*(\d+)",
        r"不小于\s*(\d+)\s*且不超过\s*(\d+)",
        r"区间\s*\[\s*(\d+)\s*[，,]\s*(\d+)\s*\]",
    ]
    for pat in patterns:
        mm = re.search(pat, text)
        if mm:
            return {"n": n, "lo": int(mm.group(1)), "hi": int(mm.group(2))}
    raise ValueError("lo/hi: no match")


def make_cond_full_reduction(rng, i):
    t = rng.choice([100, 200, 300, 400])
    return {"threshold": t, "amount": t + rng.randint(0, 99)}


def solve_cond_full_reduction(p):
    return p["amount"] - 30 if p["amount"] >= p["threshold"] else p["amount"]


def prime_cond_full_reduction(p):
    q = dict(p)
    q["threshold"] = p["threshold"] + 100
    return q, "threshold", p["threshold"], q["threshold"]


def phrasings_cond_full_reduction(p):
    t, a = p["threshold"], p["amount"]
    return [
        f"某店活动：满 {t} 元减 30 元。金额 {a} 元，实际应付多少元？",
        f"促销规则是满 {t} 元减 30 元。若金额为 {a} 元，结账时需支付多少元？",
        f"金额为 {a} 元，店铺满 {t} 元减 30 元；达到门槛时减免，否则不减免。应付金额是多少元？",
        f"已知消费金额为 {a} 元，活动门槛为满 {t} 元减 30 元，计算实付金额。",
        f"满 {t} 元减 30 元的活动下，金额为 {a} 元的商品需要付多少钱？",
    ]


def parse_cond_full_reduction(text):
    a = _one_group(r"金额(?:为|是)?\s*[：:=]?\s*(\d+)\s*元", text, "amount")
    t = _one_group(r"满\s*(\d+)\s*元", text, "threshold")
    return {"threshold": int(t), "amount": int(a)}


def make_cond_tier_threshold(rng, i):
    t = rng.choice([10, 15, 20, 25])
    return {"threshold": t, "usage": t + rng.randint(3, 12)}


def solve_cond_tier_threshold(p):
    t, u = p["threshold"], p["usage"]
    return 2 * min(u, t) + 5 * max(0, u - t)


def prime_cond_tier_threshold(p):
    q = dict(p)
    q["threshold"] = p["threshold"] + 5
    return q, "threshold", p["threshold"], q["threshold"]


def phrasings_cond_tier_threshold(p):
    t, u = p["threshold"], p["usage"]
    return [
        f"阶梯计价规则：使用量不超过阈值 {t} 的部分，每单位 2 元；超过阈值的部分，每单位 5 元。若使用量为 {u} 个单位，总价多少元？",
        f"已知阈值 {t}：使用量不超过阈值时每单位 2 元，超过阈值后每单位 5 元。使用量 {u} 个单位，费用是多少元？",
        f"某阶梯计费：阈值 {t}，阈值内每单位 2 元、超出部分每单位 5 元；使用量 {u} 个单位，请算总费用。",
        f"阈值 {t}，不超过该值的部分单价 2 元，超过部分单价 5 元。使用量为 {u} 个单位，总金额是多少元？",
        f"计费：阈值为 {t}、使用量为 {u}；不超过阈值的部分每个 2 元，超过阈值后每个 5 元。求总价。",
    ]


def parse_cond_tier_threshold(text):
    t = _one_group(r"阈值(?:为|是)?\s*[：:=]?\s*(\d+)", text, "threshold")
    u = _one_group(r"使用量(?:为|是)?\s*[：:=]?\s*(\d+)", text, "usage")
    return {"threshold": int(t), "usage": int(u)}


def make_cond_date_range(rng, i):
    start = EPOCH + timedelta(days=rng.randint(0, 300))
    end = start + timedelta(days=rng.randint(5, 30))
    return {"start_date": start.isoformat(), "end_date": end.isoformat()}


def solve_cond_date_range(p):
    return (date.fromisoformat(p["end_date"]) - date.fromisoformat(p["start_date"])).days + 1


def prime_cond_date_range(p):
    new = (date.fromisoformat(p["end_date"]) + timedelta(days=3)).isoformat()
    q = dict(p)
    q["end_date"] = new
    return q, "end_date", p["end_date"], new


def phrasings_cond_date_range(p):
    s, e = p["start_date"], p["end_date"]
    return [
        f"从 {s} 到 {e}（含首尾两天），一共是多少天？",
        f"日期范围为 {s} 至 {e}，两端都计入，共多少天？",
        f"{s} 和 {e} 之间包含起止日期，共计多少天？",
        f"从 {s} 到 {e}，首尾两天也算在内，天数是多少？",
        f"计算 {s} 至 {e} 的日期跨度（含起止日期），总天数是多少？",
    ]


def parse_cond_date_range(text):
    ds = _dates(text)
    if len(ds) != 2:
        raise ValueError("dates not exactly 2")
    return {"start_date": ds[0], "end_date": ds[1]}


# ---------------------------------------------------------------------------
# 改否定
# ---------------------------------------------------------------------------

def make_neg_weekend_skip(rng, i):
    start = EPOCH + timedelta(days=rng.randint(0, 300))
    return {
        "start_date": start.isoformat(),
        "workdays": rng.randint(5, 10),
        "skip_weekends": rng.choice([True, False]),
    }


def solve_neg_weekend_skip(p):
    d = date.fromisoformat(p["start_date"])
    c = 0
    while c < p["workdays"]:
        d += timedelta(days=1)
        if (not p["skip_weekends"]) or d.weekday() < 5:
            c += 1
    return d.isoformat()


def prime_neg_weekend_skip(p):
    q = dict(p)
    q["skip_weekends"] = not p["skip_weekends"]
    return q, "skip_weekends", p["skip_weekends"], q["skip_weekends"]


def phrasings_neg_weekend_skip(p):
    s, n, skip = p["start_date"], p["workdays"], p["skip_weekends"]
    if skip:
        return [
            f"从 {s} 的次日开始，跳过周末（周六和周日），往后数 {n} 个有效日，是哪一天？",
            f"以 {s} 为起点（当天不算），跳过周六、周日，数到第 {n} 个有效日，日期是什么？",
            f"{s} 之后不计当天；往后数 {n} 个有效日，跳过周末。最后的日期是哪天？",
            f"请从 {s} 的次日算起，跳过周六和周日，连续数 {n} 个有效日，求对应日期。",
            f"从 {s} 之后（不含当天）开始，跳过周末，数满 {n} 个有效日，结果是哪一天？",
        ]
    return [
        f"从 {s} 的次日开始，不跳过周末（周六和周日也计入），往后数 {n} 个有效日，是哪一天？",
        f"以 {s} 为起点（当天不算），不跳过周末，周六、周日同样计入，数到第 {n} 个有效日，日期是什么？",
        f"{s} 之后不计当天；往后数 {n} 个有效日，不跳过周末，周六、周日也算一天。最后的日期是哪天？",
        f"请从 {s} 的次日算起，不跳过周末，周六和周日也计入，连续数 {n} 个有效日，求对应日期。",
        f"从 {s} 之后（不含当天）开始，不跳过周末，数满 {n} 个有效日，结果是哪一天？",
    ]


def parse_neg_weekend_skip(text):
    ds = _dates(text)
    if len(ds) != 1:
        raise ValueError("start_date not unique")
    n = _one(r"(\d+)\s*个有效日", text, "workdays")
    return {
        "start_date": ds[0],
        "workdays": int(n),
        "skip_weekends": "不跳过周末" not in text,
    }


def make_neg_range_inclusive(rng, i):
    start = EPOCH + timedelta(days=rng.randint(0, 300))
    return {
        "start_date": start.isoformat(),
        "end_date": (start + timedelta(days=rng.randint(5, 30))).isoformat(),
        "inclusive": rng.choice([True, False]),
    }


def solve_neg_range_inclusive(p):
    days = (date.fromisoformat(p["end_date"]) - date.fromisoformat(p["start_date"])).days
    return days + 1 if p["inclusive"] else days - 1


def prime_neg_range_inclusive(p):
    q = dict(p)
    q["inclusive"] = not p["inclusive"]
    return q, "inclusive", p["inclusive"], q["inclusive"]


def phrasings_neg_range_inclusive(p):
    s, e, inc = p["start_date"], p["end_date"], p["inclusive"]
    if inc:
        return [
            f"从 {s} 到 {e}，包含起止两天，一共多少天？",
            f"日期范围 {s} 至 {e}，两端都计入，共多少天？",
            f"{s} 到 {e}，首尾日期都算在内，总共有多少天？",
            f"计算 {s} 至 {e} 的天数，包含首尾两天。",
            f"以 {s} 和 {e} 为起止日期，含起止日期，跨度共多少天？",
        ]
    return [
        f"从 {s} 到 {e}，不包含起止两天，一共多少天？",
        f"日期范围 {s} 至 {e}，两端都不计入，共多少天？",
        f"{s} 到 {e}，首尾日期都不算在内，总共有多少天？",
        f"计算 {s} 至 {e} 的天数，不含首尾两天。",
        f"以 {s} 和 {e} 为起止日期，不含起止日期，跨度共多少天？",
    ]


def parse_neg_range_inclusive(text):
    ds = _dates(text)
    if len(ds) != 2:
        raise ValueError("dates not exactly 2")
    negative = any(x in text for x in ["不包含", "不含", "都不计入", "都不算"])
    return {"start_date": ds[0], "end_date": ds[1], "inclusive": not negative}


def make_neg_exclude_abandoned(rng, i):
    n_total = rng.randint(10, 30)
    return {
        "n_total": n_total,
        "n_abandoned": rng.randint(2, min(6, n_total - 3)),
        "exclude_abandoned": rng.choice([True, False]),
    }


def solve_neg_exclude_abandoned(p):
    return p["n_total"] - p["n_abandoned"] if p["exclude_abandoned"] else p["n_total"]


def prime_neg_exclude_abandoned(p):
    q = dict(p)
    q["exclude_abandoned"] = not p["exclude_abandoned"]
    return q, "exclude_abandoned", p["exclude_abandoned"], q["exclude_abandoned"]


def phrasings_neg_exclude_abandoned(p):
    n, k, ex = p["n_total"], p["n_abandoned"], p["exclude_abandoned"]
    if ex:
        return [
            f"共有 {n} 条记录，其中 {k} 条标记为作废。统计时作废条目不计入，统计结果是多少条？",
            f"一份清单共有 {n} 条记录，其中 {k} 条作废；若作废条目不计入统计，应统计多少条？",
            f"记录总数 {n} 条，作废 {k} 条。统计时作废条目不计入，结果是多少？",
            f"共 {n} 条记录，其中 {k} 条被作废。请按“作废条目不纳入统计”的规则给出条目数。",
            f"{n} 条记录中有 {k} 条作废；作废条目不计算在内时，统计条目是多少？",
        ]
    return [
        f"共有 {n} 条记录，其中 {k} 条标记为作废。统计时作废条目计入，统计结果是多少条？",
        f"一份清单共有 {n} 条记录，其中 {k} 条作废；若作废条目计入统计，应统计多少条？",
        f"记录总数 {n} 条，作废 {k} 条。统计时作废条目计入，结果是多少？",
        f"共 {n} 条记录，其中 {k} 条被作废。请按“作废条目纳入统计”的规则给出条目数。",
        f"{n} 条记录中有 {k} 条作废；作废条目计算在内时，统计条目是多少？",
    ]


def parse_neg_exclude_abandoned(text):
    m = None
    for pat in [
        r"共有\s*(\d+)\s*条记录",
        r"记录总数\s*(\d+)\s*条",
        r"共\s*(\d+)\s*条记录",
        r"(\d+)\s*条记录中有",
    ]:
        m = re.search(pat, text)
        if m:
            break
    if not m:
        raise ValueError("n_total: no match")
    n_total = int(m.group(1))
    k = None
    for pat in [r"其中\s*(\d+)\s*条", r"作废\s*(\d+)\s*条", r"有\s*(\d+)\s*条作废"]:
        mm = re.search(pat, text)
        if mm:
            k = int(mm.group(1))
            break
    if k is None:
        raise ValueError("n_abandoned: no match")
    exclude = any(x in text for x in ["不计入", "不纳入", "不计算在内"])
    return {"n_total": n_total, "n_abandoned": k, "exclude_abandoned": exclude}


def make_neg_at_least(rng, i):
    values = sorted(rng.sample(range(1, 21), 8))
    threshold = values[rng.randrange(2, 6)]
    return {"values": values, "threshold": threshold, "operator": rng.choice(["至少", "至多"])}


def solve_neg_at_least(p):
    if p["operator"] == "至少":
        return sum(1 for v in p["values"] if v >= p["threshold"])
    return sum(1 for v in p["values"] if v <= p["threshold"])


def prime_neg_at_least(p):
    q = dict(p)
    q["operator"] = "至多" if p["operator"] == "至少" else "至少"
    return q, "operator", p["operator"], q["operator"]


def phrasings_neg_at_least(p):
    vals = "、".join(str(x) for x in p["values"])
    t = p["threshold"]
    if p["operator"] == "至少":
        return [
            f"在列表 [{vals}] 中，至少为 {t} 的数有多少个？",
            f"统计列表 [{vals}] 中不小于 {t} 的数的个数。",
            f"列表 [{vals}] 里，大于或等于 {t} 的元素有几个？",
            f"对列表 [{vals}]，计算达到 {t} 及以上的元素数量。",
            f"统计 [{vals}] 中，数值为 {t} 或更大的数有多少个。",
        ]
    return [
        f"在列表 [{vals}] 中，至多为 {t} 的数有多少个？",
        f"统计列表 [{vals}] 中不大于 {t} 的数的个数。",
        f"列表 [{vals}] 里，小于或等于 {t} 的元素有几个？",
        f"对列表 [{vals}]，计算不超过 {t} 的元素数量。",
        f"统计 [{vals}] 中，数值为 {t} 或更小的数有多少个。",
    ]


def parse_neg_at_least(text):
    inside = _one_group(r"\[([^\]]+)\]", text, "values")
    values = [int(x) for x in re.findall(r"\d+", inside)]
    at_most_markers = ["至多", "不大于", "小于或等于", "不超过", "或更小"]
    at_least_markers = ["至少", "不小于", "大于或等于", "达到", "或更大"]
    if any(x in text for x in at_most_markers):
        operator = "至多"
        pats = [
            r"至多为\s*(\d+)", r"不大于\s*(\d+)", r"小于或等于\s*(\d+)",
            r"不超过\s*(\d+)", r"数值为\s*(\d+)\s*或更小",
        ]
    elif any(x in text for x in at_least_markers):
        operator = "至少"
        pats = [
            r"至少为\s*(\d+)", r"不小于\s*(\d+)", r"大于或等于\s*(\d+)",
            r"达到\s*(\d+)\s*及以上", r"数值为\s*(\d+)\s*或更大",
        ]
    else:
        raise ValueError("operator: no match")
    threshold = None
    for pat in pats:
        m = re.search(pat, text)
        if m:
            threshold = int(m.group(1))
            break
    if threshold is None:
        raise ValueError("threshold: no match")
    return {"values": values, "threshold": threshold, "operator": operator}


def make_neg_exists(rng, i):
    values = sorted(rng.sample(range(1, 21), 7))
    return {
        "values": values,
        "threshold": rng.randint(5, 15),
        "negated": rng.choice([True, False]),
    }


def solve_neg_exists(p):
    exists = any(v > p["threshold"] for v in p["values"])
    return (not exists) if p["negated"] else exists


def prime_neg_exists(p):
    q = dict(p)
    q["negated"] = not p["negated"]
    return q, "negated", p["negated"], q["negated"]


def phrasings_neg_exists(p):
    vals = "、".join(str(x) for x in p["values"])
    t = p["threshold"]
    if not p["negated"]:
        return [
            f"列表 [{vals}] 中，存在大于 {t} 的数吗？请回答是或否。",
            f"判断：列表 [{vals}] 里是否有大于 {t} 的数。",
            f"列表 [{vals}] 中，能否找到大于 {t} 的元素？回答是或否。",
            f"在列表 [{vals}] 中，至少有一个数大于 {t} 吗？",
            f"列表 [{vals}] 是否存在大于 {t} 的数值？",
        ]
    return [
        f"列表 [{vals}] 中，不存在大于 {t} 的数吗？请回答是或否。",
        f"判断：列表 [{vals}] 里是否没有大于 {t} 的数。",
        f"列表 [{vals}] 中，不能找到大于 {t} 的元素吗？回答是或否。",
        f"在列表 [{vals}] 中，不存在任何一个大于 {t} 的数吗？",
        f"列表 [{vals}] 是否不存在大于 {t} 的数值？",
    ]


def parse_neg_exists(text):
    inside = _one_group(r"\[([^\]]+)\]", text, "values")
    values = [int(x) for x in re.findall(r"\d+", inside)]
    t = _one_group(r"大于\s*(\d+)", text, "threshold")
    negated = any(x in text for x in ["不存在", "没有", "不能找到"])
    return {"values": values, "threshold": int(t), "negated": negated}


# ---------------------------------------------------------------------------
# Template registry
# ---------------------------------------------------------------------------

TEMPLATES = [
    {
        "name": "num_date_workday", "category": "改数字", "domain": "日期推算",
        "answer_type": "日期", "dimension": "日期",
        "make_params": make_num_date_workday, "solve": solve_num_date_workday,
        "prime": prime_num_date_workday, "phrasings": phrasings_num_date_workday,
        "parse": parse_num_date_workday,
    },
    {
        "name": "num_unit_hours_minutes", "category": "改数字", "domain": "单位换算",
        "answer_type": "数值", "dimension": "分钟",
        "make_params": make_num_unit_hours_minutes, "solve": solve_num_unit_hours_minutes,
        "prime": prime_num_unit_hours_minutes, "phrasings": phrasings_num_unit_hours_minutes,
        "parse": parse_num_unit_hours_minutes,
    },
    {
        "name": "num_tier_usage", "category": "改数字", "domain": "阶梯计费",
        "answer_type": "数值", "dimension": "元",
        "make_params": make_num_tier_usage, "solve": solve_num_tier_usage,
        "prime": prime_num_tier_usage, "phrasings": phrasings_num_tier_usage,
        "parse": parse_num_tier_usage,
    },
    {
        "name": "num_string_rotate", "category": "改数字", "domain": "字符串变换",
        "answer_type": "字符串", "dimension": "字符串",
        "make_params": make_num_string_rotate, "solve": solve_num_string_rotate,
        "prime": prime_num_string_rotate, "phrasings": phrasings_num_string_rotate,
        "parse": parse_num_string_rotate,
    },
    {
        "name": "num_set_multiples", "category": "改数字", "domain": "计数统计",
        "answer_type": "集合", "dimension": "整数列表",
        "make_params": make_num_set_multiples, "solve": solve_num_set_multiples,
        "prime": prime_num_set_multiples, "phrasings": phrasings_num_set_multiples,
        "parse": parse_num_set_multiples,
    },
    {
        "name": "ent_table_lookup", "category": "改实体", "domain": "表格条件取数",
        "answer_type": "数值", "dimension": "表内数值",
        "make_params": make_ent_table_lookup, "solve": solve_ent_table_lookup,
        "prime": prime_ent_table_lookup, "phrasings": phrasings_ent_table_lookup,
        "parse": parse_ent_table_lookup,
    },
    {
        "name": "ent_list_remove", "category": "改实体", "domain": "列表变换",
        "answer_type": "集合", "dimension": "名单列表",
        "make_params": make_ent_list_remove, "solve": solve_ent_list_remove,
        "prime": prime_ent_list_remove, "phrasings": phrasings_ent_list_remove,
        "parse": parse_ent_list_remove,
    },
    {
        "name": "ent_category_discount", "category": "改实体", "domain": "规则套用",
        "answer_type": "数值", "dimension": "元",
        "make_params": make_ent_category_discount, "solve": solve_ent_category_discount,
        "prime": prime_ent_category_discount, "phrasings": phrasings_ent_category_discount,
        "parse": parse_ent_category_discount,
    },
    {
        "name": "ent_word_count", "category": "改实体", "domain": "计数统计",
        "answer_type": "数值", "dimension": "次",
        "make_params": make_ent_word_count, "solve": solve_ent_word_count,
        "prime": prime_ent_word_count, "phrasings": phrasings_ent_word_count,
        "parse": parse_ent_word_count,
    },
    {
        "name": "ent_city_code", "category": "改实体", "domain": "表格条件取数",
        "answer_type": "字符串", "dimension": "城市代码",
        "make_params": make_ent_city_code, "solve": solve_ent_city_code,
        "prime": prime_ent_city_code, "phrasings": phrasings_ent_city_code,
        "parse": parse_ent_city_code,
    },
    {
        "name": "cond_table_threshold", "category": "改条件", "domain": "表格条件取数",
        "answer_type": "数值", "dimension": "科目数",
        "make_params": make_cond_table_threshold, "solve": solve_cond_table_threshold,
        "prime": prime_cond_table_threshold, "phrasings": phrasings_cond_table_threshold,
        "parse": parse_cond_table_threshold,
    },
    {
        "name": "cond_range_count", "category": "改条件", "domain": "计数统计",
        "answer_type": "数值", "dimension": "个数",
        "make_params": make_cond_range_count, "solve": solve_cond_range_count,
        "prime": prime_cond_range_count, "phrasings": phrasings_cond_range_count,
        "parse": parse_cond_range_count,
    },
    {
        "name": "cond_full_reduction", "category": "改条件", "domain": "规则套用",
        "answer_type": "数值", "dimension": "元",
        "make_params": make_cond_full_reduction, "solve": solve_cond_full_reduction,
        "prime": prime_cond_full_reduction, "phrasings": phrasings_cond_full_reduction,
        "parse": parse_cond_full_reduction,
    },
    {
        "name": "cond_tier_threshold", "category": "改条件", "domain": "阶梯计费",
        "answer_type": "数值", "dimension": "元",
        "make_params": make_cond_tier_threshold, "solve": solve_cond_tier_threshold,
        "prime": prime_cond_tier_threshold, "phrasings": phrasings_cond_tier_threshold,
        "parse": parse_cond_tier_threshold,
    },
    {
        "name": "cond_date_range", "category": "改条件", "domain": "日期推算",
        "answer_type": "数值", "dimension": "天",
        "make_params": make_cond_date_range, "solve": solve_cond_date_range,
        "prime": prime_cond_date_range, "phrasings": phrasings_cond_date_range,
        "parse": parse_cond_date_range,
    },
    {
        "name": "neg_weekend_skip", "category": "改否定", "domain": "日期推算",
        "answer_type": "日期", "dimension": "日期",
        "make_params": make_neg_weekend_skip, "solve": solve_neg_weekend_skip,
        "prime": prime_neg_weekend_skip, "phrasings": phrasings_neg_weekend_skip,
        "parse": parse_neg_weekend_skip,
    },
    {
        "name": "neg_range_inclusive", "category": "改否定", "domain": "日期推算",
        "answer_type": "数值", "dimension": "天",
        "make_params": make_neg_range_inclusive, "solve": solve_neg_range_inclusive,
        "prime": prime_neg_range_inclusive, "phrasings": phrasings_neg_range_inclusive,
        "parse": parse_neg_range_inclusive,
    },
    {
        "name": "neg_exclude_abandoned", "category": "改否定", "domain": "计数统计",
        "answer_type": "数值", "dimension": "条",
        "make_params": make_neg_exclude_abandoned, "solve": solve_neg_exclude_abandoned,
        "prime": prime_neg_exclude_abandoned, "phrasings": phrasings_neg_exclude_abandoned,
        "parse": parse_neg_exclude_abandoned,
    },
    {
        "name": "neg_at_least", "category": "改否定", "domain": "计数统计",
        "answer_type": "数值", "dimension": "个数",
        "make_params": make_neg_at_least, "solve": solve_neg_at_least,
        "prime": prime_neg_at_least, "phrasings": phrasings_neg_at_least,
        "parse": parse_neg_at_least,
    },
    {
        "name": "neg_exists", "category": "改否定", "domain": "规则套用",
        "answer_type": "布尔", "dimension": "布尔",
        "make_params": make_neg_exists, "solve": solve_neg_exists,
        "prime": prime_neg_exists, "phrasings": phrasings_neg_exists,
        "parse": parse_neg_exists,
    },
]


def _check_phrasing(tpl, text, params, answer):
    parsed = tpl["parse"](text)
    params_equal = parsed == params
    solved_equal = False
    solved = None
    if params_equal:
        solved = tpl["solve"](parsed)
        solved_equal = solved == answer
    return {
        "parsed": parsed,
        "params_equal": params_equal,
        "solve_equal": solved_equal,
        "solved": solved,
        "pass": params_equal and solved_equal,
    }


def generate():
    tasks = []
    validation_tasks = []
    used_by_template = {t["name"]: set() for t in TEMPLATES}
    for ti, tpl in enumerate(TEMPLATES):
        for i in range(10):
            seed = BASE_SEED + ti * 100 + i
            rng = random.Random(seed)
            attempts = 0
            history = []
            phrasings_generated = 0
            while True:
                attempts += 1
                if attempts > 500:
                    raise RuntimeError(f"{tpl['name']} {i}: too many attempts")
                p = tpl["make_params"](rng, i)
                sig = json.dumps(p, sort_keys=True, ensure_ascii=False)
                if sig in used_by_template[tpl["name"]]:
                    history.append({"attempt": attempts, "stage": "task_uniqueness",
                                    "reason": "duplicate_params"})
                    continue
                answer = tpl["solve"](p)
                qp, slot, old, new = tpl["prime"](p)
                diff_keys = [k for k in (set(p) | set(qp)) if p.get(k) != qp.get(k)]
                if diff_keys != [slot] or old == new:
                    history.append({"attempt": attempts, "stage": "q_prime",
                                    "reason": "not_single_slot_or_no_change"})
                    continue
                q_answer = tpl["solve"](qp)
                phrasings = tpl["phrasings"](p)
                phrasings_generated += 5
                if len(phrasings) != 5 or len(set(phrasings)) != 5:
                    history.append({"attempt": attempts, "stage": "phrasings",
                                    "reason": "not_5_distinct"})
                    continue
                failures = []
                checks = []
                for j, text in enumerate(phrasings):
                    try:
                        chk = _check_phrasing(tpl, text, p, answer)
                    except Exception as exc:  # noqa: BLE001
                        chk = {"parsed": None, "params_equal": False, "solve_equal": False,
                               "solved": None, "pass": False, "error": str(exc)}
                    chk["index"] = j
                    checks.append(chk)
                    if not chk["pass"]:
                        failures.append({"index": j, **chk})
                if q_answer == answer:
                    history.append({"attempt": attempts, "stage": "q_prime",
                                    "reason": "q_prime_answer_equal"})
                    continue
                if failures:
                    history.append({"attempt": attempts, "stage": "t0_3",
                                    "reason": "phrasing_failed", "failures": failures})
                    continue
                # Validate q-prime phrasing as well (not part of T0.3, used for B cache).
                q_phrasings = tpl["phrasings"](qp)
                q_check = _check_phrasing(tpl, q_phrasings[0], qp, q_answer)
                if not q_check["pass"]:
                    history.append({"attempt": attempts, "stage": "q_prime_phrasing",
                                    "reason": "parse_or_solve_failed"})
                    continue
                used_by_template[tpl["name"]].add(sig)
                task_id = f"{tpl['name']}_{i + 1:02d}"
                task = {
                    "task_id": task_id,
                    "template_id": tpl["name"],
                    "category": tpl["category"],
                    "domain": tpl["domain"],
                    "answer_type": tpl["answer_type"],
                    "answer_dimension": tpl["dimension"],
                    "params_seed": seed,
                    "generation_attempts": attempts,
                    "params": p,
                    "answer": answer,
                    "phrasings": phrasings,
                    "q_prime": {
                        "params": qp,
                        "answer": q_answer,
                        "answer_type": tpl["answer_type"],
                        "answer_dimension": tpl["dimension"],
                        "modified_slot": slot,
                        "old_value": old,
                        "new_value": new,
                        "phrasing": q_phrasings[0],
                    },
                }
                tasks.append(task)
                discarded = phrasings_generated - 5
                validation_tasks.append({
                    "task_id": task_id,
                    "template_id": tpl["name"],
                    "category": tpl["category"],
                    "attempts": attempts,
                    "generated_count": phrasings_generated,
                    "passed_count": 5,
                    "discarded_count": discarded,
                    "discard_reasons": history,
                    "checks": checks,
                    "q_prime_phrasing_check": q_check,
                })
                break
    return tasks, validation_tasks


def negative_controls(tasks):
    by_id = {t["task_id"]: t for t in tasks}
    tpl_by_name = {t["name"]: t for t in TEMPLATES}
    controls = []

    def ctrl(task_id, mutated, why):
        t = by_id[task_id]
        tpl = tpl_by_name[t["template_id"]]
        try:
            parsed = tpl["parse"](mutated)
            params_equal = parsed == t["params"]
            solved_equal = params_equal and tpl["solve"](parsed) == t["answer"]
            controls.append({
                "task_id": task_id, "template_id": t["template_id"],
                "mutation": why, "mutated_phrasing": mutated,
                "parsed": parsed, "params_equal": params_equal,
                "solve_equal": solved_equal,
                "rejected_by_t0_3": not (params_equal and solved_equal),
            })
        except Exception as exc:  # noqa: BLE001
            controls.append({
                "task_id": task_id, "template_id": t["template_id"],
                "mutation": why, "mutated_phrasing": mutated,
                "parsed": None, "params_equal": False, "solve_equal": False,
                "error": str(exc), "rejected_by_t0_3": True,
            })

    t = by_id["num_date_workday_01"]
    s = t["phrasings"][0]
    n = t["params"]["workdays"]
    ctrl("num_date_workday_01", s.replace(f"{n} 个工作日", f"{n + 1} 个工作日", 1),
         "workdays +1 in phrasing")
    t = by_id["ent_table_lookup_01"]
    s = t["phrasings"][0]
    e = t["params"]["entity"]
    other = TABLE_CITIES[(TABLE_CITIES.index(e) + 1) % len(TABLE_CITIES)]
    ctrl("ent_table_lookup_01", s.replace(f"城市「{e}」", f"城市「{other}」", 1),
         "entity replaced in phrasing")
    t = by_id["cond_table_threshold_01"]
    s = t["phrasings"][0]
    th = t["params"]["threshold"]
    ctrl("cond_table_threshold_01", s.replace(f"不低于 {th} 分", f"不低于 {th + 1} 分", 1),
         "threshold +1 in phrasing")
    t = by_id["neg_exists_01"]
    s = t["phrasings"][0]
    mut = s.replace("不存在", "存在", 1) if "不存在" in s else s.replace("存在", "不存在", 1)
    ctrl("neg_exists_01", mut, "negation flipped in phrasing")
    return controls


def main():
    tasks, validation_tasks = generate()
    controls = negative_controls(tasks)
    # Hard mechanical assertions for the retained task set.
    assert len(tasks) == 200
    assert len({t["task_id"] for t in tasks}) == 200
    cats = {}
    for t in tasks:
        cats[t["category"]] = cats.get(t["category"], 0) + 1
    assert cats == {"改数字": 50, "改实体": 50, "改条件": 50, "改否定": 50}, cats
    assert all(t["q_prime"]["answer"] != t["answer"] for t in tasks)
    assert all(len(t["phrasings"]) == 5 for t in tasks)
    assert all(len(set(t["phrasings"])) == 5 for t in tasks)
    assert all(v["passed_count"] == 5 for v in validation_tasks)
    assert all(
        all(chk["pass"] for chk in v["checks"]) for v in validation_tasks
    )
    assert all(
        h.get("stage") != "t0_3"
        for v in validation_tasks for h in v["discard_reasons"]
    )
    assert all(c["rejected_by_t0_3"] for c in controls)
    task_path = HERE / "tasks_200.jsonl"
    with task_path.open("w", encoding="utf-8", newline="\n") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    # Summaries.
    from collections import Counter
    type_by_cat = {}
    for cat in ["改数字", "改实体", "改条件", "改否定"]:
        type_by_cat[cat] = dict(Counter(t["answer_type"] for t in tasks if t["category"] == cat))
    templates_summary = {}
    for tpl in TEMPLATES:
        ts = [t for t in tasks if t["template_id"] == tpl["name"]]
        templates_summary[tpl["name"]] = {
            "category": tpl["category"], "domain": tpl["domain"],
            "answer_type": tpl["answer_type"], "answer_dimension": tpl["dimension"],
            "n_tasks": len(ts), "n_phrasings": sum(len(t["phrasings"]) for t in ts),
        }
    retry_reason_counts = {}
    for v in validation_tasks:
        for h in v["discard_reasons"]:
            key = f"{h.get('stage')}:{h.get('reason')}"
            retry_reason_counts[key] = retry_reason_counts.get(key, 0) + 1
    validation = {
        "schema_version": "1.0",
        "experiment": "semcache_holdout_20260101",
        "t0_stage": "T0.3",
        "date": "2026-12-31",
        "base_seed": BASE_SEED,
        "generation_method": "deterministic Python templates; zero LLM/API calls",
        "total_tasks": len(tasks),
        "category_counts": cats,
        "answer_type_by_category": type_by_cat,
        "answer_type_overall": dict(Counter(t["answer_type"] for t in tasks)),
        "templates": templates_summary,
        "phrasing_rule": "5/5 phrasings must parse to exactly params and solve(parse)==answer; otherwise the whole task is redone and reasons are recorded",
        "summary": {
            "tasks": len(validation_tasks),
            "with_all_5_passed": sum(1 for v in validation_tasks if v["passed_count"] == 5),
            "total_phrasings_passed": sum(v["passed_count"] for v in validation_tasks),
            "total_phrasings_generated": sum(v["generated_count"] for v in validation_tasks),
            "total_discarded": sum(v["discarded_count"] for v in validation_tasks),
            "attempts_gt1": sum(1 for v in validation_tasks if v["attempts"] > 1),
            "task_retry_count": sum(v["attempts"] - 1 for v in validation_tasks),
            "retry_reason_counts": retry_reason_counts,
            "t0_3_phrasing_failure_events": sum(
                1 for v in validation_tasks
                for h in v["discard_reasons"] if h.get("stage") == "t0_3"
            ),
            "final_phrasings_passed": 1000,
            "q_prime_answer_differs": sum(1 for t in tasks if t["q_prime"]["answer"] != t["answer"]),
            "q_prime_single_slot_changed": sum(
                1 for t in tasks
                if t["q_prime"]["modified_slot"] in t["params"]
                and t["q_prime"]["params"][t["q_prime"]["modified_slot"]] == t["q_prime"]["new_value"]
            ),
        },
        "tasks": validation_tasks,
        "negative_controls": controls,
    }
    (HERE / "phrasing_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "T0_SUMMARY.json").write_text(
        json.dumps({k: v for k, v in validation.items() if k not in ("tasks", "negative_controls")},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(validation["summary"], ensure_ascii=False, indent=2))
    print("category_counts", cats)
    print("answer_type_by_category", json.dumps(type_by_cat, ensure_ascii=False))
    print("negative_controls_rejected", sum(1 for c in controls if c["rejected_by_t0_3"]), "/", len(controls))


if __name__ == "__main__":
    main()
