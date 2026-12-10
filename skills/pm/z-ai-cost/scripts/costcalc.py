#!/usr/bin/env python3
"""AI 功能成本测算：估 token、校验参数文件、算单次成本与分位数毛利。只用标准库。

用法：
  costcalc.py tokens <文件> [<文件> ...]     粗估文件的 token 数
  costcalc.py check <参数文件.json>          校验参数文件，统计各来源的数
  costcalc.py run <参数文件.json>            算单次成本、分位数毛利和各情景
  costcalc.py overall <月总成本> <付费用户数> <每人月费> [<渠道费率>]
                                             只有账单总额时，算整体毛利率
"""
import copy
import json
import sys

SOURCES = ["日志", "账单", "报价", "代码推算", "用户口述", "假设", "待给"]
M = 1_000_000


def die(msg):
    print(f"错误：{msg}")
    sys.exit(1)


# ---------- tokens ----------

def cmd_tokens(paths):
    for path in paths:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError as e:
            die(f"读不了 {path}：{e}")
        cjk = sum(1 for ch in text if "⺀" <= ch <= "鿿" or "豈" <= ch <= "﫿" or "＀" <= ch <= "￯")
        other = len(text) - cjk
        low = round(cjk * 1.0 + other / 4)
        high = round(cjk * 1.5 + other / 3)
        mid = round((low + high) / 2)
        print(f"{path}：{len(text)} 字符（中日韩 {cjk}，其他 {other}），粗估 {low}–{high} token，取中间值 {mid}")
    print("这是按字符数的粗估，来源记「代码推算」；有日志或接口返回的 usage 时以那个为准。")


# ---------- 读参数 ----------

class Params:
    def __init__(self, raw):
        self.raw = raw
        self.problems = []
        self.counts = {s: 0 for s in SOURCES}
        self.listed = {"假设": [], "待给": []}

    def num(self, node, where, required=True, default=None):
        """取一个带来源的数。node 形如 {"v": 数, "src": "来源"}。"""
        if node is None:
            if required:
                self.problems.append(f"{where}：缺这一项")
            return default
        if not isinstance(node, dict) or "v" not in node or "src" not in node:
            self.problems.append(f"{where}：要写成 {{\"v\": 数, \"src\": \"来源\"}}")
            return default
        src = node["src"]
        if src not in SOURCES:
            self.problems.append(f"{where}：来源「{src}」不在 {'、'.join(SOURCES)} 里")
            return default
        self.counts[src] += 1
        if src in self.listed:
            self.listed[src].append(where)
        v = node["v"]
        if src == "待给":
            if v is not None:
                self.problems.append(f"{where}：来源是「待给」时 v 要写 null")
            return None
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            self.problems.append(f"{where}：v 要是数字")
            return default
        if v < 0:
            self.problems.append(f"{where}：v 不能是负数")
        return v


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


