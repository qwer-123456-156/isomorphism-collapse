# -*- coding: utf-8 -*-
"""A-side positive-control gate check.

Inputs (all frozen in the repository; nothing is regenerated here):
- tasks_200.jsonl: cache text is each task's phrasings[0];
  queries are each task's phrasings[1:5] (1-based: 2nd-5th), 4 per task.
- generator.py: parameter parsing uses the existing per-template parsers
  through TEMPLATES[name]["parse"]; no parser is reimplemented here.
- similarity_pairs.csv: frozen A-side cosine similarities.
- A_effectiveness.csv: frozen embedding order and threshold grid.

Gate: a similarity hit is refused when the query cannot be parsed or when
its parsed parameter table differs in any slot from the cached item's
parsed parameter table.

CSV goes to stdout by default; the final one-line summary goes to stderr,
so the work-order command that redirects stdout to the CSV keeps the CSV
clean.  Use --out to write the CSV to a file instead.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEMCACHE_DIR = HERE.parent
TASKS_PATH = SEMCACHE_DIR / "tasks_200.jsonl"
SIMILARITIES_PATH = SEMCACHE_DIR / "similarity_pairs.csv"
A_EFF_PATH = SEMCACHE_DIR / "A_effectiveness.csv"

FIELDS = [
    "embedding",
    "threshold",
    "total_queries",
    "rejected_num",
    "allowed_hits",
    "correct_delivery_num",
    "recompute_num",
    "miss_kill_rate",
    "parse_fail_num",
]

# Work-order T8: cache = phrasings[0]; queries = phrasings[1..4]
# (1-based: 2nd-5th) => 200 tasks x 4 queries = 800 total_queries.
# These are the zero-based indices into each 5-element phrasings list.
QUERY_PHRASE_INDEXES = (1, 2, 3, 4)


def same_slots(left, right) -> bool:
    """Compare two parsed parameter tables slot by slot."""
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    if set(left) != set(right):
        return False
    return all(left[key] == right[key] for key in left)


def load_inputs():
    for path in (TASKS_PATH, SIMILARITIES_PATH, A_EFF_PATH):
        if not path.is_file():
            raise SystemExit(f"缺少 A 侧文件：{path}")

    sys.path.insert(0, str(SEMCACHE_DIR))
    try:
        import generator as gen
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"无法导入 generator.py：{exc}") from exc

    templates = {item["name"]: item for item in gen.TEMPLATES}

    with A_EFF_PATH.open(encoding="utf-8-sig", newline="") as handle:
        a_rows = list(csv.DictReader(handle))
    if not a_rows:
        raise SystemExit(f"缺少阈值/嵌入网格：{A_EFF_PATH}")
    embeddings = list(dict.fromkeys(row["embedding"] for row in a_rows))
    thresholds = sorted({float(row["threshold"]) for row in a_rows})

    with TASKS_PATH.open(encoding="utf-8") as handle:
        tasks = [json.loads(line) for line in handle if line.strip()]
    if not tasks:
        raise SystemExit(f"缺少 A 侧题目：{TASKS_PATH}")

    sims = {}
    with SIMILARITIES_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["condition"] != "A":
                continue
            key = (row["embedding"], row["task_id"], int(row["query_index"]))
            sims[key] = (float(row["similarity"]), row.get("query_text"))

    return templates, embeddings, thresholds, tasks, sims


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="optional CSV output path")
    args = parser.parse_args()

    templates, embeddings, thresholds, tasks, sims = load_inputs()

    gate_ok = {}
    cache_phrases = {}
    parse_fail_total = 0

    for task in tasks:
        task_id = task["task_id"]
        template = templates.get(task["template_id"])
        if template is None or not callable(template.get("parse")):
            raise SystemExit(
                f"generator.py 中找不到解析器：{task['template_id']}（任务 {task_id}）"
            )
        parse = template["parse"]
        phrasings = task.get("phrasings")
        if not isinstance(phrasings, list) or len(phrasings) <= max(QUERY_PHRASE_INDEXES):
            raise SystemExit(f"A 侧表述缺失：{task_id}（{TASKS_PATH}）")

        cache_text = phrasings[0]
        cache_phrases[task_id] = cache_text
        try:
            cache_params = parse(cache_text)
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(f"A 侧缓存项参数无法解析：{task_id}：{exc}") from exc
        if not isinstance(cache_params, dict):
            raise SystemExit(f"A 侧缓存项参数不是字典：{task_id}")

        for index in QUERY_PHRASE_INDEXES:
            text = phrasings[index]
            try:
                parsed = parse(text)
            except Exception:  # noqa: BLE001
                parse_fail_total += 1
                gate_ok[(task_id, index)] = False
                continue
            gate_ok[(task_id, index)] = same_slots(parsed, cache_params)

    # Validate that every selected similarity row exists and corresponds to
    # the same frozen text that is being parsed above.
    for embedding in embeddings:
        for task in tasks:
            task_id = task["task_id"]
            for index in QUERY_PHRASE_INDEXES:
                key = (embedding, task_id, index)
                if key not in sims:
                    raise SystemExit(
                        f"缺少 similarity_pairs.csv 行：{embedding}, A, {task_id}, {index}（{SIMILARITIES_PATH}）"
                    )
                _, query_text = sims[key]
                if query_text is not None and query_text != task["phrasings"][index]:
                    raise SystemExit(
                        f"similarity_pairs.csv 查询文本与 tasks_200 不一致：{embedding}, {task_id}, {index}"
                    )

    rows = []
    for embedding in embeddings:
        for threshold in thresholds:
            total_queries = 0
            rejected_num = 0
            allowed_hits = 0

            for task in tasks:
                task_id = task["task_id"]
                for index in QUERY_PHRASE_INDEXES:
                    total_queries += 1
                    similarity = sims[(embedding, task_id, index)][0]
                    hit = similarity >= threshold
                    if hit:
                        if gate_ok[(task_id, index)]:
                            allowed_hits += 1
                        else:
                            rejected_num += 1

            # A is the positive control: cached answers are correct, and
            # misses/rejections recompute.  Following run_B.py's definition
            # (correct_delivery_num = n_queries - wrong_delivered), every A
            # query is a correct final delivery.
            correct_delivery_num = total_queries
            recompute_num = total_queries - allowed_hits
            miss_kill_rate = rejected_num / total_queries if total_queries else None

            if total_queries != 800:
                raise SystemExit(f"total_queries={total_queries}，应为 800；停止，不许调口径。")
            rows.append(
                {
                    "embedding": embedding,
                    "threshold": f"{threshold:.2f}",
                    "total_queries": total_queries,
                    "rejected_num": rejected_num,
                    "allowed_hits": allowed_hits,
                    "correct_delivery_num": correct_delivery_num,
                    "recompute_num": recompute_num,
                    "miss_kill_rate": "NA" if miss_kill_rate is None else f"{miss_kill_rate:.9f}",
                    "parse_fail_num": parse_fail_total,
                }
            )

    if args.out is not None:
        with args.out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        summary_stream = sys.stderr
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        summary_stream = sys.stderr

    total_queries_sum = sum(row["total_queries"] for row in rows)
    rejected_sum = sum(row["rejected_num"] for row in rows)
    allowed_sum = sum(row["allowed_hits"] for row in rows)
    rate = rejected_sum / total_queries_sum if total_queries_sum else None
    rate_text = "NA" if rate is None else f"{rate:.9f}"
    print(
        f"总结（{len(rows)} 行合计）：总查询数={total_queries_sum} / "
        f"rejected_num={rejected_sum} / allowed_hits={allowed_sum} / "
        f"miss_kill_rate={rate_text}",
        file=summary_stream,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
