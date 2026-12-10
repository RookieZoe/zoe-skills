#!/usr/bin/env python3
"""市场规模测算：校验参数文件，按自下而上和自上而下两种算法算三层市场，交叉验证并做敏感性分析。只用标准库。

用法：
  marketcalc.py check <参数文件.json>     校验参数文件，统计各来源的因子数
  marketcalc.py run <参数文件.json>       算三层市场、两种算法的倍数、三档区间和最敏感的假设
"""
import json
import sys

SOURCES = ["统计", "自有", "报告", "访谈", "用户口述", "假设", "待查"]
BASES = ["收入", "交易额", "用户数"]
LEVELS = ["总体市场", "可服务市场", "可获得市场"]


def die(msg):
    print(f"错误：{msg}")
    sys.exit(1)


def load(path):
    try:
        raw = json.load(open(path, encoding="utf-8"))
    except OSError as e:
        die(f"读不了 {path}：{e}")
    except json.JSONDecodeError as e:
        die(f"{path} 不是合法的 JSON：{e}")
    if not isinstance(raw, dict):
        die("参数文件最外层要是一个对象")
    return raw


def isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class P:
    def __init__(self):
        self.problems = []
        self.counts = {s: 0 for s in SOURCES}
        self.listed = {"假设": [], "待查": []}
        self.factors = []  # (路径名, dict) 供敏感性分析

    def factor(self, node, where, share=False):
        """因子：{"mid": 数, "low": 数, "high": 数, "src": 来源, "ref": 出处}。返回 dict 或 None。"""
        if not isinstance(node, dict) or "src" not in node:
            self.problems.append(f"{where}：要写成 {{\"mid\": 数, \"src\": \"来源\", \"ref\": \"出处\"}}")
            return None
        src = node["src"]
        if src not in SOURCES:
            self.problems.append(f"{where}.src：只能是 {'、'.join(SOURCES)}")
            return None
        self.counts[src] += 1
        if src in self.listed:
            self.listed[src].append(where)
        if src == "待查":
            if node.get("mid") is not None:
                self.problems.append(f"{where}：来源是「待查」时 mid 要写 null")
            return None
        mid = node.get("mid")
        if not isnum(mid) or mid < 0:
            self.problems.append(f"{where}.mid：要是不小于 0 的数")
            return None
        ref = node.get("ref")
        if not isinstance(ref, str) or len(ref.strip()) < 4:
            self.problems.append(f"{where}.ref：要写出处（统计或报告的名称和年份、网址、用户的原话；假设写依据）")
        low, high = node.get("low", mid), node.get("high", mid)
        if not isnum(low) or not isnum(high):
            self.problems.append(f"{where}：low 和 high 要是数字，或不写")
            low, high = mid, mid
        if not low <= mid <= high:
            self.problems.append(f"{where}：要满足 low ≤ mid ≤ high")
        if share and high > 1:
            self.problems.append(f"{where}：这是比例，要在 0 和 1 之间，30% 写 0.3")
        f = {"name": where, "low": low, "mid": mid, "high": high, "src": src}
        self.factors.append(f)
        return f


