#!/usr/bin/env python3
"""两组 A/B 实验：算样本量，校验数据文件，做可信度检查、显著性检验并对照决策规则。只用标准库。

用法：
  abcalc.py size --baseline 0.10 --mde-rel 0.05 [--daily 8000] [--alpha 0.05] [--power 0.8]
        比例类指标：每组要多少样本、要跑几天。--mde-rel 是相对提升，0.05 表示 5%
  abcalc.py size --mean 42 --sd 30 --mde-rel 0.05 [--daily 8000]
        均值类指标（时长、金额）
  abcalc.py check <数据文件.json>      校验数据文件
  abcalc.py judge <数据文件.json>      可信度检查、检验、护栏、分群，对照决策规则给结论
"""
import json
import math
import sys


def die(msg):
    print(f"错误：{msg}")
    sys.exit(1)


# ---------- 统计函数 ----------

def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def z_of(p):
    """标准正态分位数（Acklam 近似）。"""
    if not 0 < p < 1:
        die("概率要在 0 和 1 之间")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    lo = 0.02425
    if p < lo:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - lo:
        return -z_of(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def chi2_p_df1(x):
    return math.erfc(math.sqrt(x / 2))


def betacf(a, b, x):
    tiny, c, d = 1e-300, 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-12:
            break
    return h


def betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(ln) * betacf(a, b, x) / a
    return 1 - math.exp(ln) * betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return betai(df / 2, 0.5, df / (df + t * t))


def t_crit(df, alpha):
    lo, hi = 0.0, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if t_two_sided_p(mid, df) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------- size ----------

def cmd_size(args):
    opt = {}
    i = 0
    while i < len(args):
        if not args[i].startswith("--") or i + 1 >= len(args):
            die("size 的参数要成对写，例如 --baseline 0.10 --mde-rel 0.05")
        try:
            opt[args[i][2:]] = float(args[i + 1])
        except ValueError:
            die(f"{args[i]} 后面要是数字")
        i += 2
    alpha, power = opt.get("alpha", 0.05), opt.get("power", 0.8)
    if "mde-rel" not in opt:
        die("要给 --mde-rel（相对提升，0.05 表示 5%）。这个数由业务定，脚本不替你取。")
    rel = opt["mde-rel"]
    if rel <= 0:
        die("--mde-rel 要大于 0")
    za, zb = z_of(1 - alpha / 2), z_of(power)
    if "baseline" in opt:
        p1 = opt["baseline"]
        if not 0 < p1 < 1:
            die("--baseline 是比例，要在 0 和 1 之间，10% 写 0.10")
        p2 = p1 * (1 + rel)
        if p2 >= 1:
            die("基线乘上提升之后超过 100% 了")
        delta = p2 - p1
        n = (za + zb) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / delta ** 2
        print(f"指标：比例类，基线 {p1:.2%}，最小可检测提升 相对 {rel:.1%}（{p1:.2%} → {p2:.2%}，绝对 {delta:.2%}）")
    elif "mean" in opt and "sd" in opt:
        delta = opt["mean"] * rel
        n = 2 * (za + zb) ** 2 * opt["sd"] ** 2 / delta ** 2
        print(f"指标：均值类，基线均值 {opt['mean']:g}，标准差 {opt['sd']:g}，最小可检测提升 相对 {rel:.1%}（绝对 {delta:g}）")
    else:
        die("比例类指标给 --baseline；均值类指标给 --mean 和 --sd")
    n = math.ceil(n)
    print(f"显著性水平 {alpha:g}（双侧），功效 {power:.0%}")
    print(f"每组至少 {n:,} 个样本，两组合计 {2 * n:,}")
    if "daily" in opt:
        days = math.ceil(2 * n / opt["daily"])
        print(f"每天进实验 {opt['daily']:,.0f} 个，两组各一半，要 {days} 天")
        if days < 7:
            print("不到 7 天：至少跑满 7 天，覆盖一个完整的周；建议 7 天。")
        elif days % 7:
            print(f"建议取整到整周：{math.ceil(days / 7) * 7} 天。")
        if days > 56:
            print("超过 8 周：流量不够。可以放大最小可检测提升、换更灵敏的指标，或接受只能检测大的改动。")
    else:
        print("没给 --daily，算不了天数。")


# ---------- 数据文件 ----------

TYPES = ["比例", "均值"]
DIRS = ["越高越好", "越低越好"]
TRI = [True, False, "不确定"]


def load(path):
    try:
        raw = json.load(open(path, encoding="utf-8"))
    except OSError as e:
        die(f"读不了 {path}：{e}")
    except json.JSONDecodeError as e:
        die(f"{path} 不是合法的 JSON：{e}")
    if not isinstance(raw, dict):
        die("数据文件最外层要是一个对象")
    return raw


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_arm(arm, typ, where, problems):
    if not isinstance(arm, dict):
        problems.append(f"{where}：要是一个对象")
        return
    if not num(arm.get("n")) or arm["n"] <= 0:
        problems.append(f"{where}.n：这一组的人数，要是正数")
        return
    if typ == "比例":
        if not num(arm.get("x")) or arm["x"] < 0:
            problems.append(f"{where}.x：发生了这件事的人数，要是不小于 0 的数")
        elif arm["x"] > arm["n"]:
            problems.append(f"{where}：x 比 n 还大")
    else:
        if not num(arm.get("mean")):
            problems.append(f"{where}.mean：均值，要是数字")
        if not num(arm.get("sd")) or arm.get("sd", 0) <= 0:
            problems.append(f"{where}.sd：标准差，要是正数；没有标准差就算不了均值类指标的显著性")


def check_metric(m, where, problems, primary=False):
    if not isinstance(m, dict):
        problems.append(f"{where}：要是一个对象")
        return
    if not isinstance(m.get("name"), str) or not m["name"].strip():
        problems.append(f"{where}.name：指标名")
    typ = m.get("type")
    if typ not in TYPES:
        problems.append(f"{where}.type：只能是 {'、'.join(TYPES)}")
        return
    if m.get("direction") not in DIRS:
        problems.append(f"{where}.direction：只能是 {'、'.join(DIRS)}")
    check_arm(m.get("control"), typ, f"{where}.control", problems)
    check_arm(m.get("treatment"), typ, f"{where}.treatment", problems)
    if primary:
        mde = m.get("mde_rel")
        if mde is not None and (not num(mde) or mde <= 0):
            problems.append(f"{where}.mde_rel：相对提升，0.05 表示 5%；还没定就写 null")


def parse(raw):
    problems = []
    plan = raw.get("plan")
    if not isinstance(plan, dict):
        problems.append("plan：要是一个对象")
        plan = {}
    if plan.get("registered") not in ("事前", "事后"):
        problems.append("plan.registered：只能是 事前 或 事后（规则是实验开始前写的，还是看到结果后补的）")
    ratio = plan.get("ratio", [50, 50])
    if not (isinstance(ratio, list) and len(ratio) == 2 and all(num(r) and r > 0 for r in ratio)):
        problems.append("plan.ratio：设计的分流比例，例如 [50, 50]")
    if plan.get("days") is not None and (not num(plan["days"]) or plan["days"] <= 0):
        problems.append("plan.days：计划跑几天；没有计划就写 null")
    for k, d in (("alpha", 0.05), ("power", 0.8)):
        v = plan.get(k, d)
        if not num(v) or not 0 < v < 1:
            problems.append(f"plan.{k}：要在 0 和 1 之间")
    asg = raw.get("assignment")
    if not isinstance(asg, dict) or not all(num(asg.get(k)) and asg.get(k) > 0 for k in ("control", "treatment")):
        problems.append("assignment：两组实际分到的人数，写 control 和 treatment")
    run = raw.get("run")
    if not isinstance(run, dict):
        problems.append("run：要是一个对象")
        run = {}
    if not num(run.get("days_run")) or run.get("days_run", 0) <= 0:
        problems.append("run.days_run：实际跑了几天")
    for k in ("stopped_early", "peeked", "changed_midway"):
        if run.get(k) not in TRI:
            problems.append(f"run.{k}：只能是 true、false 或 \"不确定\"")
    check_metric(raw.get("primary"), "primary", problems, primary=True)
    guards = raw.get("guardrails", [])
    if not isinstance(guards, list):
        problems.append("guardrails：要是一个列表，没有就写 []")
        guards = []
    for i, g in enumerate(guards):
        check_metric(g, f"guardrails[{i}]", problems)
    segs = raw.get("segments", [])
    if not isinstance(segs, list):
        problems.append("segments：要是一个列表，没有就写 []")
        segs = []
    ptype = (raw.get("primary") or {}).get("type")
    for i, s in enumerate(segs):
        if not isinstance(s, dict) or not isinstance(s.get("name"), str):
            problems.append(f"segments[{i}]：要是带 name 的对象")
            continue
        if ptype in TYPES:
            check_arm(s.get("control"), ptype, f"segments[{s['name']}].control", problems)
            check_arm(s.get("treatment"), ptype, f"segments[{s['name']}].treatment", problems)
    return problems


def cmd_check(path):
    raw = load(path)
    problems = parse(raw)
    print(f"== 校验 {path}")
    if not problems:
        p = raw["primary"]
        print(f"核心指标：{p['name']}（{p['type']}，{p['direction']}）；护栏指标 {len(raw.get('guardrails', []))} 个；分群 {len(raw.get('segments', []))} 个")
        print(f"决策规则：{raw['plan']['registered']}写定；最小可检测提升：" + ("待定" if p.get("mde_rel") is None else f"相对 {p['mde_rel']:.1%}"))
    print("问题：" + ("无" if not problems else ""))
    for x in problems:
        print(f"- {x}")
    sys.exit(1 if problems else 0)


# ---------- 检验 ----------

def compare(typ, c, t, alpha):
    """返回 dict：两组的值、绝对差、相对差、置信区间、p。"""
    if typ == "比例":
        pc, pt = c["x"] / c["n"], t["x"] / t["n"]
        pool = (c["x"] + t["x"]) / (c["n"] + t["n"])
        se0 = math.sqrt(pool * (1 - pool) * (1 / c["n"] + 1 / t["n"]))
        se = math.sqrt(pc * (1 - pc) / c["n"] + pt * (1 - pt) / t["n"])
        diff = pt - pc
        z = diff / se0 if se0 else 0.0
        p = 2 * (1 - phi(abs(z)))
        crit = z_of(1 - alpha / 2)
        vc, vt, method = pc, pt, "两比例 Z 检验"
    else:
        vc, vt = c["mean"], t["mean"]
        a, b = c["sd"] ** 2 / c["n"], t["sd"] ** 2 / t["n"]
        se = math.sqrt(a + b)
        diff = vt - vc
        df = (a + b) ** 2 / (a ** 2 / (c["n"] - 1) + b ** 2 / (t["n"] - 1))
        tstat = diff / se if se else 0.0
        p = t_two_sided_p(tstat, df)
        crit = t_crit(df, alpha)
        method = "Welch t 检验"
    lo, hi = diff - crit * se, diff + crit * se
    rel = diff / vc if vc else float("nan")
    return {"vc": vc, "vt": vt, "diff": diff, "rel": rel, "lo": lo, "hi": hi, "p": p, "se": se,
            "rel_lo": lo / vc if vc else float("nan"), "rel_hi": hi / vc if vc else float("nan"), "method": method}


def fmt_val(typ, v):
    return f"{v:.2%}" if typ == "比例" else f"{v:,.4g}"


def fmt_diff(typ, v):
    return f"{v:+.2%}" if typ == "比例" else f"{v:+,.4g}"


def fmt_p(p):
    return "p < 0.0001" if p < 0.0001 else f"p = {p:.4f}"


def power_for(typ, c, t, mde_rel, alpha):
    """按实际样本量，检测到「相对 mde_rel」这么大的提升的把握。"""
    za = z_of(1 - alpha / 2)
    if typ == "比例":
        p1 = c["x"] / c["n"]
        p2 = min(max(p1 * (1 + mde_rel), 1e-9), 1 - 1e-9)
        se = math.sqrt(p1 * (1 - p1) / c["n"] + p2 * (1 - p2) / t["n"])
        delta = abs(p2 - p1)
    else:
        se = math.sqrt(c["sd"] ** 2 / c["n"] + t["sd"] ** 2 / t["n"])
        delta = abs(c["mean"] * mde_rel)
    return phi(delta / se - za) if se else 0.0


def cmd_judge(path):
    raw = load(path)
    problems = parse(raw)
    print(f"== 判读 {path}")
    if problems:
        print("数据文件有问题，先跑 check 改好：")
        for x in problems:
            print(f"- {x}")
        sys.exit(1)
    plan, run, prim = raw["plan"], raw["run"], raw["primary"]
    alpha, want_power = plan.get("alpha", 0.05), plan.get("power", 0.8)
    if plan["registered"] == "事后":
        print("注意：决策规则是看到结果之后补的，结论的可信度要打折；下次实验开始前先写规则。")

    # 1. 可信度
    print("== 1 可信度检查")
    trust_fail, trust_warn = [], []
    asg, ratio = raw["assignment"], plan.get("ratio", [50, 50])
    total = asg["control"] + asg["treatment"]
    exp_c = total * ratio[0] / (ratio[0] + ratio[1])
    exp_t = total - exp_c
    chi = (asg["control"] - exp_c) ** 2 / exp_c + (asg["treatment"] - exp_t) ** 2 / exp_t
    p_srm = chi2_p_df1(chi)
    srm_bad = p_srm < 0.001
    print(f"分流比例：设计 {ratio[0]:g}:{ratio[1]:g}，实际 {asg['control']:,} : {asg['treatment']:,}"
          f"（{asg['control'] / total:.2%} : {asg['treatment'] / total:.2%}），卡方 {fmt_p(p_srm)} → "
          + ("不通过（p < 0.001，样本比例失衡）" if srm_bad else "通过"))
    if srm_bad:
        trust_fail.append("分流比例失衡")
    days = run["days_run"]
    if plan.get("days") is not None:
        full = days >= plan["days"]
        print(f"是否跑满：计划 {plan['days']:g} 天，实际 {days:g} 天 → " + ("跑满" if full else "没跑满"))
        if not full:
            trust_warn.append(f"没跑满计划的 {plan['days']:g} 天")
    else:
        print(f"是否跑满：没有计划天数，实际 {days:g} 天")
        trust_warn.append("没有事先定的结束日期")
    if days < 7:
        print(f"周期：{days:g} 天，不到 7 天，没有覆盖一个完整的周")
        trust_warn.append("不到 7 天")
    labels = {"stopped_early": "提前停止", "peeked": "中途看过结果", "changed_midway": "中途改过方案或比例"}
    for k, label in labels.items():
        v = run[k]
        print(f"{label}：" + ("是" if v is True else "否" if v is False else "不确定"))
    if run["changed_midway"] is True:
        trust_fail.append("中途改过方案或比例")
    if run["stopped_early"] is True and run["peeked"] is not False:
        trust_warn.append("看到结果后提前停止（偷看）")
    for k in labels:
        if run[k] == "不确定":
            trust_warn.append(f"{labels[k]}：不确定")
    if trust_fail:
        print("可信度结论：不可信（" + "；".join(trust_fail) + "）")
    elif trust_warn:
        print("可信度结论：存疑（" + "；".join(trust_warn) + "）")
    else:
        print("可信度结论：可信")

    # 2. 核心指标
    print("== 2 核心指标")
    if trust_fail:
        print("数据不可信，下面的数字只用来排查问题，不能当作实验效果。")
    typ = prim["type"]
    r = compare(typ, prim["control"], prim["treatment"], alpha)
    good_sign = 1 if prim["direction"] == "越高越好" else -1
    sig = r["p"] < alpha
    better = r["diff"] * good_sign > 0
    print(f"{prim['name']}（{prim['direction']}）：对照 {fmt_val(typ, r['vc'])}，实验 {fmt_val(typ, r['vt'])}")
    print(f"绝对差 {fmt_diff(typ, r['diff'])}，相对差 {r['rel']:+.1%}；"
          f"{1 - alpha:.0%} 置信区间：绝对 [{fmt_diff(typ, r['lo'])}, {fmt_diff(typ, r['hi'])}]，相对 [{r['rel_lo']:+.1%}, {r['rel_hi']:+.1%}]")
    print(f"{r['method']}，{fmt_p(r['p'])} → " + ("显著" if sig else "不显著") + ("，方向是变好" if better else "，方向是变差") if r["diff"] else "两组没有差别")
    mde = prim.get("mde_rel")
    reach, pw = None, None
    if mde is None:
        print("最小可检测提升：待定。没有它就分不出「够大」和「不够大」。")
    else:
        reach = abs(r["rel"]) >= mde and better
        pw = power_for(typ, prim["control"], prim["treatment"], mde, alpha)
        print(f"对照最小可检测提升 相对 {mde:.1%}：实际相对差 {r['rel']:+.1%} → " + ("达到" if reach else "没达到"))
        print(f"按实际样本量，检测到 {mde:.1%} 这么大提升的把握（功效）：{pw:.0%}，" + ("充足" if pw >= want_power else f"不足（要求 {want_power:.0%}）"))

    # 3. 护栏
    print("== 3 护栏指标")
    guards = raw.get("guardrails", [])
    worse = []
    if not guards:
        print("没有护栏指标。")
    for g in guards:
        gr = compare(g["type"], g["control"], g["treatment"], alpha)
        gsign = 1 if g["direction"] == "越高越好" else -1
        gsig = gr["p"] < alpha
        gbad = gr["diff"] * gsign < 0
        state = "显著变差" if (gsig and gbad) else "显著变好" if gsig else ("没有显著变化，方向是变差" if gbad else "没有显著变化")
        print(f"{g['name']}（{g['direction']}）：对照 {fmt_val(g['type'], gr['vc'])}，实验 {fmt_val(g['type'], gr['vt'])}，"
              f"相对差 {gr['rel']:+.1%}，置信区间 相对 [{gr['rel_lo']:+.1%}, {gr['rel_hi']:+.1%}]，{fmt_p(gr['p'])} → {state}")
        if gsig and gbad:
            worse.append(g["name"])
    if len(guards) > 1:
        print(f"护栏有 {len(guards)} 个，看得越多越容易碰巧有一个显著；上线判断只看核心指标，护栏只看有没有显著变差。")

    # 4. 分群
    segs = raw.get("segments", [])
    seg_conflict = False
    if segs:
        print("== 4 分群")
        dirs = []
        for s in segs:
            sr = compare(typ, s["control"], s["treatment"], alpha)
            sbetter = sr["diff"] * good_sign > 0
            dirs.append(sbetter)
            print(f"{s['name']}：对照 {fmt_val(typ, sr['vc'])}，实验 {fmt_val(typ, sr['vt'])}，相对差 {sr['rel']:+.1%}，{fmt_p(sr['p'])}，方向是" + ("变好" if sbetter else "变差"))
        if all(d != better for d in dirs):
            seg_conflict = True
            print("注意：整体的方向和每个分群的方向都相反，各分群在两组里的占比不一样；整体结论不能用，按分群看。")
        elif any(d != better for d in dirs):
            print("注意：有分群的方向和整体相反，上线前看一下这个分群要不要单独处理。")
        else:
            print("各分群的方向和整体一致。")

    # 5. 结论
    print("== 结论")
    if trust_fail:
        verdict = "结果作废"
        why = "；".join(trust_fail) + "。先查分流、埋点和过滤逻辑，修好后重跑；这份数据的提升不作数。"
    elif seg_conflict:
        verdict = "不能下结论"
        why = "整体方向和各分群相反，先弄清各分群在两组里的占比为什么不同。"
    elif sig and not better:
        verdict = "不上线"
        why = "核心指标显著变差。"
    elif sig and better and "看到结果后提前停止（偷看）" in trust_warn:
        verdict = "按原计划跑满再判"
        why = "看到显著就提前停，这时的显著性不可靠：每天看一次，总有一天会碰巧显著。"
    elif sig and better and worse:
        verdict = "不直接上线"
        why = "核心指标显著变好，但护栏显著变差：" + "、".join(worse) + "。评估得失，或改方案后重测。"
    elif mde is None:
        verdict = "待定"
        why = "最小可检测提升还没定，由用户定了之后才能出上线结论。"
    elif sig and better and reach:
        verdict = "上线"
        why = "核心指标显著变好，提升达到最小可检测提升，护栏没有显著变差。建议灰度放量。"
    elif sig and better:
        verdict = "由用户权衡"
        why = "核心指标显著变好，但提升没达到事先定的最小可检测提升；改动的维护成本低可以上，否则不值得。"
    elif pw is not None and pw >= want_power:
        verdict = "不值得上线"
        why = "核心指标不显著，样本量是够的：就算有效果，也小于最小可检测提升。这不等于「没有效果」。"
    else:
        verdict = "证据不足"
        why = "核心指标不显著，样本量也不够：延长实验，或接受现在下不了结论。"
    print(f"{verdict}：{why}")
    if trust_warn and verdict not in ("结果作废", "按原计划跑满再判"):
        print("可信度存疑，结论要打折：" + "；".join(trust_warn) + "。")


def main():
    a = sys.argv[1:]
    if a and a[0] == "size":
        cmd_size(a[1:])
    elif len(a) == 2 and a[0] == "check":
        cmd_check(a[1])
    elif len(a) == 2 and a[0] == "judge":
        cmd_judge(a[1])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
