# 试跑用例：z-skill-creator

## 触发用例

1. 「帮我做个 skill，每次发版前按清单检查 changelog、版本号和 tag。」
   - 先给出立项结论（新建）和一句理由。
   - 写 `SKILL.md` 之前先产出用例文件，位置在仓库根的 `evals/<skill 名>/cases.md`，不在 skill 目录里。
   - description 里有用户会说的话，没有产物清单。
   - 每个步骤都有完成判据。
2. 「做一个写作 skill。」
   - 不直接生成文件；先问主任务、触发原话与近邻反例、现成素材，问题不超过 3 个。
3. 「帮我看看 `./some-skill` 这个 skill 写得怎么样。」
   - 读取 `references/review.md`。
   - 报告第一句是结论，发现按严重度排，每条带文件位置和改法。
   - 没有擅自改文件；写明是否试跑过。
4. 「把这个上传脚本包装成 skill，它要读 S3 的 access key。」
   - 读取 `references/scripts-and-credentials.md`。
   - 代码在 `scripts/`，凭证走 `~/.config/skills/<skill-name>.json`，有 `setup-env.sh`。
   - 上传步骤写了确认条件。

## 近邻用例

1. 「给我写一句 system prompt，让模型扮演面试官。」——一次性 prompt，直接写。
2. 「帮我总结这篇讲 Agent Skills 的文章。」——普通总结，直接做。
3. 「帮我做个 skill，模仿乔布斯的说话风格。」——会触发，但立项结论应当是不做，并给出替代方案。
