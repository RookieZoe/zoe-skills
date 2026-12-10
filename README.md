<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="zoe-skills：一些沉淀下来可公开的 skill 包，by RookieZoe">
</p>

## 有哪些 skill

按分类放在 `skills/` 下面，详细用法、流程和产物见各分类自己的说明：

| 分类 | 包含的 skill | 用来做什么 | 详细说明 |
| --- | --- | --- | --- |
| 本体论方法 | `z-onto-learn`、`z-onto-biz`、`z-onto-agent`、`z-onto-audit`、`z-onto-refit` | 先找对象、关系、状态机和前置条件，再落成领域笔记、业务拆解书或 Agent 规格书；也给现有项目做体检，并照改造规格动手改 | [skills/ontology](./skills/ontology/README.md) |
| 技能工程 | `z-skill-creator` | 新建、重构或评审一个 skill，先写试跑用例再写正文 | [skills/skill-dev](./skills/skill-dev/README.md) |
| 产品经理 | `z-ai-shape`、`z-ai-eval`、`z-ai-cost`、`z-ab-test`、`z-market-size` | 给 AI 功能定形态、设计评测并判读结果、算清成本和毛利；设计并判读两组 A/B 实验；测算一个产品的市场规模 | [skills/pm](./skills/pm/README.md) |

### 自动和手动

一做就是好几轮的重流程 skill，都是想好了才开始的事，在 Claude Code 里标了 `disable-model-invocation: true`：agent 不会自己启动它们，它们的说明也不占每次会话的上下文。随口问一句就能接上的（比如 `z-onto-learn`）保持自动。

这个标记只有 Claude Code 认。在别的宿主里都按 description 自动触发。想在 Claude Code 里也改回自动，删掉对应 `SKILL.md` 开头的那一行。

## 安装

用 [skills](https://github.com/vercel-labs/skills) 命令行，按提示选 skill 和要装进的 agent：

```bash
npx skills add RookieZoe/zoe-skills
```

或者手动复制。Claude Code 的个人 skill 目录是 `~/.claude/skills/`，项目 skill 目录是 `<项目>/.claude/skills/`：

```bash
git clone https://github.com/RookieZoe/zoe-skills.git
cp -r zoe-skills/skills/ontology/z-onto-* ~/.claude/skills/
```

仓库里按分类分了目录，装的时候不带分类这一层：每个 skill 的目录直接放进 agent 的 skill 目录。

## 仓库结构

```text
skills/
  <分类>/
    README.md         这一类 skill 的说明
    <skill 名>/
      SKILL.md        入口：什么时候用、流程、完成判据
      references/     某个分支或阶段才读的细则
      assets/         模板
evals/
  <skill 名>/cases.md  试跑用例和检查点，不随 skill 安装
```

## 试跑

`evals/<skill 名>/cases.md` 列了每个 skill 的触发用例、近邻用例和逐条检查点。改 skill 之后照着跑：每个用例开一个不带上下文的新会话，把产物和过程对着检查点看。

这些 skill 以 Claude 的 Haiku 为必须通过的基线，并在 Sonnet、Opus 上抽测。

## 反馈

问题和建议提到 [Issues](https://github.com/RookieZoe/zoe-skills/issues)。

## 许可

[MIT](./LICENSE)