def parse(raw):
    p = P()
    d = {"unit": raw.get("unit", ""), "basis": raw.get("basis"), "title": raw.get("title")}
    if not isinstance(d["title"], str) or not d["title"].strip():
        p.problems.append("title：测算题目，一句话")
    if d["basis"] not in BASES:
        p.problems.append(f"basis：口径，只能是 {'、'.join(BASES)}")
    if not isinstance(d["unit"], str) or not d["unit"].strip():
        p.problems.append("unit：结果的单位，例如「亿元/年」「万户」")
    scale = raw.get("unit_scale", 1)
    if not isnum(scale) or scale <= 0:
        p.problems.append("unit_scale：把因子相乘的结果换成 unit 要除以多少，例如因子是「户」和「元」、unit 是「亿元/年」时写 100000000")
        scale = 1
    d["scale"] = scale

    bu = raw.get("bottom_up")
    segs = bu.get("segments") if isinstance(bu, dict) else None
    d["segments"] = []
    if not isinstance(segs, list) or not segs:
        p.problems.append("bottom_up.segments：自下而上至少要有 1 个客群")
        segs = []
    for i, s in enumerate(segs):
        name = s.get("name", f"客群{i + 1}") if isinstance(s, dict) else f"客群{i + 1}"
        if not isinstance(s, dict):
            p.problems.append(f"bottom_up.segments[{name}]：要是一个对象")
            continue
        w = f"自下而上·{name}"
        d["segments"].append({
            "name": name,
            "customers": p.factor(s.get("customers"), f"{w}·客户数"),
            "revenue": p.factor(s.get("revenue_per_customer"), f"{w}·单客年收入"),
            "serviceable": p.factor(s.get("serviceable_share"), f"{w}·可服务比例", share=True),
            "obtainable": p.factor(s.get("obtainable_share"), f"{w}·可获得比例", share=True),
            "penetration": (p.factor(s.get("category_penetration"), f"{w}·品类渗透率", share=True)
                            if s.get("category_penetration") is not None else None),
        })

    td = raw.get("top_down")
    d["td"] = None
    if td is not None:
        if not isinstance(td, dict):
            p.problems.append("top_down：要是一个对象，或不写")
        else:
            start = p.factor(td.get("start"), "自上而下·行业总量")
            steps = []
            seen = []
            for i, st in enumerate(td.get("steps") or []):
                name = st.get("name", f"第{i + 1}步") if isinstance(st, dict) else f"第{i + 1}步"
                if not isinstance(st, dict):
                    p.problems.append(f"top_down.steps[{name}]：要是一个对象")
                    continue
                to = st.get("reaches")
                if to is not None and to not in LEVELS:
                    p.problems.append(f"top_down.steps[{name}].reaches：只能是 {'、'.join(LEVELS)}，或不写")
                if to:
                    seen.append(to)
                steps.append({"name": name, "f": p.factor(st.get("share"), f"自上而下·{name}", share=True), "reaches": to})
            if seen != [l for l in LEVELS if l in seen]:
                p.problems.append("top_down.steps：reaches 要按 总体市场 → 可服务市场 → 可获得市场 的顺序出现")
            if "可获得市场" not in seen:
                p.problems.append("top_down.steps：最后要有一步的 reaches 是「可获得市场」")
            d["td"] = {"start": start, "steps": steps, "start_is": td.get("start_is", "行业总量")}

    d["benchmarks"] = []
    for i, b in enumerate(raw.get("benchmarks") or []):
        name = b.get("name", f"对照{i + 1}") if isinstance(b, dict) else f"对照{i + 1}"
        if not isinstance(b, dict):
            p.problems.append(f"benchmarks[{name}]：要是一个对象")
            continue
        d["benchmarks"].append({"name": name, "f": p.factor(b.get("value"), f"对照·{name}")})
    return p, d


def print_sources(p):
    total = sum(p.counts.values())
    parts = "，".join(f"{s} {n}" for s, n in p.counts.items() if n)
    print(f"带来源的因子：{total} 个（{parts}）")
    for kind in ("假设", "待查"):
        if p.listed[kind]:
            print(f"{kind}（{len(p.listed[kind])} 个）：" + "；".join(p.listed[kind]))


def cmd_check(path):
    p, d = parse(load(path))
    print(f"== 校验 {path}")
    print_sources(p)
    print("问题：" + ("无" if not p.problems else ""))
    for x in p.problems:
        print(f"- {x}")
    if not p.problems:
        if d["td"] is None:
            print("没有自上而下：只有一种算法，做不了交叉验证。")
        pend = p.listed["待查"]
        if any(n.startswith("自下而上") for n in pend):
            print("自下而上还有「待查」的因子，run 算不了；先查到或向用户要。")
        elif pend:
            print("自上而下或对照还有「待查」的因子：run 只算自下而上，不做交叉验证。")
    sys.exit(1 if p.problems else 0)


# ---------- 计算 ----------

def val(f, pick, override=None):
    if override and f["name"] in override:
        return override[f["name"]]
    return f[pick]


def bottom_up(d, pick="mid", override=None):
    tam = sam = som = 0.0
    rows = []
    for s in d["segments"]:
        t = val(s["customers"], pick, override) * val(s["revenue"], pick, override)
        a = t * val(s["serviceable"], pick, override)
        o = a * val(s["obtainable"], pick, override)
        if s["penetration"]:
            o *= val(s["penetration"], pick, override)
        rows.append((s["name"], t, a, o))
        tam, sam, som = tam + t, sam + a, som + o
    sc = d["scale"]
    return [tam / sc, sam / sc, som / sc], [(n, t / sc, a / sc, o / sc) for n, t, a, o in rows]


def top_down(d, pick="mid", override=None):
    td = d["td"]
    cur = val(td["start"], pick, override)
    out = {}
    trail = [(td["start_is"], cur)]
    for st in td["steps"]:
        cur *= val(st["f"], pick, override)
        trail.append((st["name"], cur))
        if st["reaches"]:
            out[st["reaches"]] = cur
    sc = d["scale"]
    return [out.get(l) / sc if out.get(l) is not None else None for l in LEVELS], [(n, v / sc) for n, v in trail]


def fmt(x):
    if x is None:
        return "—"
    if abs(x) >= 100:
        return f"{x:,.0f}"
    if abs(x) >= 1:
        return f"{x:,.2f}"
    return f"{x:.3f}"


def times(a, b):
    if not a or not b:
        return None
    return max(a, b) / min(a, b)


