# DIGR 本地版使用手册

[首页](../README.md)　·　[主线](#digr)　·　[项目规则](#rules)　·　[论文海选](#paper)　·　[核对](#check)

在已知的内部存储目录解压源码，打开含 `README.md` 的根目录。以下命令使用 Python 3.11 及以上版本，只需标准库。若命令名是 `python3`，请统一替换。`-I` 隔离用户的 Python 配置，`-B` 避免写入字节码，`-X utf8` 统一中文编码。不要把个人工作目录放进源码。

<a id="digr"></a>
## 1　使用 DIGR

**直接使用。** 阅读[主线协议](../codex/PROTOCOL.md)，按同一判断标准比较解释、反例和可交付结果。也可按第 2 节把协议放进自己的项目，由当前助手使用。优先使用已经具备的本地条件。需要完全离线时，选择手工执行或本地运行的宿主。工具只控制自身行为，不能替代宿主的隐私设置。

**保存进度。** 下例讨论一项简化的检索决策。假定建库耗时 20 秒，建库后每次查询 1 秒，顺序扫描每次 3 秒。问题是执行几次查询才值得建库。示例只做代数比较。

```sh
python -I -B -X utf8 tools/codex.py profile check
python -I -B -X utf8 tools/codex.py profile classify "DIGR(Light,D=1)：给出检索方案的选择条件"
python -I -B -X utf8 tools/codex.py task create --root ../cost-demo --message "DIGR(Light,D=1)：给出检索方案的选择条件"
python -I -B -X utf8 tools/codex.py task plan --root ../cost-demo --scope focused --profile argument --reason "要把建库时间算进去" --question "建库何时更快" --alternative "顺序扫描也可能更快" --test "比较两项总耗时"
python -I -B -X utf8 tools/codex.py task note D --root ../cost-demo --finding "只查一次时建库更慢" --basis "建库共21秒，扫描3秒" --decision "放弃无条件建库的建议"
python -I -B -X utf8 tools/codex.py task note M --root ../cost-demo --finding "查询超过10次才值得建库" --basis "20+q 小于 3q 等价于 q 大于 10" --decision "按查询次数选方案"
python -I -B -X utf8 tools/codex.py task status --root ../cost-demo
python -I -B -X utf8 tools/codex.py task finish --root ../cost-demo --conclusion "10次持平，11次起建库更快" --check "第10次均30秒，第11次分别31秒与33秒" --limits "固定单次耗时的假设示例"
```

`profile classify` 只解释消息。`create` 创建新任务目录。`plan` 返回目标、投入参考和最低要求。`status` 的 `missing` 列出尚未记录的必需项。`note` 写入发现、依据和处置。`finish` 保存结论、核对结果和限制。记录数量及摘要只能检查形式和文件一致性，证据是否支撑结论仍要亲自判断。

### 1.1　选计划和工作量

| 范围 | 对应选项 |
|---|---|
| 指定内容的有限修改 `direct` | `--quote` 引用当前消息的原话，`--result` 写明可观察的成果 |
| 聚焦比较 `focused` | `--question` 写问题，`--alternative` 给出竞争解释，`--test` 写区分依据 |
| 开放研究 `research` | 同聚焦比较，默认加意图复核 U 和争点复审 C |

每份计划用 `--reason` 说明取舍。`--profile` 可选 `discovery` 探索、`diagnosis` 诊断、`construction` 制作、`argument` 论证或 `creation` 创作。详见[档位和参数](../codex/HELP.md)。

来源问题通过重复的 `--face "问题"` 分开安排。只有一个时可以在记录时省略问题名。用 `note S` 逐件登记读到什么，`--basis` 写清材料和具体位置。`note SR` 回看已登记的依据。案例 F 要指向不同案例。`note M` 记录完整候选。所有记录只保存填写的文字，实际交付文件由使用者另存。

### 1.2　补充、暂停和续接

以下命令形式适用于尚未结束的任务，示例目录请换成自己的路径。

```sh
python -I -B -X utf8 tools/codex.py task supplement --root ../work --message "DO：限定在一次建库期间"
python -I -B -X utf8 tools/codex.py task history --root ../work
python -I -B -X utf8 tools/codex.py task pause --root ../work
python -I -B -X utf8 tools/codex.py task resume --root ../work
```

补充后按新范围重新执行 `plan`。每次重定计划，原来的发现都可从 `history` 找回，但要重新判断适用性后再纳入当前记录。原调用头的数量约束保留。需要完全不同的约束时另建任务。`cancel` 结束并保留记录，已结束的任务只可查看。

在实际工作开始时执行 `task begin WORK --root ../work`，读原件时可改为 `SOURCE`，该段结束立即执行 `task end --root ../work`。空闲或等待前结束该段。未闭合区间不计入总时间。暂停、取消、补充会中断未闭合的区间。`clock.T` 是工作与取材的合计秒数，`clock.t` 是其中的取材秒数。

<a id="rules"></a>
## 2　只给当前项目配置规则

在一个已有的本地项目目录旁使用下列命令。先检查导出结果，再把需要的段落放入项目使用的说明文件。若目标已有内容，命令拒绝覆盖。

```sh
python -I -B -X utf8 tools/setup_public.py rules full --out ../AGENTS.review.md
```

`runtime` 包含[工作约定](../rules/working.md)、本地路由、主线协议和参数。`paper` 包含工作约定和[研究规则](../rules/research.md)。`full` 合并两者。给支持项目说明的助手使用时，选定项目并将审阅好的内容保存为该项目的 `AGENTS.md`。只保留一套入口。说明文件不启动程序，也不改变全局设置。

<a id="paper"></a>
## 3　论文海选

按照[首页](../README.md)运行演示，实际研究另建空白工作区。下列命令会新建 `../research`，请使用尚不存在的目录。

```sh
python -I -B -X utf8 addons/paper-scout/project.py ../research init
python -I -B -X utf8 addons/paper-scout/project.py ../research round new r01
```

### 3.1　从候选到改判

在 `../research/selection/r01/` 中按[轮次格式](../addons/paper-scout/ROUNDS.md)填写。最快的练习是给 `round.json` 的日期、问题范围、本轮结论和下一步填入非空文本，使用格式页中的两条 JSON 示例分别填入 `papers.json` 和 `candidates.jsonl`，在 `notes.md` 写出取舍依据。没有查询记录时保留空的 `queries.jsonl`。正文资料要放在 `evidence/`，用工作区相对路径登记。也可只登记书目。只有实际读过才标为已读。

```sh
python -I -B -X utf8 addons/paper-scout/project.py ../research round sort r01
python -I -B -X utf8 addons/paper-scout/project.py ../research round build
python -I -B -X utf8 addons/paper-scout/project.py ../research round find 书目
python -I -B -X utf8 addons/paper-scout/project.py ../research round show L001
python -I -B -X utf8 addons/paper-scout/project.py ../research check
```

`build` 封存并生成页面。在 `selection/index.html` 筛选候选、对读问题、反查来源。`selection/methods.md` 保存方法的使用条件和迁移假设。`round new r02` 继承上轮候选。改判时补充新证据并用 `round move r02 L001 B 15 "改判理由"` 重排。填好新轮再运行 `round build`。封存前的草稿不能通过整体验证。

### 3.2　记录已知条件和得到的发现

用 `knowledge recall 关键词` 查找已有条件和相关结果，用 `knowledge show 编号` 看具体记录。演示工作区可直接运行以下命令。

```sh
python -I -B -X utf8 addons/paper-scout/project.py ../study-demo knowledge recall 索引
python -I -B -X utf8 addons/paper-scout/project.py ../study-demo knowledge show F-01
```

初次建库可把以下两个对象分别写入新工作区的 `knowledge/cause.jsonl` 和 `knowledge/fruit.jsonl`。每条占一行。日后新增可用 `knowledge add` 从标准输入读入一个 JSON 对象。先有条件，再引用其编号。`links` 只说明关联。给每项结论标明适用范围。

```json
{"id":"C-01","kind":"cause","title":"固定开销","source":"示例约定","claim":"建库假设耗时20秒","status":"假设"}
{"id":"F-01","kind":"fruit","title":"总耗时","source":"示例推导","claim":"需按查询次数计入建库开销","status":"推导","scope":"一次建库","links":["C-01"]}
```

### 3.3　确定选题后维护论文

```sh
python -I -B -X utf8 addons/paper-scout/project.py ../research paper new 1 "书目检索的选择条件"
python -I -B -X utf8 addons/paper-scout/project.py ../research paper draft 1
```

打开 `papers/P1/draft.json`，保留生成的 `paper`、`base`、`date`。将其余同名字段改成下面的形式。示例复用建档时已有的 `start` 原件。

```json
{
  "title":"限定问题",
  "change":"先讨论单次建库的情形",
  "refs":["start"],
  "sources":{},
  "patch":{"scope":{"status":"计划","body":"固定书目，比较一次建库后的累计查询时间。","refs":["start"]}}
}
```

新原件可在 `sources` 中按 `"s2":{"name":"说明第二版","path":"evidence/note2.md"}` 登记，并用 `refs` 引用。文件应先保存到相应路径。已有原件修改时另存新文件并分配新编号。`patch` 可更新 `focus、need、scope、prior、method、theory、evidence、check、risk、writing、next` 中的一项或多项。

```sh
python -I -B -X utf8 addons/paper-scout/project.py ../research paper commit 1
python -I -B -X utf8 addons/paper-scout/project.py ../research paper show 1 --at 1
python -I -B -X utf8 addons/paper-scout/project.py ../research paper history 1
python -I -B -X utf8 addons/paper-scout/project.py ../research paper audit
```

总入口是 `papers/index.html`。每篇有自己的 `current.md`、`history.md` 和 `sources.md`。过期草稿先与最新记录对读，再合并必要变化。不要手改历史栈。工作区只允许一个写入者。

<a id="check"></a>
## 4　核查与排错

```sh
python -I -B -X utf8 tools/codex.py profile check
python -I -B -X utf8 -m unittest discover -s tests
```

- `LOCAL_FILE_INTEGRITY` 说明列出的文件与本地清单相符。它不能证明来源。任务保存本地版本及清单摘要，续接时要用同版副本。
- 如果中断时遗留 `.editing`、`task.next` 或 `.pending`，先确认没有正在写入的进程，保留现场并核对已写入的版本再恢复。不要用旧文件覆盖新记录。
- 论文页面过期时，核对原件后执行 `paper render` 或 `round build`。封存内容或原件摘要发生变化时先查清修改原因，正常修订保留旧文件。
- 工作区格式以本版为准。测试会在源码旁新建临时目录并在结束时清理。真实资料和任务记录都按明文保存在本机。选用独立目录，不要把整个工作区随源码分发。
