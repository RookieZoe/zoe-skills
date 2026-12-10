#!/usr/bin/env python3
"""AI 功能形态选型：校验答题文件，按答案给出自主程度、编排模式和交互形态。只用标准库。

用法：
  shapepick.py check <答题文件.json>     校验答题文件，统计各来源的题数
  shapepick.py pick <答题文件.json>      按答案给出结论和不选其余几种的理由
"""
import json
import sys

ANSWERS = ["是", "否", "不确定"]
SOURCES = ["用户原话", "代码", "例子", "推断"]

# 题目：编号 -> 问句
AUTONOMY_Q = {
    "A1": "一次模型调用（可以带检索）能不能直接给出最终结果？",
    "A2": "处理不同输入时，步骤的种类和顺序能不能事先写死？",
    "A3": "下一步做什么，是否要看中间结果才能定，而且情况多到列不完？",
    "A4": "有没有不可逆或对外的动作（动钱、对外发送、删改数据）？",
    "A5": "用户能不能接受等更久（几十秒以上）、每次任务成本高几倍？",
    "A6": "输入能不能分成几类，每类的处理办法不同？",
    "A7": "一次任务能不能拆成几个互不依赖的子任务同时做？",
    "A8": "是否有明确的评价标准，并且改几轮能明显变好？",
}
FORM_Q = {
    "F1": "输入是否来自系统而不是某个人：定时、事件触发，或成批处理，没有人在等这一次的结果？",
    "F2": "一件事是否要跨多天跟进：中途要等别人回音或外部变化，没人发新指令时也得往前推？",
    "F3": "用户是否已经在某个现有界面里做这件事？",
    "F4": "产出是否要被用户反复修改、保留版本？",
    "F5": "用户是否只给一个目标，不看过程，只要最后的结果？",
    "F6": "任务是否开放、类型很多、没有固定流程？",
    "F7": "是否有多个人共用同一个助手，并且要互相接手对方交办的事？",
}
KEY = ["A1", "A2", "A3"]
LEVELS = ["单次调用", "固定工作流", "自主 Agent"]
FORMS = ["后台自动", "常驻助理", "嵌入已有流程", "可编辑产物", "托付任务", "独立对话"]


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
        die("答题文件最外层要是一个对象")
    return raw


def parse(raw):
    problems, counts = [], {s: 0 for s in SOURCES}
    ans = {}
    if not isinstance(raw.get("task"), str) or not raw.get("task", "").strip():
        problems.append("task：要写一句「谁给什么输入，要什么结果」")
    for group, table in (("autonomy", AUTONOMY_Q), ("form", FORM_Q)):
        block = raw.get(group)
        if not isinstance(block, dict):
            problems.append(f"{group}：要是一个对象，里面是 {'、'.join(table)}")
            block = {}
        for q in table:
            node = block.get(q)
            if not isinstance(node, dict):
                problems.append(f"{q}：缺这一题")
                continue
            a, src, ev = node.get("a"), node.get("src"), node.get("evidence")
            if a not in ANSWERS:
                problems.append(f"{q}.a：只能是 {'、'.join(ANSWERS)}")
                continue
            if a == "不确定":
                ans[q] = (a, None, "")
                continue
            if src not in SOURCES:
                problems.append(f"{q}.src：只能是 {'、'.join(SOURCES)}")
                continue
            if not isinstance(ev, str) or len(ev.strip()) < 4:
                problems.append(f"{q}.evidence：要写依据（用户的原话、路径:行号、Step 1 的哪个例子哪一步，或推断的理由）")
            counts[src] += 1
            ans[q] = (a, src, (ev or "").strip())
        extra = set(block) - set(table)
        if extra:
            problems.append(f"{group}：不认识的题号 {'、'.join(sorted(extra))}")
    cur = raw.get("current")
    if cur is not None:
        if not isinstance(cur, dict) or cur.get("autonomy") not in LEVELS:
            problems.append(f"current.autonomy：只能是 {'、'.join(LEVELS)}")
        if isinstance(cur, dict) and cur.get("form") is not None and cur.get("form") not in FORMS:
            problems.append(f"current.form：只能是 {'、'.join(FORMS)}")
    return problems, counts, ans


def summary(counts, ans):
    total = len(AUTONOMY_Q) + len(FORM_Q)
    unsure = [q for q, (a, _, _) in ans.items() if a == "不确定"]
    parts = "，".join(f"{s} {n}" for s, n in counts.items() if n)
    print(f"题数：{total}；已答 {sum(counts.values())}（{parts or '无'}），不确定 {len(unsure)}")
    if unsure:
        print("不确定的题：" + "、".join(unsure))
    guessed = [q for q in KEY if q in ans and ans[q][1] == "推断"]
    if guessed:
        print("关键题靠推断：" + "、".join(guessed) + "，要向用户确认后再下结论")
    return unsure, guessed


