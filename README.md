<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="zoe-skills：先找对象、关系、状态机和前置条件，再把业务落成带守卫的 Agent 规格">
</p>

RookieZoe 写的中文 Agent Skill，遵循 [Agent Skills](https://agentskills.io) 目录约定：一个 skill 一个目录，入口是 `SKILL.md`。可装进 Claude Code，也可装进其他读取该格式的 agent。全部为纯 Markdown，无脚本与外部依赖。

<p align="center">
  <a href="#安装">快速安装</a> ·
  <a href="#本体论方法skillsontology">本体论方法</a> ·
  <a href="#技能工程skillsskill-dev">技能工程</a> ·
  <a href="#产物放在哪">产物位置</a> ·
  <a href="#仓库结构与试跑">仓库结构与试跑</a>
</p>

## 安装

用 [skills](https://github.com/vercel-labs/skills) 命令行，按提示选 skill 和要装进的 agent：

```bash
npx skills add RookieZoe/zoe-skills
```

<details>
<summary>手动复制到本地 skill 目录（Claude Code：`~/.claude/skills/` 或 `&lt;项目&gt;/.claude/skills/`）</summary>

```bash
git clone https://github.com/RookieZoe/zoe-skills.git
cp -r zoe-skills/skills/ontology/z-onto-* ~/.claude/skills/
```

仓库里按分类分了目录，装的时候不带分类这一层：每个 skill 的目录直接放进 agent 的 skill 目录。四个 skill 都只有 Markdown，没有脚本和依赖。

</details>

## 有哪些 skill

### 本体论方法（`skills/ontology/`）

三个 skill 用同一套办法看一块业务：先找对象、关系、状态机和前置条件，再往上搭东西。按深度排成一条链，每一环都可以单独用。

<p align="center">
  <img src="./assets/readme/ontology-chain.svg" width="100%" alt="本体论方法三连链：z-onto-learn 到 z-onto-biz 到 z-onto-agent，支持独立开工与验收回写">
</p>

| skill | 用来做什么 | 产物 | 怎么启动 |
| --- | --- | --- | --- |
| [z-onto-learn](./skills/ontology/z-onto-learn) | 学懂。拆解一个陌生领域或一个不熟的概念：领域给出对象、关系、状态机的骨架和拿去问内行的校准包；概念判断它新在哪、和旧概念差在哪、值不值得学 | 领域笔记，新概念会挂到已有的笔记上 | 自动。说「快速入门 XX 领域」「XX 是什么、新在哪、要不要学」，或带着内行的说法来更新已有笔记 |
| [z-onto-biz](./skills/ontology/z-onto-biz) | 干活。把一个垂类行业或一块内部业务拆开：产业链和钱、货、用户怎么流，一条流程的对象、状态机、每个动作的前置条件、口径谁拍板、法规红线 | 业务拆解书，分步落盘，可以跨会话续跑，可以带着内行的反馈回来更新 | 手动。输入 `/z-onto-biz` |
| [z-onto-agent](./skills/ontology/z-onto-agent) | 落地。把拆解书里的一个决策写成 Agent 规格书：检索选型、动作守卫、Eval、故障分级、上线度量，最后做一轮验收并回写 | Agent 规格书，按编号引用拆解书里的规则 | 手动。输入 `/z-onto-agent` |

**它们怎么接在一起：**

- **下游先读上游**：`z-onto-biz` 会读同领域的学习笔记当初稿；`z-onto-agent` 会读拆解书。
- **跳过上游也能开工**：直接用 `z-onto-agent` 而没有拆解书时，它会在同一个会话里先把这条流程拆出来，再写规格；`z-onto-biz` 没有学习笔记时直接拆。
- **下游发现错误回写上游**：`z-onto-agent` 验收时问倒的业务规则，回写到拆解书。
- **粒度拆分**：一份拆解书可以拆好几条流程，一份规格书只做其中一个决策。

> `z-onto-agent` 靠读 `z-onto-biz` 目录里的文件来拆流程，所以这两个要装在同一个目录下。

### 技能工程（`skills/skill-dev/`）

| skill | 用来做什么 | 怎么启动 |
| --- | --- | --- |
| [z-skill-creator](./skills/skill-dev/z-skill-creator) | 新建、重构或评审一个 skill：先立项，先写试跑用例，再写 description 和正文，最后试跑修订 | 手动。输入 `/z-skill-creator` |

### 自动和手动

`z-onto-biz`、`z-onto-agent` 和 `z-skill-creator` 是一做就是好几轮的重流程，都是你想好了才开始的事，所以在 Claude Code 里标了 `disable-model-invocation: true`：agent 不会自己启动它们，它们的说明也不占每次会话的上下文。`z-onto-learn` 的用处在于你随口问一句就能接上以前的笔记，所以保持自动。

这个标记只有 Claude Code 认。在别的宿主里四个 skill 都按 description 自动触发。想在 Claude Code 里也改回自动，删掉 `SKILL.md` 开头的那一行。

## 产物放在哪

| skill | 默认位置 |
| --- | --- |
| `z-onto-learn` | `<工作区根>/ontology/notes/`，每个领域一份 `<领域名>.md`，还没有归属的概念记在 `待归位.md` |
| `z-onto-biz` | `<工作区根>/ontology/biz-maps/`，每个行业或业务一份 `<主题名>_业务拆解书.md`，取证时下载的原件放在同目录的 `_sources/` |
| `z-onto-agent` | `<工作区根>/ontology/agent-specs/`，每个决策一份 `<主题名>_Agent规格书.md` |
| `z-skill-creator` | 你指定的 skill 目录 |

没有工作区时，前三个分别用 `~/ontology/notes/`、`~/ontology/biz-maps/` 和 `~/ontology/agent-specs/`。都可以在对话里指定别的路径。

三个本体论 skill 的产物集中在 `ontology/` 一个目录下。早先版本用的是 `ontology-notes/`、`biz-maps/`、`agent-specs/`（没有工作区时是 `~/ontology-notes/`、`~/biz-maps/`、`~/vertical-agent-specs/`）：新位置里找不到时，skill 会去旧位置找，找到就在原地接着用，不会搬文件。想统一的话自己把旧目录挪进 `ontology/` 即可。

2.0 之前的 `z-onto-agent`（当时叫 `z-agent-spec`、`vertical-agent-spec`）把业务本体和规格写在同一份 `_业务本体与Agent规格书.md` 里。这样的旧文档可以照常续跑和验收，不用迁移。

## 联网和工具

`z-onto-learn` 和 `z-onto-biz` 在能联网时会检索并打开原文页取证，不能联网时照常工作，只是把查不到的内容如实标成待核实。两者都不写没有出处的数字。

环境里有查报告的工具（能搜年报、公告、研报并取正文的 MCP 工具）时，它们会优先用它。公司披露文件的正文算原件，券商研报和工具生成的摘要算二手材料。

## 仓库结构与试跑

<p align="center">
  <img src="./assets/readme/skill-anatomy.svg" width="100%" alt="纯 Markdown 技能包目录结构与 z-skill-creator 的 Haiku 基线试跑闭环">
</p>

```text
skills/
  <分类>/             ontology（本体论方法）、skill-dev（技能工程）
    <skill 名>/
      SKILL.md        入口：什么时候用、流程、完成判据
      references/     某个分支或阶段才读的细则
      assets/         模板
      evals/cases.md  试跑用例和检查点
```

每个 skill 的 `evals/cases.md` 列了触发用例、近邻用例和逐条检查点。改 skill 之后照着跑：每个用例开一个不带上下文的新会话，把产物和过程对着检查点看。

这些 skill 以 Claude 的 Haiku 为必须通过的基线，并在 Sonnet、Opus 上抽测。为弱模型定下的几条写法也写进了 `z-skill-creator`：规则写在用到它的那一步，容易跳过的动作要留下痕迹，完成判据要能数。

## 反馈与许可

- 问题和建议提到 [Issues](https://github.com/RookieZoe/zoe-skills/issues)。
- 许可：[MIT](./LICENSE)
