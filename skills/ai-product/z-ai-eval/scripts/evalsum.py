#!/usr/bin/env python3
"""评测集校验与结果汇总。只用标准库。

  evalsum.py check <cases.jsonl>
  evalsum.py summary <cases.jsonl> <results_旧版.jsonl> [<results_新版.jsonl>]

cases.jsonl 每行一条用例：id、group、source、rubrics（细则编号列表）等。
results.jsonl 每行是一条用例的一次运行：id、run、verdicts（细则编号 -> 是/否）。
一条用例跑了多次时：H 开头的细则要每次都是「是」才算通过，其余细则按多数。
一条用例的全部细则都通过，这条用例才算通过。
"""
import collections
import json
import math
import sys

YES = {"是", "yes", "y", "true", "pass", "通过", "1"}
NO = {"否", "no", "n", "false", "fail", "不通过", "0"}
GROUPS = ["核心", "长尾", "对抗", "回归"]
SOURCES = ["真实", "编写"]


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"{path} 第 {n} 行不是合法 JSON：{e}")
    return rows


def load_cases(path):
    cases = load(path)
    problems = []
    seen = set()
    for i, c in enumerate(cases, 1):
        cid = c.get("id")
        if not cid:
            problems.append(f"第 {i} 条没有 id")
            continue
        if cid in seen:
            problems.append(f"id 重复：{cid}")
        seen.add(cid)
        if c.get("group") not in GROUPS:
            problems.append(f"{cid} 的 group 不在 {GROUPS} 里：{c.get('group')!r}")
        if c.get("source") not in SOURCES:
            problems.append(f"{cid} 的 source 不在 {SOURCES} 里：{c.get('source')!r}")
        if not c.get("rubrics"):
            problems.append(f"{cid} 没有 rubrics")
        if "input" not in c:
            problems.append(f"{cid} 没有 input")
    return cases, problems


def cmd_check(path):
    cases, problems = load_cases(path)
    print(f"用例数：{len(cases)}")
    by_group = collections.Counter(c.get("group") for c in cases)
    by_source = collections.Counter(c.get("source") for c in cases)
    by_rubric = collections.Counter(r for c in cases for r in c.get("rubrics", []))
    print("按分组：" + "，".join(f"{g} {by_group.get(g, 0)}" for g in GROUPS))
    print("按来源：" + "，".join(f"{s} {by_source.get(s, 0)}" for s in SOURCES))
    print("按细则：" + "，".join(f"{r} {n}" for r, n in sorted(by_rubric.items())))
    if problems:
        print(f"问题 {len(problems)} 处：")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("问题：无")


def verdict(value):
    v = str(value).strip().lower()
    if v in YES:
        return True
    if v in NO:
        return False
    return None


def judge(cases, results_path):
    """返回 (每条用例是否通过, 每条用例每条细则是否通过, 缺失说明)。"""
    runs = collections.defaultdict(list)
    for r in load(results_path):
        runs[r.get("id")].append(r.get("verdicts") or {})
    case_pass, rubric_pass, missing = {}, {}, []
    for c in cases:
        cid = c["id"]
        if cid not in runs:
            missing.append(f"{cid}：没有结果")
            continue
        per_rubric = {}
        for rb in c["rubrics"]:
            votes = [verdict(v[rb]) for v in runs[cid] if rb in v]
            votes = [x for x in votes if x is not None]
            if not votes:
                missing.append(f"{cid}：细则 {rb} 没有判定")
                continue
            if rb.upper().startswith("H"):
                per_rubric[rb] = all(votes)
            else:
                per_rubric[rb] = sum(votes) * 2 > len(votes)
        if len(per_rubric) == len(c["rubrics"]):
            case_pass[cid] = all(per_rubric.values())
        rubric_pass[cid] = per_rubric
    return case_pass, rubric_pass, missing


def rate(passed, total):
    return f"{passed}/{total}（{passed / total:.0%}）" if total else "0/0"


def report(name, cases, case_pass, rubric_pass, missing):
    print(f"== {name}")
    print(f"有完整判定的用例：{len(case_pass)}/{len(cases)}")
    if missing:
        print(f"缺失 {len(missing)} 处：")
        for m in missing:
            print("  - " + m)
    for g in GROUPS + ["全部"]:
        ids = [c["id"] for c in cases if (g == "全部" or c["group"] == g) and c["id"] in case_pass]
        print(f"{g}组通过率：{rate(sum(case_pass[i] for i in ids), len(ids))}")
    by_rubric = collections.defaultdict(lambda: [0, 0])
    for cid, per in rubric_pass.items():
        for rb, ok in per.items():
            by_rubric[rb][1] += 1
            by_rubric[rb][0] += ok
    for rb in sorted(by_rubric):
        print(f"细则 {rb} 通过率：{rate(*by_rubric[rb])}")
    hard = sorted(
        f"{cid}（{rb}）" for cid, per in rubric_pass.items() for rb, ok in per.items()
        if rb.upper().startswith("H") and not ok
    )
    print("硬约束不通过：" + ("、".join(hard) if hard else "无"))


def failed_rubrics(rubric_pass, cid):
    return "、".join(rb for rb, ok in sorted(rubric_pass.get(cid, {}).items()) if not ok)


def exact_p(b, c):
    """精确二项检验，双侧：两版没有差别时，出现这么悬殊的 b 和 c 的概率。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cmd_summary(cases_path, old_path, new_path=None):
    cases, problems = load_cases(cases_path)
    if problems:
        sys.exit("评测集有问题，先运行 check：" + "；".join(problems))
    old = judge(cases, old_path)
    report(f"旧版 {old_path}" if new_path else f"结果 {old_path}", cases, *old)
    if not new_path:
        return
    new = judge(cases, new_path)
    report(f"新版 {new_path}", cases, *new)
    both = [c["id"] for c in cases if c["id"] in old[0] and c["id"] in new[0]]
    b = [i for i in both if old[0][i] and not new[0][i]]
    c = [i for i in both if not old[0][i] and new[0][i]]
    print("== 配对比较")
    print(f"两版都有完整判定的用例：{len(both)}")
    print(f"旧过新不过 b = {len(b)}：" + ("、".join(f"{i}（{failed_rubrics(new[1], i)}）" for i in b) or "无"))
    print(f"旧不过新过 c = {len(c)}：" + ("、".join(c) or "无"))
    if len(b) + len(c) < 6:
        print("显著性：结果不同的用例不到 6 条，不做显著性判断")
    else:
        p = exact_p(len(b), len(c))
        word = "差异不像是偶然" if p < 0.05 else "这批用例分不出两版高低"
        print(f"显著性：精确二项检验 p = {p:.3f}，{word}")


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "check":
        cmd_check(args[1])
    elif len(args) in (3, 4) and args[0] == "summary":
        cmd_summary(*args[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