def cmd_check(path):
    problems, counts, ans = parse(load(path))
    print(f"== 校验 {path}")
    unsure, guessed = summary(counts, ans)
    print("问题：" + ("无" if not problems else ""))
    for x in problems:
        print(f"- {x}")
    blocked = [q for q in KEY if q in unsure] + guessed
    if not problems:
        if blocked:
            print("关键题 " + "、".join(dict.fromkeys(blocked)) + " 还没有可靠的答案，pick 出不了结论；先问用户。")
        else:
            print("关键题都有答案，可以跑 pick。")
    sys.exit(1 if problems else 0)


def why(ans, q):
    a, src, ev = ans.get(q, ("不确定", None, ""))
    return f"{q}={a}（{src}：{ev}）" if src else f"{q}={a}"


def pick_autonomy(ans):
    """返回 (级别, 理由列表, 不选的理由 dict, 备注列表)。"""
    yes = lambda q: ans.get(q, ("不确定",))[0] == "是"
    no = lambda q: ans.get(q, ("不确定",))[0] == "否"
    notes, reject = [], {}
    if yes("A1"):
        level = "单次调用"
        reasons = [why(ans, "A1")]
        reject["固定工作流"] = f"一次调用就能出结果，{why(ans, 'A1')}，拆成多步只会更慢更贵"
        reject["自主 Agent"] = reject["固定工作流"]
        if yes("A3"):
            notes.append("A1 和 A3 的答案互相矛盾：一次调用能出结果，就不需要看中间结果定下一步。回头核对这两题。")
    elif yes("A2"):
        level = "固定工作流"
        reasons = [why(ans, "A1"), why(ans, "A2")]
        reject["单次调用"] = f"一次调用出不了最终结果，{why(ans, 'A1')}"
        reject["自主 Agent"] = f"步骤能事先写死，{why(ans, 'A2')}，让模型自己决定顺序只会多出不可控和成本"
        if yes("A3"):
            notes.append("A2 和 A3 的答案互相矛盾：步骤能写死，又说下一步要看中间结果且列不完。回头核对这两题。")
    elif yes("A3"):
        if no("A5"):
            level = "固定工作流"
            reasons = [why(ans, "A2"), why(ans, "A3"), why(ans, "A5")]
            reject["单次调用"] = f"一次调用出不了最终结果，{why(ans, 'A1')}"
            reject["自主 Agent"] = f"步骤虽然写不死，但用户等不了、成本也受不了，{why(ans, 'A5')}"
            notes.append("这是降了一级的结论：工作流只覆盖能写死的那几类输入，其余的转人工。升级条件里要写明转人工的占比到多少就改成自主 Agent。")
        else:
            level = "自主 Agent"
            reasons = [why(ans, "A2"), why(ans, "A3")]
            reject["单次调用"] = f"一次调用出不了最终结果，{why(ans, 'A1')}"
            reject["固定工作流"] = f"步骤没法事先写死，{why(ans, 'A2')}；下一步要看中间结果，{why(ans, 'A3')}"
            if ans.get("A5", ("不确定",))[0] == "不确定":
                notes.append("A5 还不确定：自主 Agent 更慢更贵，要先问用户能不能接受。")
    else:
        level = "固定工作流"
        reasons = [why(ans, "A1"), why(ans, "A2"), why(ans, "A3")]
        reject["单次调用"] = f"一次调用出不了最终结果，{why(ans, 'A1')}"
        reject["自主 Agent"] = f"没有证据说明下一步要看中间结果才能定，{why(ans, 'A3')}"
        notes.append("A2 和 A3 都是「否」：步骤写不死，却也不用看中间结果。多半是例子不够；先按固定工作流起步，把写不进流程的输入记下来。")
    return level, reasons, reject, notes


def pick_pattern(ans):
    yes = lambda q: ans.get(q, ("不确定",))[0] == "是"
    out = []
    if yes("A6"):
        out.append(("路由", why(ans, "A6")))
    if yes("A7"):
        out.append(("并行", why(ans, "A7")))
    if yes("A8"):
        out.append(("生成与评估", why(ans, "A8")))
    if not out:
        out.append(("提示链", "A6、A7、A8 都不是「是」，按固定顺序一步接一步"))
    return out