def parse(raw):
    p = Params(raw)
    out = {"currency": raw.get("currency", "元"), "prices": {}, "calls": [], "other": [], "plans": [],
           "task": raw.get("task_name", "任务")}

    prices = raw.get("prices")
    if not isinstance(prices, dict) or not prices:
        p.problems.append("prices：至少要有 1 个模型的单价")
        prices = {}
    for model, pr in prices.items():
        if not isinstance(pr, dict):
            p.problems.append(f"prices.{model}：要是一个对象")
            continue
        out["prices"][model] = {
            "input": p.num(pr.get("input"), f"prices.{model}.input"),
            "output": p.num(pr.get("output"), f"prices.{model}.output"),
            "cache_read": p.num(pr.get("cache_read"), f"prices.{model}.cache_read", required=False),
            "cache_write": p.num(pr.get("cache_write"), f"prices.{model}.cache_write", required=False),
        }

    calls = raw.get("calls")
    if not isinstance(calls, list) or not calls:
        p.problems.append("calls：至少要有 1 次模型调用")
        calls = []
    for i, c in enumerate(calls):
        name = c.get("name", f"调用{i + 1}") if isinstance(c, dict) else f"调用{i + 1}"
        w = f"calls[{name}]"
        if not isinstance(c, dict):
            p.problems.append(f"{w}：要是一个对象")
            continue
        model = c.get("model")
        if model not in prices:
            p.problems.append(f"{w}.model：「{model}」在 prices 里没有")
        history = c.get("history", "none")
        if history not in ("full", "none"):
            p.problems.append(f"{w}.history：只能是 full 或 none")
        out["calls"].append({
            "name": name, "model": model, "history": history, "cache": bool(c.get("cache", False)),
            "system": p.num(c.get("system_tokens"), f"{w}.system_tokens"),
            "input": p.num(c.get("input_tokens"), f"{w}.input_tokens"),
            "output": p.num(c.get("output_tokens"), f"{w}.output_tokens"),
            "thinking": p.num(c.get("thinking_tokens"), f"{w}.thinking_tokens", required=False, default=0),
            "turns": p.num(c.get("turns"), f"{w}.turns"),
            "per_task": p.num(c.get("per_task"), f"{w}.per_task"),
            "retry": p.num(c.get("retry_rate"), f"{w}.retry_rate"),
        })

    for i, o in enumerate(raw.get("other_costs") or []):
        name = o.get("name", f"其他{i + 1}") if isinstance(o, dict) else f"其他{i + 1}"
        if not isinstance(o, dict):
            p.problems.append(f"other_costs[{name}]：要是一个对象")
            continue
        out["other"].append({"name": name, "per_task": p.num(o.get("per_task"), f"other_costs[{name}].per_task")})

    plans = raw.get("plans")
    if not isinstance(plans, list) or not plans:
        p.problems.append("plans：至少要有 1 个套餐（免费用户也算一个，价格写 0）")
        plans = []
    for i, pl in enumerate(plans):
        name = pl.get("name", f"套餐{i + 1}") if isinstance(pl, dict) else f"套餐{i + 1}"
        w = f"plans[{name}]"
        if not isinstance(pl, dict):
            p.problems.append(f"{w}：要是一个对象")
            continue
        usage = pl.get("usage")
        if not isinstance(usage, dict) or not usage:
            p.problems.append(f"{w}.usage：要写每个分位每月多少次任务，例如 P50、均值、P90、P99")
            usage = {}
        if usage and "均值" not in usage:
            p.problems.append(f"{w}.usage：要有「均值」这一档，整体毛利率靠它算")
        cap = pl.get("cap")
        over = pl.get("over", "stop")
        if cap is not None and over not in ("stop", "charge") and over not in prices:
            p.problems.append(f"{w}.over：只能是 stop、charge，或 prices 里的一个模型名")
        out["plans"].append({
            "name": name,
            "price": p.num(pl.get("price_per_month"), f"{w}.price_per_month"),
            "per_task_price": p.num(pl.get("price_per_task"), f"{w}.price_per_task", required=False, default=0),
            "fee": p.num(pl.get("payment_fee_rate"), f"{w}.payment_fee_rate", required=False, default=0),
            "users": p.num(pl.get("users"), f"{w}.users", required=False),
            "usage": {q: p.num(v, f"{w}.usage.{q}") for q, v in usage.items()},
            "cap": p.num(cap, f"{w}.cap", required=False) if cap is not None else None,
            "over": over,
            "over_price": p.num(pl.get("over_price_per_task"), f"{w}.over_price_per_task", required=False, default=0),
        })

    target = raw.get("target_margin_rate")
    out["target"] = p.num(target, "target_margin_rate", required=False) if target is not None else None

    scenarios = raw.get("scenarios") or []
    if not isinstance(scenarios, list):
        p.problems.append("scenarios：要是一个列表")
        scenarios = []
    allowed = {"name", "price_mult", "usage_mult", "swap", "cache", "history", "input_mult", "output_mult",
               "system_mult", "turns_mult", "retry_rate", "plan"}
    for i, s in enumerate(scenarios):
        if not isinstance(s, dict) or "name" not in s:
            p.problems.append(f"scenarios[{i}]：要是带 name 的对象")
            continue
        extra = set(s) - allowed
        if extra:
            p.problems.append(f"scenarios[{s['name']}]：不认识的键 {'、'.join(sorted(extra))}")
        for old, new in (s.get("swap") or {}).items():
            if old not in prices or new not in prices:
                p.problems.append(f"scenarios[{s['name']}].swap：{old} → {new} 里有 prices 没有的模型")
    out["scenarios"] = [s for s in scenarios if isinstance(s, dict) and "name" in s]
    return p, out


