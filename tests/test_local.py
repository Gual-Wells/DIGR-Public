"""Exercise public entry points with disposable, invented inputs."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'addons/paper-scout'), str(ROOT)]
import codex
import project
import setup_public
from runtime.codex_profile import classify_invocation
from runtime.codex_visits import summarize_visits
from runtime.local import verify, local_path


def call(fn, *args):
    argv = sys.argv
    capture = StringIO()
    try:
        sys.argv = ['local', *map(str,args)]
        with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(StringIO()):
            fn()
    finally:
        sys.argv = argv
    return capture.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT.parent)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / '项目'

    def task(self,*args):
        return json.loads(call(codex.main, 'task', *args, '--root', self.root))

    def make(self, header='Light'):
        self.task('create','--message','DIGR('+header+')：比较检索开销')

    def plan(self,scope='focused',*extra):
        return self.task('plan','--scope',scope,'--reason','需考虑初始投入',
                         '--question','是否建库','--alternative','顺序扫描',
                         '--test','比较总耗时',*extra)

    def note(self,axis,name='一',*extra):
        return self.task('note',axis,'--finding','发现'+name,'--basis','材料'+name,
                         '--decision','根据反例修改',*extra)

    def finish(self):
        return self.task('finish','--conclusion','已限定条件','--check','回代')

    def paper(self,*args):
        return call(project.main,self.root,*args)


class Profile(Case):
    def test_local_version(self):
        self.assertEqual(verify()['status'],'LOCAL_FILE_INTEGRITY')
        self.assertEqual(json.loads(call(codex.main,'profile','check')),verify())
        self.assertIn('DIGR',call(codex.main,'profile','help'))

    def test_exact_prefix(self):
        for s in ('digr：任务','Digr：任务','关于 DIGR：例子','DIGR 的参数','DO：继续'):
            self.assertEqual(classify_invocation(s)['classification'],'NATIVE')
        for key in ('DIGR','深度迭代'):
            self.assertEqual(classify_invocation(' '+key+'/help')['classification'],'HELP')
            self.assertEqual(classify_invocation(key+'：处理')['classification'],'EXECUTING')

    def test_invalid_cases_never_write(self):
        for message in ('DIGR::x','DIGR()：','DIGR/help','DO:修改','DIGR(N=-1):x',
                        'DIGR(N=2,N=3):x','DIGR(S(n=0,r=1)):x','DIGR(U=2):x',
                        'DIGR(min=30):x','DIGR(B=1):x','DIGR(L=3):x','DIGR(M=0):x',
                        'DIGR(Other=1):x','DIGR(Max,Less):x','DIGR(S(n=1),source=off):x'):
            with self.subTest(message=message), self.assertRaises(ValueError):
                self.task('create','--message',message)
            self.assertFalse(self.root.exists())

    def test_preset_and_units(self):
        for name in ('Light','Less','Default','More','Max'):
            self.assertEqual(classify_invocation('DIGR('+name+'):a')['preset'],name)
        data=classify_invocation('深度迭代（More，S(n=2,r=1,t=2秒,b=1)，min=半小时）：甲')
        self.assertEqual(data['explicit'],{'T':1800,'B':1,'S':{'n':2,'r':1,'b':1,'t':2}})

    def test_rule_export(self):
        path=self.base/'AGENTS.md'
        call(setup_public.main,'rules','full','--out',path)
        body=path.read_text('utf8')
        self.assertEqual(body, setup_public.rules('full'))
        self.assertIn('主线',body)
        self.assertIn('海选',body)
        self.assertNotIn('DIGR/help',setup_public.rules('paper'))
        self.assertLess(len(body.encode()), 32768)
        with self.assertRaises(FileExistsError):
            call(setup_public.main,'rules','runtime','--out',path)
        self.assertEqual(path.read_text('utf8'),body)

    def test_checkout_is_not_a_work_area(self):
        with self.assertRaises(ValueError):
            local_path(ROOT/'work',output=True)
        with self.assertRaises(ValueError):
            project.internal(ROOT/'work')


class Main(Case):
    def test_minimums_and_closure(self):
        self.make('N=1,D=1,M=2')
        self.assertEqual(self.plan()['missing'],{'N':1,'D':1,'M':2})
        self.note('D')
        with self.assertRaises(ValueError):
            self.note('D')
        self.note('N')
        self.note('M')
        with self.assertRaises(ValueError):
            self.finish()
        self.note('M','二')
        self.assertEqual(self.finish()['state'],'FINISHED')
        with self.assertRaises(ValueError):
            self.task('supplement','--message','DO：续做')

    def test_direct_scope_bound_to_words(self):
        self.make()
        args=['plan','--scope','direct','--reason','已指定范围','--result','比较表','--quote']
        with self.assertRaises(ValueError):
            self.task(*args,'并未要求')
        self.assertEqual(self.task(*args,'检索开销')['missing'],{'M':1})

    def test_review_and_intent(self):
        self.make('More')
        self.assertEqual(self.plan('research')['missing'],{'C':1,'U':1,'M':1})
        for k in 'CUM':
            self.note(k)
        self.assertEqual(self.finish()['missing'],{})

    def test_estimates_change_freely(self):
        self.make('Max,D=0,C=0,U=0')
        first=self.plan('focused')['plan']
        other=self.plan('research')['plan']
        self.assertGreater(other['parameters']['V'],first['parameters']['V'])
        self.assertEqual(other['parameters']['D'],0)
        with self.assertRaises(ValueError):
            self.note('D')

    def test_sources_per_question(self):
        self.make('S(n=1,r=1)')
        self.plan('focused','--face','规模','--face','期限')
        with self.assertRaises(ValueError):
            self.note('S')
        for face in ('规模','期限'):
            with self.assertRaises(ValueError):
                self.note('SR',face,'--face',face)
            self.note('S',face,'--face',face)
            self.note('SR',face,'--face',face)
        self.assertEqual(self.task('status')['missing'],{'M':1})

    def test_source_off(self):
        self.make('source=off')
        self.plan()
        with self.assertRaises(ValueError):
            self.task('begin','SOURCE')
        with self.assertRaises(ValueError):
            self.note('S')

    def test_cancel_and_pause(self):
        self.make()
        self.plan()
        self.task('begin','WORK')
        self.task('pause')
        with self.assertRaises(ValueError):
            self.note('M')
        self.assertEqual(self.task('resume')['clock']['T'],0)
        self.task('cancel')
        with self.assertRaises(ValueError):
            self.task('resume')

    def test_revision_reopens_decisions(self):
        self.make('N=1')
        self.plan()
        self.note('N')
        with self.assertRaises(ValueError):
            self.task('supplement','--message','DO：')
        record=self.task('supplement','--message','DO：限定输入')
        self.assertIsNone(record['plan'])
        self.assertEqual(len(record['inputs']),2)
        self.assertEqual(self.plan()['missing']['N'],1)
        old=[i for i in self.task('history')['history'] if i['action']=='note']
        self.assertEqual(old[0]['entry']['axis'],'N')

    def test_clock(self):
        self.make('min=1h')
        self.plan()
        self.task('begin','SOURCE')
        result=self.task('end')
        self.assertEqual(result['clock']['T'],result['clock']['t'])
        self.assertIn('T_seconds',result['missing'])
        self.note('M')
        with self.assertRaises(ValueError):
            self.finish()

    def test_union_of_closed_intervals(self):
        rows=[]
        for who,start,end,kind in [('a',0,4,'WORK'),('b',2,6,'SOURCE'),('c',5,9,'IDLE')]:
            for event,t in [('BEGIN',start),('END',end)]:
                rows.append(dict(run_id='task',schema_version=1,actor_id=who,event=event,
                                 line_id='Main',event_id=str(len(rows)),at_ns=t,category=kind))
        totals=summarize_visits(rows,run_id='task')
        self.assertEqual([totals['T_ns'],totals['t_ns']],[6,4])

    def test_integrity(self):
        self.make()
        p=self.root/'task.json'
        p.write_text(p.read_text('utf8').replace('ACTIVE','OTHER'),encoding='utf8')
        with self.assertRaises(ValueError):
            self.task('status')


class Scout(Case):
    def test_empty_then_numbered_paper(self):
        self.paper('init')
        self.paper('check')
        with self.assertRaises(FileExistsError):
            self.paper('init')
        self.paper('paper','new','6','<示例>')
        self.assertIn('&lt;示例&gt;',(self.root/'papers/P6/index.html').read_text('utf8'))
        self.paper('check')

    def test_demo_and_origin(self):
        self.paper('init','--demo')
        self.assertIn('C-01',self.paper('knowledge','recall','索引'))
        self.assertIn('F-01',self.paper('knowledge','show','F-01'))
        self.assertIn('共同材料 S1',self.paper('round','compare','L001','L002'))
        self.assertIn('S1',self.paper('round','find','书目'))
        self.assertNotIn('比较建库时间',self.paper('paper','show','1','--at','1'))
        self.assertIn('比较建库时间',self.paper('paper','show','1'))
        self.assertIn('Paper Scout OK', self.paper('check'))
        (self.root/'evidence/example.md').write_text('变化',encoding='utf8')
        for cmd in [('paper','audit'),('round','check')]:
            with self.assertRaises(ValueError):
                self.paper(*cmd)

    def test_round_and_integrity(self):
        self.paper('init','--demo')
        self.paper('round','new','r02')
        self.paper('round','move','r02','L002','B','15','新增依据')
        r=self.root/'selection/r02'
        (r/'round.json').write_text(json.dumps(dict(date='2001-01-01',summary='a',scope='b',next='c')),encoding='utf8')
        self.paper('round','build')
        self.assertIn('新增依据',self.paper('round','show','L002'))
        self.paper('check')
        (r/'notes.md').write_text('changed',encoding='utf8')
        with self.assertRaises(ValueError):
            self.paper('round','check')

    def test_local_reference_boundaries(self):
        self.paper('init','--demo')
        import selection
        self.assertIsNone(selection.source('B1',dict(title='样本',citation='第3页',check='仅有题名')))
        for target in ('../other','evidence/../workspace.json','papers/index.html','evidence/./example.md','evidence/.hidden.txt','evidence/other.bin'):
            with self.assertRaises(ValueError):
                selection.source('B1',dict(title='样本',check='核对',path=target))

    def test_unrelated_data_not_in_views(self):
        self.paper('init','--demo')
        sentinel='OMITTED_EXAMPLE'
        (self.root/'evidence/other.txt').write_text(sentinel,encoding='utf8')
        (self.root/'selection/.hidden').write_text(sentinel,encoding='utf8')
        self.paper('paper','render')
        self.paper('round','build')
        self.paper('check')
        for path in ['selection/index.html','selection/files.txt','papers/index.html','selection/r01/manifest.json']:
            self.assertNotIn(sentinel,(self.root/path).read_text('utf8'))
