# zoe-skills

RookieZoe 写的 Agent Skill，中文，遵循 [Agent Skills](https://agentskills.io) 的目录约定：一个 skill 一个目录，入口是 `SKILL.md`。可以装进 Claude Code，也可以装进其他读这个格式的 agent。

## 有哪些 skill

| skill | 用来做什么 | 怎么启动 |
| --- | --- | --- |
| [ontology-learn](./skills/ontology-learn) | 拆解一个陌生领域或一个不熟的概念。领域给出对象、关系、状态机的骨架和拿去问内行的校准包；概念判断它新在哪、和旧概念差在哪、值不值得学。结果存成笔记，以后的新概念会挂到已有的领域笔记上 | 自动。说「快速入门 XX 领域」「XX 是什么、新在哪、要不要学」，或带着内行的说法来更新已有笔记 |
| [vertical-agent-spec](./skills/vertical-agent-spec) | 把一个垂类行业或一条内部业务流程拆成业务本体，写成带动作守卫、Eval、故障分级和上线度量的 Agent 规格书。分四个阶段落盘，可以跨会话续跑，最后做一轮验收并回写 | 手动。输入 `/vertical-agent-spec` |
| [better-skill-creator](./skills/better-skill-creator) | 新建、重构或评审一个 skill：先立项，先写试跑用例，再写 description 和正文，最后试跑修订 | 手动。输入 `/better-skill-creator` |

### 自动和手动

`vertical-agent-spec` 和 `better-skill-creator` 是一做就是好几轮的重流程，都是你想好了才开始的事，所以在 Claude Code 里标了 `disable-model-invocation: true`：agent 不会自己启动它们，它们的说明也不占每次会话的上下文。`ontology-learn` 的用处在于你随口问一句就能接上以前的笔记，所以保持自动。

这个标记只有 Claude Code 认。在别的宿主里三个 skill 都按 description 自动触发。想在 Claude Code 里也改回自动，删掉 `SKILL.md` 开头的那一行。

## 安装

用 [skills](https://github.com/vercel-labs/skills) 命令行，按提示选 skill 和要装进的 agent：

```bash
npx skills add RookieZoe/zoe-skills
```

或者手动复制。Claude Code 的个人 skill 目录是 `~/.claude/skills/`，项目 skill 目录是 `<项目>/.claude/skills/`：

```bash
git clone https://github.com/RookieZoe/zoe-skills.git
cp -r zoe-skills/skills/ontology-learn ~/.claude/skills/
```

三个 skill 都只有 Markdown，没有脚本和依赖。

## 产物放在哪

| skill | 默认位置 |
| --- | --- |
| ontology-learn | `<工作区根>/ontology-notes/`，每个领域一份 `<领域名>.md`，还没有归属的概念记在 `待归位.md` |
| vertical-agent-spec | `<工作区根>/agent-specs/`，每个行业或流程一份规格书，取证时下载的原件放在同目录的 `_sources/` |
| better-skill-creator | 你指定的 skill 目录 |

没有工作区时，前两个分别用 `~/ontology-notes/` 和 `~/vertical-agent-specs/`。都可以在对话里指定别的路径。

## 联网和工具

`ontology-learn` 和 `vertical-agent-spec` 在能联网时会检索并打开原文页取证，不能联网时照常工作，只是把查不到的内容如实标成待核实。两者都不写没有出处的数字。

环境里有查报告的工具（能搜年报、公告、研报并取正文的 MCP 工具）时，它们会优先用它。公司披露文件的正文算原件，券商研报和工具生成的摘要算二手材料。

## 仓库结构

```
skills/
  <skill 名>/
    SKILL.md        入口：什么时候用、流程、完成判据
    references/     某个分支或阶段才读的细则
    assets/         模板
    evals/cases.md  试跑用例和检查点
```

## 试跑

每个 skill 的 `evals/cases.md` 列了触发用例、近邻用例和逐条检查点。改 skill 之后照着跑：每个用例开一个不带上下文的新会话，把产物和过程对着检查点看。

这三个 skill 都在 Claude 的 Haiku、Sonnet、Opus 和默认模型上跑过，以 Haiku 为必须通过的基线。为弱模型定下的几条写法也写进了 `better-skill-creator`：规则写在用到它的那一步，容易跳过的动作要留下痕迹，完成判据要能数。

## 反馈

问题和建议提到 [Issues](https://github.com/RookieZoe/zoe-skills/issues)。

## 许可

[MIT](./LICENSE)