def print_sources(p):
    total = sum(p.counts.values())
    parts = "，".join(f"{s} {n}" for s, n in p.counts.items() if n)
    print(f"带来源的数：{total} 个（{parts}）")
    for kind in ("假设", "待给"):
        if p.listed[kind]:
            print(f"{kind}（{len(p.listed[kind])} 个）：" + "；".join(p.listed[kind]))


def cmd_check(path):
    p, _ = parse(load(path))
    print(f"== 校验 {path}")
    print_sources(p)
    print("问题：" + ("无" if not p.problems else ""))
    for x in p.problems:
        print(f"- {x}")
    if p.listed["待给"]:
        print("还有「待给」的数，run 算不了；先向用户要齐。")
    sys.exit(1 if p.problems else 0)


# ---------- 计算 ----------

def call_cost(c, prices):
    """一次任务里，这一种调用的 token 和成本（含重试）。"""
    pr = prices[c["model"]]
    use_cache = c["cache"] and pr["cache_read"] is not None
    write_price = pr["cache_write"] if pr["cache_write"] is not None else pr["input"]
    tok = {"输入": 0.0, "缓存读取": 0.0, "缓存写入": 0.0, "输出": 0.0}
    turns = max(1, int(round(c["turns"])))
    step = c["input"] + c["output"]
    for k in range(1, turns + 1):
        hist = (k - 1) * step if c["history"] == "full" else 0
        if use_cache:
            if k == 1:
                tok["缓存写入"] += c["system"]
            else:
                older = (k - 2) * step if c["history"] == "full" else 0
                tok["缓存读取"] += c["system"] + older
                tok["缓存写入"] += hist - older
            tok["输入"] += c["input"]
        else:
            tok["输入"] += c["system"] + hist + c["input"]
        tok["输出"] += c["output"] + (c["thinking"] or 0)
    mult = c["per_task"] * (1 + c["retry"])
    tok = {k: v * mult for k, v in tok.items()}
    cost = {
        "输入": tok["输入"] * pr["input"] / M,
        "缓存读取": tok["缓存读取"] * (pr["cache_read"] or 0) / M,
        "缓存写入": tok["缓存写入"] * write_price / M,
        "输出": tok["输出"] * pr["output"] / M,
    }
    return tok, cost


def task_cost(d, swap=None):
    calls = d["calls"]
    if swap:
        calls = [dict(c, model=swap.get(c["model"], c["model"])) for c in calls]
    rows, total = [], 0.0
    for c in calls:
        tok, cost = call_cost(c, d["prices"])
        s = sum(cost.values())
        rows.append((c["name"], c["model"], tok, cost, s))
        total += s
    other = sum(o["per_task"] for o in d["other"])
    return rows, other, total + other


def fmt(x, digits=4):
    if abs(x) >= 100:
        return f"{x:,.0f}"
    if abs(x) >= 1:
        return f"{x:,.2f}"
    return f"{x:.{digits}f}"


def pct(a, b):
    return "—" if not b else f"{100 * a / b:.0f}%"


def plan_rows(d, unit):
    """每个套餐、每个分位的月成本和毛利。"""
    out = []
    for pl in d["plans"]:
        over_unit = None
        if pl["cap"] is not None and pl["over"] not in ("stop", "charge"):
            first_model = {c["model"] for c in d["calls"]}
            _, _, over_unit = task_cost(d, {m: pl["over"] for m in first_model})
        rows = []
        for q, u in pl["usage"].items():
            inside, excess = u, 0.0
            if pl["cap"] is not None and u > pl["cap"]:
                inside, excess = pl["cap"], u - pl["cap"]
            cost = inside * unit
            revenue_tasks = inside
            extra_rev = 0.0
            if excess:
                if pl["over"] == "charge":
                    cost += excess * unit
                    extra_rev = excess * pl["over_price"]
                    revenue_tasks = u
                elif pl["over"] != "stop":
                    cost += excess * over_unit
                    revenue_tasks = u
            revenue = (pl["price"] + revenue_tasks * pl["per_task_price"] + extra_rev) * (1 - pl["fee"])
            rows.append((q, u, cost, revenue, revenue - cost))
        out.append((pl, rows))
    return out


