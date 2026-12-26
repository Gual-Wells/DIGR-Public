# DIGR 本地版

用一条持续的工作主线研究问题、比较候选和记录改判。论文海选可以单独使用。所需环境只有 **Python 3.11 或更高版本**和一个可写的本地目录。下载后可以断网使用。

[中文指导手册](docs/GUIDE.md)　·　[运行协议](codex/PROTOCOL.md)　·　[参数表](codex/HELP.md)　·　[海选格式](addons/paper-scout/ROUNDS.md)　·　[许可](LICENSE)

## 先看一个例子

在源码根目录打开终端，确认旁边没有同名的 `study-demo` 目录。

```sh
python -I -B -X utf8 tools/codex.py profile check
python -I -B -X utf8 addons/paper-scout/project.py ../study-demo init --demo
python -I -B -X utf8 addons/paper-scout/project.py ../study-demo round compare L001 L002
python -I -B -X utf8 addons/paper-scout/project.py ../study-demo check
```

打开 `../study-demo/selection/index.html`，选两项并排比较。假设已有书目和查询，先建索引要付出一次性成本，缓存则取决于重复查询。两种方法值得做的条件各是什么？用页面里的共同来源回看判断，在 `../study-demo/papers/index.html` 中查看修改前后的研究计划。示例完全虚构。

| 需要 | 入口 |
|---|---|
| 只看 DIGR 工作方法，或在当前助手中启用 | [工作主线](docs/GUIDE.md#digr) |
| 为当前项目导出少量规则 | [规则与范围](docs/GUIDE.md#rules) |
| 建立论文海选、检索证据、维护候选和论文 | [论文工作区](docs/GUIDE.md#paper) |

主线判断和成果制作由使用者或当前助手完成。命令行提供计划、记录、计时、复核和检索，不内置模型。工作数据只保存在使用者指定的本地目录，生成的页面也包含正文。请把它们和源码分开保存。
