"""Offline Paper Scout workspace. All data and generated pages stay outside the checkout."""
import argparse
from datetime import date
import json
from pathlib import Path
import os
import stat
import sys

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import ledger
import scout
import selection


def internal(path):
    if str(path).startswith(('//', chr(92)*2)):
        raise ValueError('仅支持本地工作区')
    root = Path(os.path.abspath(path))
    if root.is_relative_to(HERE.parents[1]):
        raise ValueError('请使用代码仓库之外的独立工作区')
    for part in [*reversed(root.parents), root]:
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise ValueError('请使用不经过重定向的内部目录')
    return root


def save(path, value, lines=False):
    with path.open('x', encoding='utf8', newline='\n') as out:
        if lines:
            for item in value:
                print(json.dumps(item, ensure_ascii=False), file=out)
        else:
            print(json.dumps(value, ensure_ascii=False, indent=2), file=out)


def demo(root):
    """Entirely invented. No fetches, measurements or publication claims."""
    cause = dict(id='C-01', kind='cause', title='索引成本', source='evidence/example.md',
                 claim='建立索引有固定开销。', status='演示假设', tags=['索引'])
    fruit = dict(id='F-01', kind='fruit', title='查询次数可能改变选择',
                 source='evidence/example.md', claim='分别记录建库和查询的耗时。',
                 status='待测', scope='虚构书目', links=['C-01'])
    (root/'evidence/example.md').write_text('演示假设，未做实验。应同时记录建库和查询时间。\n', encoding='utf8')
    for row in (cause, fruit):
        scout.add(root/'knowledge', row)

    ledger.main(['new', '1', '书目检索的总耗时（虚构示例）', '--target', '教学演示'])
    ledger.main(['draft', '1'])
    path = root/'papers/P1/draft.json'
    draft = json.loads(path.read_bytes())
    draft.update(title='补上索引构建开销', change='比较口径改为从空库开始，尚无实测。',
                 refs=['demo'], sources={'demo':dict(name='示例假设', path='evidence/example.md')},
                 patch={'focus':dict(status='待测',body='比较建库时间与不同查询次数下的累计耗时。',refs=['demo']),
                        'next':dict(status='计划',body='固定书目和查询顺序，分别记录两阶段耗时。',refs=['demo'])})
    path.write_text(json.dumps(draft,ensure_ascii=False,indent=2), encoding='utf8')
    ledger.main(['commit','1'])
    folder = root/'selection'
    selection.main(folder,['new','r01'])
    current = folder/'r01'
    def replace(name, data, lines=False):
        with (current/name).open('w',encoding='utf8',newline='\n') as f:
            for row in data if lines else [data]:
                print(json.dumps(row,ensure_ascii=False),file=f)
    replace('round.json',dict(date=date.today().isoformat(),summary='虚构书目检索案例，尚无实验结果。',
                              next='比较总耗时。',scope='两种可选问题，演示分档和来源反查。'))
    replace('papers.json',{'S1':dict(title='示例书目说明（虚构）',check='只演示字段，不构成文献证据。',path='evidence/example.md',read=True)})
    replace('queries.jsonl',[dict(q='book index',topic='虚构检索式',hits=['S1'])],True)
    common = dict(activity='等候验证',stage='仅有设想',prior='演示中以顺序扫描作对照。',
                  room='未查新，无法判断。',cost='需要一组固定查询。',refs=['S1'])
    cards = [
        dict(common,id='L001',name='先建索引值得吗',question='查多少次才值得建库？',
             difficulty='建库要额外时间。',feasibility='分别测量两个阶段。',test='按查询次数画累计耗时。',
             stop='常见工作量下不能回收开销。',tier='A',position=10,why='总成本直接影响选择。',related=['L002']),
        dict(common,id='L002',name='缓存热门查询',question='重复查询是否足够多？',
             difficulty='热门条目可能变化。',feasibility='重放同一组查询。',test='在另一组查询上比较命中。',
             stop='查询很少重复。',tier='C',position=0,why='依赖重复访问。',related=['L001'])]
    selection.write_cards(current/'candidates.jsonl',cards)
    save(current/'methods.json',[dict(id='M001',title='成对比较',field='实验设计',
         use='在相同工作量下比较两种方案。',need='相同输入。',limit='顺序效应可能混杂。',
         refs=['S1'],targets={'L001':'对调执行顺序再比较。'})])
    (current/'notes.md').write_text('# 演示\n\n两条候选共用一项虚构来源。用于练习，不代表研究结果。\n',encoding='utf8')
    selection.main(folder,['build'])
    ledger.render()


def init(root, example):
    root.mkdir(parents=True,exist_ok=False)
    for name in ('knowledge','papers','selection','evidence'):
        (root/name).mkdir()
    for kind in ('cause','fruit'):
        save(root/'knowledge'/(kind+'.jsonl'),[],True)
    save(root/'knowledge/aliases.json',[])
    save(root/'workspace.json',{'format':'paper-scout-local-v1','demo':example})
    (root/'selection/README.md').write_text((HERE/'ROUNDS.md').read_text('utf8'),encoding='utf8')
    ledger.bind(root)
    if example:
        demo(root)
    else:
        ledger.render()
    print(root/'papers/index.html')


def ensure(root):
    record=json.loads(ledger.clean(root,'workspace.json').read_bytes())
    ledger.require(record['format']=='paper-scout-local-v1','工作区格式不匹配')
    for d in ('papers','knowledge','selection','evidence'):
        ledger.require(internal(root/d).is_dir(),'工作区目录缺失 '+d)
    ledger.bind(root)


def audit(root):
    scout.main(root/'knowledge',['check'])
    ledger.main(['audit'])
    selection.P=root/'selection'
    if selection.rounds():
        selection.main(selection.P,['check'])
    print('Paper Scout OK')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=internal)
    parser.add_argument('action',choices=['init','knowledge','paper','round','check'])
    parser.add_argument('args',nargs=argparse.REMAINDER)
    args=parser.parse_args()
    root,action,rest=args.root,args.action,args.args
    if action=='init' and rest in ([],['--demo']):
        return init(root,bool(rest))
    ensure(root)
    if action=='knowledge':
        return scout.main(root/'knowledge',rest)
    if action=='paper':
        return ledger.main(rest)
    if action=='round':
        selection.main(root/'selection',rest)
        if rest==['build']:
            ledger.main(['render'])
        return
    if action=='check' and not rest:
        return audit(root)
    parser.error('Use init [--demo] | knowledge ... | paper ... | round ... | check')


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, ImportError, StopIteration, RuntimeError, AttributeError) as error:
        sys.exit('Paper Scout: '+(str(error) or '未找到已封存的轮次'))