def print_unit(d, title):
    rows, other, total = task_cost(d)
    cur = d["currency"]
    print(f"-- 单次{d['task']}成本（{title}）")
    for name, model, tok, cost, s in rows:
        toks = "，".join(f"{k} {v:,.0f}" for k, v in tok.items() if v)
        print(f"{name}（{model}）：{fmt(s)} {cur}，占 {pct(s, total)}｜token：{toks}")
    for o in d["other"]:
        print(f"{o['name']}：{fmt(o['per_task'])} {cur}，占 {pct(o['per_task'], total)}")
    comp = {}
    for _, _, _, cost, _ in rows:
        for k, v in cost.items():
            comp[k] = comp.get(k, 0) + v
    parts = "，".join(f"{k} {pct(v, total)}" for k, v in comp.items() if v)
    print(f"单次{d['task']}合计：{fmt(total)} {cur}（按计费项：{parts}" + (f"，其他 {pct(other, total)}" if other else "") + "）")
    return total


def print_margin(d, unit):
    cur = d["currency"]
    overall_rev = overall_cost = 0.0
    have_users = all(pl["users"] is not None for pl in d["plans"])
    mean_rates = []
    for pl, rows in plan_rows(d, unit):
        cap = "" if pl["cap"] is None else f"，额度 {pl['cap']:g} 次/月，超出后 {pl['over']}"
        print(f"-- 套餐「{pl['name']}」分位数毛利（月费 {fmt(pl['price'])} {cur}{cap}）")
        for q, u, cost, rev, margin in rows:
            state = "亏" if margin < 0 else "赚"
            print(f"{q}：{u:g} 次/月，成本 {fmt(cost)}，收入 {fmt(rev)}，毛利 {fmt(margin)}（{state}），毛利率 {pct(margin, rev)}")
            if q == "均值":
                mean_rates.append((pl, cost, rev))
        net = pl["price"] * (1 - pl["fee"])
        per = unit - pl["per_task_price"] * (1 - pl["fee"])
        if pl["cap"] is None and per > 0 and net > 0:
            print(f"盈亏平衡：每月 {net / per:,.0f} 次，用量超过它的用户是亏的")
    for pl, cost, rev in mean_rates:
        n = pl["users"] if have_users else 1
        overall_rev += rev * n
        overall_cost += cost * n
    rate = None if not overall_rev else (overall_rev - overall_cost) / overall_rev
    scope = "按各套餐人数加权" if have_users else ("按均值档" if len(d["plans"]) == 1 else "各套餐均值档等权相加，没给人数")
    print(f"整体毛利率：{'—' if rate is None else f'{100 * rate:.0f}%'}（{scope}）")
    if d["target"] is not None and rate is not None:
        print(f"对照目标 {100 * d['target']:.0f}%：{'达标' if rate >= d['target'] else '不达标'}")
    worst = None
    for pl, rows in plan_rows(d, unit):
        for q, u, cost, rev, margin in rows:
            if worst is None or margin < worst[2]:
                worst = (pl["name"], q, margin)
    if worst:
        print(f"毛利最低的一档：{worst[0]} {worst[1]}，毛利 {fmt(worst[2])} {cur}")
    if any(pl["cap"] is not None for pl in d["plans"]):
        print("注意：额度只影响超过额度的分位；整体毛利率按均值档算，均值没超额度时它不变，额度的效果看上面各分位。")
    return rate, worst


