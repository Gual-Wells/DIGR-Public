"""One independent event log per paper. Paths belong to the selected workspace."""
from __future__ import annotations
import argparse, contextlib, datetime as dt, hashlib, html, json, os, re, stat, sys, tempfile
from pathlib import Path
from urllib.parse import quote

ROOT=None
META={}

def bind(root):
    global ROOT, META
    ROOT=root
    META={}
    for sub in sorted((ROOT/'papers').iterdir(),key=lambda d:(len(d.name),d.name)):
        if not re.fullmatch(r'P[1-9][0-9]{0,5}',sub.name):
            continue
        n=sub.name[1:]
        m=json.loads(clean(ROOT,'papers/'+sub.name+'/meta.json').read_bytes())
        META[n]=(sub.name,m['title'],m['target'],m['description'])
HEADS={'focus':'当前判断','need':'研究问题','scope':'对象与约束','prior':'前作与增量','method':'方法与实现',
       'theory':'理论与边界','evidence':'主证据','check':'交叉验证','risk':'反例与限制',
       'writing':'稿件与复现','next':'下一项决定'}
def require(cond,why):
    if not cond: raise ValueError(why)
def enc(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(b):return hashlib.sha256(b).hexdigest()
def text(x):return isinstance(x,str) and x.strip() and '\x00' not in x
def stamp():return dt.datetime.now().astimezone().isoformat(timespec='seconds')
def clean(root,key,optional=False):
    # Only ordinary descendants. Do not resolve links, mounts, drive names or alternate streams.
    require(text(key) and all(p not in ('','.','..') and p[-1] not in ('.',' ') and not re.search(r'[\\:*?"<>|\x00-\x1f]',p)
            and not re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|(?:LPT|COM)\d)(\..*)?',p) for p in key.split('/')),'非法相对路径')
    loc=root
    for i,part in enumerate(key.split('/')):
        loc=loc/part
        try:s=loc.lstat()
        except FileNotFoundError:
            if optional and i==key.count('/'):return loc
            raise
        require(not (getattr(s,'st_file_attributes',0)&1024 or stat.S_ISLNK(s.st_mode)), '跳过重定向路径 '+key)
        if i!=key.count('/'):require(stat.S_ISDIR(s.st_mode),'非法目录')
        else:require(stat.S_ISREG(s.st_mode),'只接受普通文件')
    return loc
def path(k,new=False):return clean(ROOT,'papers/'+k,new)
def src(k):
    require(k.startswith('evidence/'),'原件路径应从 evidence/ 开始')
    require(all(not part.startswith('.') for part in k.split('/')),'仅接受明确登记的非隐藏原件')
    require(Path(k).suffix.lower() in ('.pdf','.txt','.md','.csv','.json'),'不支持的原件类型')
    return clean(ROOT,k)
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb')as inp:
        for b in iter(lambda:inp.read(2**20),b''):h.update(b)
    return h.hexdigest()
def write(p,b):
    if isinstance(b,str):b=b.encode()
    if p.exists() and p.read_bytes()==b:return
    f=tempfile.NamedTemporaryFile('wb',dir=p.parent,delete=False,prefix='.paper-')
    try:
        with f:f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(f.name,p)
    finally:Path(f.name).unlink(missing_ok=True)
@contextlib.contextmanager
def lock():
    f=path('.editing',True)
    with f.open('x')as h:
        try:
            h.write(str(os.getpid()));h.flush()
            yield
        finally:h.close();f.unlink()
def valid_links(ids,pool):
    require(isinstance(ids,list) and ids and all(text(x) and x in pool for x in ids),'原件代号缺失或重复使用了错误的代号 '+str(ids))
def apply(n,row,events,pool,state):
    require(set(row)=={'paper','seq','at','date','title','change','refs','patch','sources','prev','hash'},'记录字段缺失或多余')
    require(row['paper']==n and row['seq']==len(events)+1,'论文或序号错位')
    require(row['prev']==(events[-1]['hash'] if events else '0'*64),'历史不连续')
    require(row['hash']==digest(enc({k:v for k,v in row.items() if k!='hash'}).encode()),'历史摘要不符')
    require(dt.date.fromisoformat(row['date'])<=dt.datetime.fromisoformat(row['at']).date(),'不能提前记录未来进展')
    require(text(row['title']) and text(row['change']),'请说明做了什么以及它改变了什么')
    for key,item in row['sources'].items():
        require(key not in pool and re.fullmatch(r'[A-Za-z0-9_-]{1,40}',key),'原件代号不可重复 '+key)
        require(set(item)=={'name','path','sha256'} and text(item['name']) and text(item['path']) and re.fullmatch('[a-f0-9]{64}',item['sha256']),'原件格式有误')
        require(re.fullmatch(r'evidence/[^\\:<>\x00-\x1f]+',item['path']) and not set(item['path'].split('/'))&{'','.','..'},'非法原件路径')
        pool[key]=item
    valid_links(row['refs'],pool)
    used=set(row['refs'])
    for k,v in row['patch'].items():
        require(k in HEADS and set(v)=={'status','body','refs'} and text(v['status']) and text(v['body']),'现状条目不完整 '+k)
        valid_links(v['refs'],pool);used.update(v['refs'])
        state[k]=dict(v,seq=row['seq'],date=row['date'])
    require(set(row['sources'])<=used,'有新增原件未引用')
    events.append(row)
def replay(n,rows,complete=True):
    events=[];pool={};state={}
    for row in rows:apply(n,row,events,pool,state)
    if complete: require(set(HEADS)==set(state),'现状池缺少 '+str(set(HEADS)-set(state)))
    return events,pool,state
def book(n,through=None):
    rows=[json.loads(s) for s in path('P'+n+'/stack.jsonl').read_text('utf8').splitlines()]
    if through is not None:require(1<=through<=len(rows),'没有该版本')
    return replay(n,rows[:through],through is None)
def make(n,part,events):
    require(set(part)=={'date','title','change','refs','sources','patch'},'草稿需要 date、title、change、refs、sources 和 patch')
    require(isinstance(part['sources'],dict) and isinstance(part['patch'],dict),'sources 和 patch 必须是对象')
    for item in part['sources'].values():
        require(set(item)=={'name','path'},'新原件需要 name 和 path')
        item['sha256']=filehash(src(item['path']))
    row=dict(part,paper=n,seq=len(events)+1,at=stamp(),prev=events[-1]['hash'] if events else '0'*64)
    row['hash']=digest(enc(row).encode())
    return row
def new(n,title,target='待定',description='研究与写作'):
    require(bool(re.fullmatch('[1-9][0-9]{0,5}',n)) and n not in META,'论文编号应为尚未使用的正整数')
    require(all(text(x) and '\n' not in x for x in [title,target,description]),'需填写题名、目标和简介')
    here=ROOT/'papers'/('P'+n)
    doc=ROOT/'evidence'/('P'+n+'-start.md')
    require(not here.exists(),'论文目录已存在')
    with doc.open('x',encoding='utf8') as f:
        f.write('# '+title+'\n\n'+description+'\n\n目标　'+target+'\n')
    here.mkdir()
    write(here/'meta.json',enc(dict(title=title,target=target,description=description)))
    fields={k:dict(status='待补充',body='尚未记录。',refs=['start']) for k in HEADS}
    fields['focus'].update(status='已建档',body=title)
    fields['next']['body']='写出问题，登记第一份依据。'
    part=dict(date=stamp()[:10],title='建立论文档案',change=description,refs=['start'],
              sources={'start':{'name':'立项说明','path':'evidence/'+doc.name}},patch=fields)
    event=make(n,part,[])
    replay(n,[event])
    write(here/'stack.jsonl',enc(event)+'\n')
    bind(ROOT)
    render()
    print('P'+n,'v1',title)

def draft(n):
    ev,p,s=book(n)
    x=dict(base=ev[-1]['hash'],paper=n,date=stamp()[:10],title='',change='',refs=[],sources={},patch={})
    f=path('P'+n+'/draft.json',True)
    with f.open('x',encoding='utf8')as out:json.dump(x,out,ensure_ascii=False,indent=2)
    print(f)
def commit(n):
    f=path('P'+n+'/draft.json')
    part=json.loads(f.read_text('utf-8-sig'))
    ev,p,s=book(n)
    require(part.pop('paper')==n and part.pop('base')==ev[-1]['hash'],'稿件错位或已过期，请对照最新记录合并')
    r=make(n,part,ev)
    require(isinstance(r['patch'],dict) and all(isinstance(v,dict) for v in r['patch'].values()),'现状变更必须为对象')
    require(r['patch'] and any(k not in s or any(s[k][a]!=b for a,b in v.items())for k,v in r['patch'].items()),'请至少更新一个有实质变化的条目')
    replay(n,ev+[r])
    for rid in set(r['refs']+[a for v in r['patch'].values() for a in v['refs']]):
        if rid in p:require(filehash(src(p[rid]['path']))==p[rid]['sha256'],'原件变化，请用新代号保留修订')
    stack=path('P'+n+'/stack.jsonl')
    require(stack.read_bytes().endswith(b'\n'),'历史未正常结束')
    # Preflight the views before the single authoritative state transition.
    views({i:replay(i,ev+[r]) if i==n else book(i) for i in META})
    write(stack,stack.read_bytes()+(enc(r)+'\n').encode())
    f.unlink()
    try:render()
    except Exception as err:raise RuntimeError('事件已保存，请运行 paper render 重建显示') from err
    print('P'+n,'v'+str(r['seq']),r['title'])
def url(item,md=False):
    p=item['path']
    u='../../'+p
    return quote(u,safe='/.-_')
def mdrefs(pool,keys):
    return '　'.join('['+pool[i]['name'].replace(']','\\]')+']('+url(pool[i])+')' for i in keys)
def current(n,group):
    e,p,s=group; name,topic,target,desc=META[n]
    head=e[-1]
    a=[f'# {name}　{topic}',f'{desc}　｜　目标 {target}　｜　记录 v{head["seq"]}　{head["date"]}　｜　[推进栈](history.md) · [原件索引](sources.md) · [论文总览](../index.html)']
    if len(s)<len(HEADS):
        a+=['早期追溯条目。当时没有完整现状快照。',head['title'],head['change'],mdrefs(p,head['refs'])]
    for k,label in HEADS.items():
        if k not in s:continue
        v=s[k];a+=[f"## {label}　{v['status']}",v['body'],f"依据　{mdrefs(p,v['refs'])}　·　第 {v['seq']} 条"]
    return '\n\n'.join(a)+'\n'
def history(n,group):
    e,p,s=group;a=['# '+META[n][0]+'　推进栈','[最新现状](current.md)　[原件索引](sources.md)　按入栈顺序倒排，早期记录为据原件回填。']
    for r in reversed(e):
        a+=[f"## {r['seq']:02}　{r['date']}　{r['title']}",r['change'],mdrefs(p,r['refs'])]
    return '\n\n'.join(a)+'\n'
def source_md(n,group):
    e,p,s=group
    a=['# '+META[n][0]+'　原件索引','[现状](current.md) · [历史](history.md)　摘要为登记时的 SHA-256。']
    for k,v in p.items():a+=[k+'　'+mdrefs(p,[k])+'  \n'+v['path']+'  \n'+v['sha256']]
    return '\n\n'.join(a)+'\n'

esc=html.escape
def linkset(p,keys):
    return ''.join('<a href="'+url(p[k])+'" target="_blank" rel="noopener">'+esc(p[k]['name'])+' ↗</a>' for k in keys)
def frame(title,body,n):
    css=Path(__file__).with_name('style.css').read_text('utf8')
    template='''<!doctype html><html lang="zh-CN"><head><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'"><title>'''+esc(title)+'</title><style>'+css+'</style></head><body class="p'+n+'">'
    return template+body+'<footer>DIGR　/　Paper Scout　 · 　本地工作区</footer></body></html>\n'
def page(n,group):
    e,p,s=group;name,topic,target,desc=map(esc,META[n]);last=e[-1]
    a=['<header><a href="../index.html">←　论文总览</a><span>'+name+'　 /　'+target+'</span></header>',
       '<main><div class="kicker">'+desc+'</div><h1>'+topic+'</h1><div class="stamp">'+last['date']+'　·　第 '+str(len(e))+' 条记录　·　'+esc(s['focus']['status'])+'</div>',
       '<nav><a href="#now">最新现状</a><a href="#past">推进栈　'+str(len(e))+'</a><a href="#docs">原件　'+str(len(p))+'</a></nav>',
       '<div id="now" class="view"><div class="reading">']
    for k,label in HEADS.items():
        v=s[k]
        a+=['<section id="'+k+'"><div class="sub">'+label+'　 /　'+esc(v['status'])+'</div>',
            ''.join('<p>'+esc(t)+'</p>' for t in v['body'].split('\n') if t),
            '<div class="refs">'+linkset(p,v['refs'])+'<a href="#r'+str(v['seq'])+'">记录 '+str(v['seq'])+' →</a></div></section>']
    a+=['</div><aside><b>本篇目录</b>'+''.join('<a href="#'+k+'">'+v+'</a>'for k,v in HEADS.items())+'</aside></div>',
        '<div id="past" class="view"><p class="note">按入栈顺序倒排。早期节点据当时原件回填，旧判断保留当时的适用条件。</p>']
    for r in reversed(e):
        a+=['<article id="r'+str(r['seq'])+'"><div class="sub">'+str(r['seq']).zfill(2)+'　 /　'+r['date']+'</div><h2>'+esc(r['title'])+'</h2><p>'+esc(r['change'])+'</p><div class="refs">'+linkset(p,r['refs'])+'</div></article>']
    a+=['</div><div id="docs" class="view"><p class="note">点击标题可打开本地原件。文件摘要与原路径见 <a href="sources.md">登记表</a>。</p>']
    for k,v in p.items():a+=['<div class="doc"><span>'+esc(k)+'</span>'+linkset(p,[k])+'</div>']
    a+=['''</div></main><script>
function show(){
 const id=location.hash.slice(1)||'now',el=document.getElementById(id);
 const open=(el&&el.closest('.view'))||document.getElementById('now');
 document.querySelectorAll('.view').forEach(v=>v.hidden=v!==open);
 document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('on',a.hash==='#'+open.id));
 if(el&&el!==open) el.scrollIntoView({block:'start'});else window.scrollTo(0,0)
}
addEventListener('hashchange',show);show()
</script>''']
    return frame(name+' · '+META[n][1],''.join(a),n)
def views(books):
    out={};home=['<header><strong>DIGR　 /　论文项目</strong><span>独立档案　·　逐版回查</span></header><main><div class="kicker">研究与写作</div><h1>论文进度</h1><div class="stamp">只展开当前要做的那一篇。每篇的历史、原件与下一步分别维护。</div><div class="grid">']
    for n,g in books.items():
        name,topic,target,desc=map(esc,META[n]);e,p,s=g;root='P'+n+'/'
        out[root+'current.md']=current(n,g);out[root+'history.md']=history(n,g)
        out[root+'sources.md']=source_md(n,g);out[root+'index.html']=page(n,g)
        home+=['<article class="p'+n+'"><div class="sub">'+name+'　/　'+target+'</div><h2><a href="'+root+'index.html">'+topic+'</a></h2><small>'+desc+'</small><p>'+esc(s['focus']['body'])+'</p><div class="stamp">'+e[-1]['date']+'　·　'+esc(s['focus']['status'])+'</div><div class="go"><a href="'+root+'index.html">最新现状 →</a><a href="'+root+'index.html#past">推进栈 '+str(len(e))+'</a></div></article>']
    home+=['</div><div class="refs"><a href="../selection/index.html">查看已构建的候选栈 →</a></div></main>' if clean(ROOT,'selection/index.html',True).is_file() else '</div></main>']
    out['index.html']=frame('论文进度',''.join(home),'0')
    return out
def render(verify=False):
    books={n:book(n)for n in META}
    for k,v in views(books).items():
        if verify:require(path(k).read_bytes()==v.encode(),'显示过期，请执行 paper render '+k)
        else:write(path(k,True),v)
    return books
def check(audit=False):
    for n,(e,p,s) in render(True).items():
        print('P'+n,'v'+str(len(e)),len(s),'项现状',len(p),'份原件',e[-1]['hash'][:12])
        if audit:
            for k,item in p.items():
                require(filehash(src(item['path']))==item['sha256'],'原件发生变化 P'+n+'/'+k+' '+item['path'])
    print(('原件摘要全部一致。' if audit else '原件内容另用 paper audit 检查。'))
def main(argv):
    if argv and argv[0]=='new':
        p=argparse.ArgumentParser(prog='project.py ROOT paper new')
        p.add_argument('number')
        p.add_argument('title')
        p.add_argument('--target',default='待定')
        p.add_argument('--description',default='研究与写作')
        a=p.parse_args(argv[1:])
        with lock():new(a.number,a.title,a.target,a.description)
        return
    ap=argparse.ArgumentParser(prog='project.py ROOT paper',description='独立维护每篇论文的现状与原件。')
    ap.add_argument('action',nargs='?',default='status',choices=['status','show','history','draft','commit','render','check','audit'])
    ap.add_argument('paper',nargs='?',choices=list(META));ap.add_argument('--at',type=int)
    a=ap.parse_args(argv);n=a.paper
    require(a.at is None or a.action=='show','--at 仅用于 show')
    if a.action in ('show','history','draft','commit'):require(n,'请指定已登记的论文编号')
    if a.action in ('show','history'):
        print((current if a.action=='show' else history)(n,book(n,a.at)));return
    if a.action=='status':
        for i,t in META.items():
            if n and n!=i:continue
            e,p,s=book(i)
            print('P'+i,t[1],'v'+str(len(e)),s['focus']['status'],'\n'+s['focus']['body'],'\n'+str(path('P'+i+'/current.md')))
        print('海选工作区见 selection/。');return
    with lock():
        if a.action in ('check','audit'):check(a.action=='audit')
        elif a.action=='render':render()
        elif a.action=='draft':draft(n)
        elif a.action=='commit':commit(n)
