# 海选轮次与来源

从 current.md 或 index.html 续接，查看原始依据时使用 history.md。下列子命令跟在 project.py 工作区 round 之后。默认只在指定目录工作。

1. 用 new r01 新建第一轮。以后使用 new r02 等递增轮号。新轮会继承全部候选。已封存的轮次保持原样，改判在新一轮说明。
2. 在轮次目录填写 round.json 的 date、summary、scope、next，在 notes.md 写依据与取舍。把检索式和返回记录放入 queries.jsonl，每行一个含 q、topic、hits 数组的对象。允许完全没有检索记录。
3. papers.json 是以来源编号为键的对象。每项填写 title、check 和本地 path 或纯文本 citation。path 以 evidence/ 开头，限工作区内的 PDF、Markdown、文本、CSV 或 JSON。实际读过的材料可加 read 为 true。封存时保存所引文件的摘要，后续修改原件须另存新文件、另取编号。只掌握题名时可登记书目信息。

~~~json
{"S1":{"title":"书目样本（虚构）","citation":"示例手册第 1 页","check":"仅有题名"}}
~~~

4. candidates.jsonl 每行一个对象。字段见下方。编号 L 加至少三位数字。A、B 档的 position 是各档内唯一的正整数，C、D 档取 0 并列。why 解释排序，activity 单独记录研究安排。改题沿用编号时写 rename_note。
5. 可选的 methods.json 为方法数组，每项含 id（M 加至少三位数字）、title、field、use、need、limit、refs、targets。targets 为从候选号到迁移设想的对象。修订沿用编号并写 change。方法登记不改变排名。
6. sort r01 计算 rank。move r01 L001 B 15 "改判依据" 可直接调整安排中的名次。build 封存输入并更新页面，check 只核对文件。compare L001 L002 对读两项，show L001 看单项。find REGEX 在各轮登记过的题名中检索。

以下为虚构记录，需在 papers.json 登记来源 S1。保存时整行写入。

~~~json
{"id":"L001","name":"索引与顺序扫描","question":"查询多少次才值得建索引？","why":"总成本影响选择","activity":"等待验证","stage":"设想","difficulty":"构建开销","feasibility":"分别计时","prior":"顺序扫描","room":"尚未查新","cost":"需要固定查询","test":"比较总时间","stop":"无法回收固定成本","refs":["S1"],"related":[],"tier":"A","position":10}
~~~

纸面判断和实测结果分开记录。候选少可以只填一档。请先在单独的演示工作区练习，使用编辑器保存 UTF-8 无 BOM 文本。