def apply_scenario(base, s):
    d = copy.deepcopy(base)
    pm = s.get("price_mult")
    if pm is not None:
        for pr in d["prices"].values():
            for k in pr:
                if pr[k] is not None:
                    pr[k] *= pm
    for c in d["calls"]:
        if s.get("swap"):
            c["model"] = s["swap"].get(c["model"], c["model"])
        if "cache" in s:
            c["cache"] = bool(s["cache"])
        if "history" in s:
            c["history"] = s["history"]
        if "retry_rate" in s:
            c["retry"] = s["retry_rate"]
        for key, field in (("input_mult", "input"), ("output_mult", "output"), ("system_mult", "system"), ("turns_mult", "turns")):
            if s.get(key) is not None:
                c[field] *= s[key]
    um = s.get("usage_mult")
    for pl in d["plans"]:
        if um is not None:
            pl["usage"] = {q: u * um for q, u in pl["usage"].items()}
        ov = s.get("plan") or {}
        if "price_per_month" in ov:
            pl["price"] = ov["price_per_month"]
        if "cap" in ov:
            pl["cap"] = ov["cap"]
        if "over" in ov:
            pl["over"] = ov["over"]
        if "over_price_per_task" in ov:
            pl["over_price"] = ov["over_price_per_task"]
    return d


def cmd_run(path):
    p, d = parse(load(path))
    print(f"== 测算 {path}")
    print_sources(p)
    if p.problems:
        print("参数文件有问题，先跑 check 改好：")
        for x in p.problems:
            print(f"- {x}")
        sys.exit(1)
    if p.listed["待给"]:
        print("还有「待给」的数，算不了。")
        sys.exit(1)
    n = p.counts["假设"] + p.counts["代码推算"]
    print(f"下面的结果里有 {p.counts['假设']} 个假设值、{p.counts['代码推算']} 个代码推算值" + ("，只作参考。" if n else "。"))
    print("== 基准")
    unit = print_unit(d, "基准")
    base_rate, base_worst = print_margin(d, unit)
    summary = [("基准", unit, base_rate, base_worst)]
    for s in d["scenarios"]:
        print(f"== 情景：{s['name']}")
        try:
            sd = apply_scenario(d, s)
            u = print_unit(sd, s["name"])
            r, w = print_margin(sd, u)
        except (KeyError, TypeError) as e:
            die(f"情景「{s['name']}」算不了：{e}")
        summary.append((s["name"], u, r, w))
    if len(summary) > 1:
        print("== 情景对比")
        for name, u, r, w in summary:
            rs = "—" if r is None else f"{100 * r:.0f}%"
            mark = ""
            if d["target"] is not None and r is not None:
                mark = "，达标" if r >= d["target"] else "，不达标"
            ws = "" if not w else f"；毛利最低的一档 {w[1]} {fmt(w[2])}"
            print(f"{name}：单次成本 {fmt(u)} {d['currency']}，整体毛利率 {rs}{mark}{ws}")


def cmd_overall(args):
    try:
        cost, users, price = float(args[0]), float(args[1]), float(args[2])
        fee = float(args[3]) if len(args) > 3 else 0.0
    except ValueError:
        die("overall 后面要跟数字：月总成本 付费用户数 每人月费 [渠道费率]")
    revenue = users * price * (1 - fee)
    if revenue <= 0:
        die("收入是 0，算不了毛利率")
    margin = revenue - cost
    print(f"== 整体（只凭账单总额）")
    print(f"月收入：{users:g} × {fmt(price)} × (1 − {fee:g}) = {fmt(revenue)}")
    print(f"月总成本：{fmt(cost)}，平均每个用户 {fmt(cost / users)}")
    print(f"整体毛利：{fmt(margin)}，整体毛利率 {100 * margin / revenue:.0f}%")
    print("只有总额，看不出是哪类用户在亏，也看不出钱花在哪一步；要用量的分位数和一次任务的调用清单才能往下拆。")


def main():
    a = sys.argv[1:]
    if len(a) in (4, 5) and a[0] == "overall":
        cmd_overall(a[1:])
    elif len(a) >= 2 and a[0] == "tokens":
        cmd_tokens(a[1:])
    elif len(a) == 2 and a[0] == "check":
        cmd_check(a[1])
    elif len(a) == 2 and a[0] == "run":
        cmd_run(a[1])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