def cmd_run(path):
    p, d = parse(load(path))
    print(f"== 测算 {path}")
    print(f"题目：{(d['title'] or '').strip()}")
    print(f"口径：{d['basis']}；单位：{d['unit']}")
    print_sources(p)
    if p.problems:
        print("参数文件有问题，先跑 check 改好：")
        for x in p.problems:
            print(f"- {x}")
        sys.exit(1)
    pend = p.listed["待查"]
    if any(n.startswith("自下而上") for n in pend):
        print("自下而上还有「待查」的因子，算不了：先查到或向用户要。")
        sys.exit(1)
    td_skipped = any(n.startswith("自上而下") for n in pend)
    if td_skipped:
        d["td"] = None
    u = d["unit"]
    print(f"下面的结果里有 {p.counts['假设']} 个假设" + ("，只作参考。" if p.counts["假设"] else "。"))

    print("== 自下而上（中性）")
    bu, rows = bottom_up(d)
    for n, t, a, o in rows:
        print(f"{n}：总体 {fmt(t)}，可服务 {fmt(a)}，可获得 {fmt(o)}")
    print("合计：" + "，".join(f"{l} {fmt(v)} {u}" for l, v in zip(LEVELS, bu)))

    td = None
    if d["td"]:
        print("== 自上而下（中性）")
        td, trail = top_down(d)
        print(" → ".join(f"{n} {fmt(v)}" for n, v in trail))
        print("合计：" + "，".join(f"{l} {fmt(v)} {u}" for l, v in zip(LEVELS, td)))
        print("== 交叉验证")
        worst = 0
        for l, a, b in zip(LEVELS, bu, td):
            t = times(a, b)
            if t is None:
                print(f"{l}：自上而下没有这一层，比不了")
                continue
            if l == "可获得市场":
                worst = t
            who = "自下而上更大" if a > b else "自上而下更大"
            print(f"{l}：自下而上 {fmt(a)}，自上而下 {fmt(b)}，相差 {t:.1f} 倍（{who}）" + ("" if t <= 3 else " → 超过 3 倍"))
        print("判断看可获得市场这一层。总体和可服务两层，自下而上算的是全部潜在需求，自上而下常是已经发生的销售，差几倍不算矛盾，但要写一句差在哪。")
        if not worst:
            pass
        elif worst <= 3:
            print("可获得市场两种算法在同一个量级（3 倍以内），估算基本站得住。")
        else:
            print("可获得市场相差超过 3 倍：逐项对比口径（交易额还是收入）、客群定义和各层比例，找到差在哪一个因子上。")
    else:
        print("== 交叉验证")
        if td_skipped:
            print("自上而下还有「待查」的因子，这次没有算。")
        print("只有自下而上一种算法，没有做交叉验证；量级对不对还没有第二个数来核。")

    print("== 三档（自下而上）")
    lo, _ = bottom_up(d, "low")
    hi, _ = bottom_up(d, "high")
    for l, a, m, b in zip(LEVELS, lo, bu, hi):
        print(f"{l}：保守 {fmt(a)}，中性 {fmt(m)}，乐观 {fmt(b)} {u}")
    ranged = [f for f in p.factors if f["name"].startswith("自下而上") and f["high"] > f["low"]]
    if not ranged:
        print("没有哪个因子给了 low 和 high，三档是同一个数；至少给渗透率和单客年收入一个范围。")
    else:
        print("== 最敏感的假设（只动这一个因子，其余取中性，看可获得市场怎么变）")
        swings = []
        for f in ranged:
            a = bottom_up(d, "mid", {f["name"]: f["low"]})[0][2]
            b = bottom_up(d, "mid", {f["name"]: f["high"]})[0][2]
            swings.append((b - a, f, a, b))
        swings.sort(key=lambda x: -abs(x[0]))
        for sw, f, a, b in swings[:3]:
            print(f"{f['name']}（{f['src']}，{f['low']:g}–{f['high']:g}）：可获得市场 {fmt(a)} – {fmt(b)} {u}，摆动 {fmt(sw)}")

    if d["benchmarks"]:
        print("== 对照")
        for b in d["benchmarks"]:
            if b["f"] is None:
                continue
            v = b["f"]["mid"] / d["scale"]
            t = bu[2] / v if v else None
            note = ""
            if t is not None and t > 1:
                note = " → 可获得市场比它还大，要解释凭什么"
            print(f"{b['name']}：{fmt(v)} {u}；可获得市场（中性）是它的 {t:.2f} 倍{note}" if t is not None else f"{b['name']}：0")

    if 0 < bu[2] < 0.1:
        print(f"提示：可获得市场不到 0.1 {u}，单位太大；把 unit 换小一级（例如「万元/年」）并改 unit_scale 后重跑。")
    print("== 结论用的数")
    print(f"可获得市场（自下而上）：中性 {fmt(bu[2])} {u}，保守 {fmt(lo[2])}，乐观 {fmt(hi[2])}")
    print(f"总体市场只用来说明空间有多大：{fmt(bu[0])} {u}；定目标用可获得市场。")


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "check":
        cmd_check(a[1])
    elif len(a) == 2 and a[0] == "run":
        cmd_run(a[1])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
