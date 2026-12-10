# 技能工程（`skills/skill-dev/`）

用来新建、重构或评审一个 skill。所有规则只管两件事：该触发的时候能触发，触发之后每次走同一个过程。

<p align="center">
  <img src="../../assets/readme/skill-creator-flow.svg" width="100%" alt="z-skill-creator 新建、重构与评审流程">
</p>

## 包含的 skill

| skill | 用来做什么 | 怎么启动 |
| --- | --- | --- |
| [z-skill-creator](./z-skill-creator/SKILL.md) | 新建、重构或评审一个 skill：先立项，先写试跑用例，再写 description 和正文，最后试跑修订 | 手动。输入 `/z-skill-creator` |

## 怎么走

- 评审已有 skill（比如该触发时不触发、不该触发时乱触发，或步骤老被跳过），直接走 [`z-skill-creator/references/review.md`](./z-skill-creator/references/review.md)。
- 新建或重构按六步走：
  1. 立项：先判断该不该做成 skill，给出「新建 / 升级现有 skill / 不做」的结论，不适合就直接给替代方案。
  2. 补齐边界：收齐主任务、触发原话、看着相近但不该触发的反例、手头素材和风险前提。
  3. 先写试跑用例：在写 `SKILL.md` 之前先落盘用例文件 `<仓库根>/evals/<skill 名>/cases.md`（3 条以上触发用例、2 条以上近邻反例，每条配可观察的检查点）。它放在 skill 目录之外，不随 skill 安装，也不占运行时上下文。
  4. 定结构：从五种主模式里选一个当正文骨架。
  5. 写 description 和正文：把只在特定分支才用的细则拆进 `references/`，模板放进 `assets/`。
  6. 试跑修订：每条用例开不带上下文的新会话，照着检查点跑完再改。

## 为弱模型定下的几条写法

仓库里的 skill 都以 Claude 的 Haiku 为必须通过的基线，并在 Sonnet、Opus 上抽测。踩出来的三条写法也写进了 `z-skill-creator`：

- 规则写在用到它的那一步，不堆在开头总则里。
- 容易跳过的动作要留下痕迹，让检查时能直接看到做没做。
- 完成判据要能数，不写模糊的形容词。