def pick_form(ans):
    yes = lambda q: ans.get(q, ("不确定",))[0] == "是"
    # 跨天跟进的事即使由系统触发，也要记忆、唤醒和请示，所以 F2 排在 F1 前面
    order = [("F2", "常驻助理"), ("F1", "后台自动"), ("F3", "嵌入已有流程"), ("F4", "可编辑产物"),
             ("F5", "托付任务"), ("F6", "独立对话")]
    chosen = None
    for q, form in order:
        if yes(q):
            chosen = (q, form)
            break
    reject, also = {}, []
    if chosen is None:
        return None, reject, also
    for q, form in order:
        if form == chosen[1]:
            continue
        if yes(q):
            also.append((form, q))
            reject[form] = f"{why(ans, q)} 也成立，但 {chosen[0]} 排在前面；把它当作「{chosen[1]}」里的一项能力来做"
        else:
            a = ans.get(q, ("不确定", None, ""))
            reject[form] = f"{q}={a[0]}" + (f"（{a[1]}：{a[2]}）" if a[1] else "")
    return chosen, reject, also


def cmd_pick(path):
    raw = load(path)
    problems, counts, ans = parse(raw)
    print(f"== 选型 {path}")
    if problems:
        print("答题文件有问题，先跑 check 改好：")
        for x in problems:
            print(f"- {x}")
        sys.exit(1)
    print(f"任务：{raw['task'].strip()}")
    unsure, guessed = summary(counts, ans)
    blocked = list(dict.fromkeys([q for q in KEY if q in unsure] + guessed))
    if blocked:
        print("关键题 " + "、".join(blocked) + " 还没有可靠的答案，不出结论。")
        sys.exit(1)

    level, reasons, reject, notes = pick_autonomy(ans)
    print("== 自主程度")
    print(f"建议：{level}")
    print("依据：" + "；".join(reasons))
    for alt in LEVELS:
        if alt != level:
            print(f"不选「{alt}」：{reject[alt]}")
    if level == "固定工作流":
        pats = pick_pattern(ans)
        print("编排模式：" + " + ".join(p for p, _ in pats))
        for p, r in pats:
            print(f"- {p}：{r}")
    a4 = ans.get("A4", ("不确定", None, ""))
    if a4[0] == "是":
        print(f"有不可逆或对外的动作，{why(ans, 'A4')}：这些动作前必须有确认门（人工确认，或写死的规则与额度）。")
    elif a4[0] == "不确定":
        print("A4 还不确定：有没有不可逆或对外的动作要问清，它决定要不要确认门。")
    for n in notes:
        print(f"注意：{n}")

    print("== 交互形态")
    chosen, freject, also = pick_form(ans)
    if chosen is None:
        print("建议：待定。F1–F6 没有一题是「是」，先问用户这件事在哪里发生、谁在用。")
    else:
        print(f"建议：{chosen[1]}")
        print("依据：" + why(ans, chosen[0]))
        for alt in FORMS:
            if alt != chosen[1]:
                print(f"不选「{alt}」：{freject[alt]}")
        if chosen[1] in ("托付任务", "常驻助理") and level == "单次调用":
            print(f"注意：{chosen[1]}通常要多步才能交付结果，而自主程度是单次调用。回头核对 A1 和 {chosen[0]}。")
        if chosen[1] == "常驻助理":
            print("常驻助理要跨天运行：必须有记忆（记住这件事之前的进展）、唤醒方式（定时或事件）和请示方式（要批准的动作怎么找到人）。")
    f7 = ans.get("F7", ("不确定", None, ""))
    if f7[0] == "是":
        print(f"多人共用，{why(ans, 'F7')}：要给助手独立的身份和权限，定好谁对它做的事负责，以及多人交办时进展记在哪里。")
    elif f7[0] == "不确定":
        print("F7 还不确定：是一个人用还是团队共用，要问清，它决定要不要独立身份和权限。")

    cur = raw.get("current")
    if isinstance(cur, dict):
        print("== 现状对比")
        diff = LEVELS.index(cur["autonomy"]) - LEVELS.index(level)
        if diff == 0:
            verdict = "一致"
        elif diff > 0:
            verdict = f"现状比建议高 {diff} 级，多出来的灵活性没有被用上，却要付更高的成本和不可控"
        else:
            verdict = f"现状比建议低 {-diff} 级，现有形态可能撑不住写不死的那些情况"
        print(f"自主程度：现状「{cur['autonomy']}」，建议「{level}」：{verdict}")
        if cur.get("form") and chosen:
            same = "一致" if cur["form"] == chosen[1] else "不一致"
            print(f"交互形态：现状「{cur['form']}」，建议「{chosen[1]}」：{same}")


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "check":
        cmd_check(a[1])
    elif len(a) == 2 and a[0] == "pick":
        cmd_pick(a[1])
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
