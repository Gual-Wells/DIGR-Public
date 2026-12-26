"""Paper Scout selection rounds. Python 3.10+, standard library only."""
import sys, json, re, hashlib, stat
from pathlib import Path
from html import escape as esc
from urllib.parse import quote
import ledger
P=None
def require(v,msg):
 if not v:raise ValueError(str(msg))
def safe(rel):
 require(re.fullmatch(r'[a-zA-Z0-9_./-]+',rel) and not rel.startswith('/') and '..' not in rel,rel)
 f=P
 for x in rel.split('/'):
  f=f/x
  try:st=f.lstat()
  except FileNotFoundError:continue
  require(not stat.S_ISLNK(st.st_mode) and not getattr(st,'st_file_attributes',0)&1024,rel)
 return f
def ls(rel,pat):
 return sorted(f.name for f in safe(rel).iterdir() if re.fullmatch(pat,f.name))
def rows(f):return [json.loads(l) for l in f.read_text('utf8').splitlines() if l.strip()]
def load(rel):return json.loads(safe(rel).read_text('utf8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def find(q):
 pattern=re.compile(q,re.I)
 seen=set()
 for r in rounds():
  for k,row in load(r+'/papers.json').items():
   t=row['title']
   if pattern.search(t) and (k,t) not in seen:
    print(r,k,t,row.get('path',''),sep='\\t')
    seen.add((k,t))
 print(len(seen),'matches',file=sys.stderr)
def source(k,v):
 require(re.fullmatch('[A-Za-z0-9_.-]{1,64}',k) and v['title'].strip() and v['check'].strip(),k)
 require(set(v) <= {'title','check','path','read','citation'} and type(v.get('read',False)) is bool,k)
 require(v.get('path') or v.get('citation','').strip(),k+' 缺少本地原件或书目信息')
 if 'path' in v:
  path=ledger.src(v['path'])
  return ledger.filehash(path)
def link(v,md=False):
 title=v['title']
 if not v.get('path'):
  line=title+' · '+v['citation']
  return line if md else '<span>'+esc(line)+'</span>'
 url='../'+quote(v['path'],safe='/.-_')
 if md:return '['+title+']('+url+')'
 return '<a href="'+url+'">'+esc(title)+'</a>'
grades={'A':'一档 · 相对靠前','B':'二档 · 仍有可能','C':'三档 · 依赖条件','D':'四档 · 目前偏低'}
labels=[('why','排序理由'),('activity','研究安排'),('stage','已有进度与证据'),('difficulty','核心困难'),('feasibility','解法可行性'),('prior','同行已经做到什么'),('room','发表空间与风险'),('cost','验证成本与条件'),('test','能改变判断的验证'),('stop','降档依据')]
def rounds():
 return sorted(ls('.',r'r\d+[a-z]?'),key=lambda x:(int(re.match(r'r(\d+)',x)[1]),x))
def modern(r):return int(re.match(r'r(\d+)',r)[1])>=1
def order(a):
 seen=set();nums={};out=[]
 for c in sorted(a,key=lambda x:(x['tier'],x['position'],x['id'])):
  t,p=c['tier'],c['position'];u=(t,p)
  require(t in grades and type(p) is int and ((p>0 and u not in seen) if t<'C' else p==0),('position',c['id']))
  seen.add(u)
  out.append(dict(c,rank=nums.setdefault(u,len(out)+1)))
 return out
def draft(r):
 require(re.fullmatch(r'r\d{2,}[a-z]?',r) and modern(r) and r==rounds()[-1] and not safe(r+'/manifest.json').exists(),'只能改动最新的未封存轮次')
 return safe(r+'/candidates.jsonl')
def write_cards(f,a):
 body=''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n'for x in order(a))
 tmp=safe(f.parent.name+'/candidates.next')
 with tmp.open('x',encoding='utf8',newline='')as h:h.write(body)
 tmp.replace(f)
def move(r,k,t,pos,why):
 f=draft(r);a=rows(f)
 require(t in grades and why.strip() and sum(c['id']==k for c in a)==1,'编号、分档或理由无效')
 for c in a:
  if c['id']==k:c.update(tier=t,position=int(pos),why=why.strip())
 write_cards(f,a)
def display(*ks):
 r=next(x for x in reversed(rounds()) if safe(x+'/manifest.json').is_file())
 a={c['id']:c for c in rows(safe(r+'/candidates.jsonl'))}
 require(ks and all(k in a for k in ks),'编号无效')
 print(r,' | '.join(grades[a[k]['tier']]+' '+k+' '+a[k]['name'] for k in ks))
 for field,label in [('question','问题')]+labels+[('related','关联'),('refs','材料')]:
  print(label,' | '.join(k+' '+(a[k][field] if isinstance(a[k][field],str) else ' '.join(a[k][field]))for k in ks))
 if len(ks)>1:print('共同材料',' '.join(sorted(set.intersection(*(set(a[k]['refs'])for k in ks))))or '无')
def create(r):
 require(re.fullmatch('r[0-9]{2,}[a-z]?',r),r)
 prev=rounds()[-1] if rounds() else None
 require(modern(r) and (not prev or safe(prev+'/manifest.json').is_file() and (int(re.match(r'r(\d+)',r)[1]),r)>(int(re.match(r'r(\d+)',prev)[1]),prev)),'先封存上一轮，再开新轮')
 a=safe(r);a.mkdir()
 for f,t in [('queries.jsonl',''),('papers.json','{}'),('candidates.jsonl',safe(prev+'/candidates.jsonl').read_text('utf8') if prev else ''),('notes.md','# '+r+'\n'),('round.json',json.dumps(dict(date='',summary='',next='',scope=''),indent=2))]:
  (a/f).write_text(t,'utf8')
def build(check):
 batches=sorted(ls('.',r'r\d+[a-z]?'),key=lambda x:(int(re.match(r'r(\d+)',x)[1]),x))
 import transfer
 methods={};pending=[]
 require(batches,'先创建并填写 r01')
 files=['README.md']
 refs={};latest={};history=[];qs=set();versions={}
 readings={}

 for r in batches:
  src=[r+'/'+f for f in ('round.json','queries.jsonl','papers.json','candidates.jsonl','notes.md')]
  files.extend(src[:5])
  info=load(src[0]);require(all(info.get(k) for k in ('date','summary','next','scope')),r)
  for s in rows(safe(src[1])):require(s['topic'] and isinstance(s['hits'],list),s);qs.add(s['q'])
  originals={}
  for k,v in load(src[2]).items():
   digest=source(k,v)
   if digest:originals['evidence:'+k]=digest
   require(k not in refs or refs[k]==v,'来源有变更，请使用新编号 '+k);refs[k]=v
  a=rows(safe(src[3])); ids={c['id'] for c in a}
  require(a and len(ids)==len(a) and set(latest)<=ids,'carry all candidates including holds')
  if safe(r+'/methods.json').is_file():
   path=r+'/methods.json';files.append(path);src.append(path)
   transfer.ingest(load(path),refs,ids,methods,r)
  if modern(r):
   require(order(a)==a,'中途缺列、重复位置或名次有误 '+r)
   for c in a:
    k=c['id']
    require('paused' not in c and 'reason' not in c and set(c['related'])<=ids-{k} and isinstance(c['related'],list),k)
    require(all(isinstance(c.get(f),str) and c[f].strip()for f,_ in labels),k)
    require(k not in latest or c['name']==latest[k]['name'] or c.get('rename_note'),k+' 改题需说明')
  else:
   ranked=[c for c in a if not c.get('paused')]
   require(sorted(c['rank'] for c in ranked)==list(range(1,len(ranked)+1)),r)
   for c in a:
    if c.get('paused'):require(c['id'] in latest and c['rank'] is None and c.get('reason'),c['id'])
  for c in a:
   require(isinstance(c['refs'],list) and len(c['refs'])==len(set(c['refs'])), '来源列表错误')
   k=c['id'];require(re.fullmatch(r'L\d{3,}',k) and c['tier'] in grades and set(c['refs'])<=refs.keys(),k)
   require(all(c.get(f)for f in 'name question prior room stage cost test stop refs'.split()),k)
   if c!=latest.get(k):
    detail=('旧页未排位' if c.get('paused') else c['tier']+' · '+('并列' if modern(r) and c['tier']>'B' else str(c['rank'])))
    versions.setdefault(k,[]).append((r,detail,c.get('why',c['stage']),c['stage']))
   latest[k]=c
  reading=safe(r+'/notes.md').read_text('utf8')
  readings[r]=r+'/notes.md'
  history.append('## '+r+'　'+info['date']+'\n\n'+info['summary']+'\n\n'+info['scope']+'\n\n[判断与依据]('+readings[r]+')　[完整排序]('+r+'/candidates.jsonl)　[检索]('+r+'/queries.jsonl)　[题录]('+r+'/papers.json)')
  sig=r+'/manifest.json';files.append(sig)
  m={s:sha(safe(s).read_bytes()) for s in src}
  m.update(originals)
  if not check and not safe(sig).exists():pending.append((sig,m))
  else:require(m==load(sig),r+' changed; append corrections via a new batch')
 a=order(list(latest.values()))
 require(a and all(c['rank']==latest[c['id']]['rank'] for c in a),'全栈顺序')
 count=sum(bool(v.get('read')) for v in refs.values())
 scope=f'{len(qs)} 种检索式 · 已登记 {len(refs)} 项来源 · 其中 {count} 项标为已读'
 note='同一题名可能有多个版本。发表情况以实际查阅的版本为准。'
 ranking='A、B 两档依次排序。C、D 两档各自并列，按编号查看。候选的优先级和是否正在推进分别记录。'
 counts={g:sum(c['tier']==g for c in a) for g in grades}
 census='　'.join(grades[g].split()[0]+' '+str(counts[g]) for g in grades)
 md=['# 论文候选与依据',info['date']+'　'+info['summary'],'[对比候选](index.html)　[逐轮记录](history.md)　[本轮分析]('+readings[r]+')',ranking,census+'　合计 '+str(len(a)),scope+'。'+note,'下一步　'+info['next']]
 h=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'"><title>论文选题</title><style>'+style+'</style><main>',
 '<nav><a href="../papers/index.html">← 论文项目</a><span>'+esc(info['date'])+'　/　'+r.upper()+'</span></nav><h1>论文选题</h1><p>'+esc(info['summary'])+'</p><p class="meta">'+esc(ranking)+'</p><p><b>'+census+'　共 '+str(len(a))+' 条</b>　<a href="#notes">本轮证据与推导</a>　<a href="history.md">历轮记录</a></p><p><b>下一步　</b>'+esc(info['next'])+'</p>']
 method_html,method_md,bridges=transfer.render(methods,refs,a,link)
 md.insert(3,'[跨领域方法与迁移边界](methods.md)　·　'+str(len(methods))+' 条')
 h.append(method_html)
 opts=''.join('<option value="'+c['id']+'">'+c['id']+'　'+esc(c['name'])+'</option>'for c in a)
 h.append('<details id="compare"><summary><strong>并排比较两条候选</strong>各自的进度、困难、方法、成本和共同文献</summary><div class="pair"><select id="left" aria-label="左侧候选">'+opts+'</select><select id="right" aria-label="右侧候选">'+opts+'</select></div><div id="result" class="tablebox" aria-live="polite"></div></details>')
 h.append('<div class="tools"><input id="q" placeholder="题名、问题、方法、编号" aria-label="检索"><select id="t" aria-label="档次"><option value="">全部档次</option>'+''.join(f'<option value="{g}">{grades[g]} · {counts[g]}</option>'for g in grades)+'</select><select id="state" aria-label="研究安排"><option value="">全部安排</option>'+''.join('<option>'+esc(x)+'</option>'for x in sorted({c['activity']for c in a}))+'</select><span id="n"></span></div>')
 by_source={}
 for c in a:
  for ref in c['refs']:by_source.setdefault(ref,[]).append(c['id'])
 for g,label in grades.items():
  md.append('## '+label+'　'+str(counts[g])+' 条')
  if not counts[g]:md.append('当前空缺。')
  for c in [z for z in a if z['tier']==g]:
   k=c['id'];rank=str(c['rank']) if g<'C' else '档内并列'
   title=label+'　'+rank+'　/　'+k+'　·　'+c['activity']
   md.append(('### '+rank+'　'if g<'C' else '')+'['+k+'　'+c['name']+'](index.html#'+k+')　'+c['activity']+'　'+c['why'])
   if g<'C':md.extend(['**进度**　'+c['stage'],'**困难**　'+c['difficulty'],'**可行性**　'+c['feasibility'],'**发表空间**　'+c['room'],'**验证代价**　'+c['cost'],'**改判依据**　'+c['test']])
   h.append(f'<details id="{k}" data-g="{g}" data-state="{esc(c["activity"])}" data-refs="{esc(" ".join(c["refs"]))}"><summary><small>{esc(title)}</small><strong>{esc(c["name"])}</strong>{esc(c["why"])}</summary><dl>')
   for field,caption in [('question','研究问题')]+labels:
    h.append('<dt>'+caption+'</dt><dd>'+esc(c[field])+'</dd>')
   h.append('<dt>可借的方法</dt><dd>'+(''.join(bridges[k])or '暂未关联')+'</dd>')
   links='　'.join('<a href="#'+q+'">'+q+'</a>' for q in c['related'])
   h.append('<dt>相关问题</dt><dd>'+links+'</dd><dt>原文与核查范围</dt><dd>')
   for ref in c['refs']:
    v=refs[ref]
    back='　'.join('<a href="#'+j+'">'+j+'</a>' for j in by_source[ref] if j!=k)
    h.append('<p class="paper" data-ref="'+esc(ref)+'">'+link(v)+'　'+esc(ref)+' · '+esc(v['check'])+('　同源 '+back if back else '')+'</p>')
   h.append('</dd><dt>排序与进度沿革</dt><dd>')
   for rr,tag,why,st in reversed(versions[k]):
    h.append('<p class="paper"><a href="'+readings[rr]+'">'+rr+'</a> · '+esc(tag)+'　'+esc(why)+(('　'+esc(st))if why!=st else '')+'</p>')
   h.append('</dd></dl><button type="button" data-pick="'+k+'">以此题为左栏比较</button></details>')
 h.append('<details id="notes"><summary><strong>本轮研究与取舍</strong>'+scope+'<br>'+note+'</summary>')
 in_table=False
 for line in reading.splitlines():
  if line.startswith('|') and line.endswith('|'):
   cells=[cell.strip() for cell in line[1:-1].split('|')]
   if all(re.fullmatch(r':?-+:?',cell)for cell in cells):continue
   if not in_table:
    h.append('<div class="tablebox"><table><thead><tr>'+''.join('<th scope="col">'+esc(cell)+'</th>'for cell in cells)+'</tr></thead><tbody>')
    in_table=True
   else:h.append('<tr>'+''.join('<td>'+esc(cell)+'</td>'for cell in cells)+'</tr>')
   continue
  if in_table:
   h.append('</tbody></table></div>')
   in_table=False
  if not line.strip():continue
  tag='h2' if line.startswith('#') else 'p'
  line=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',esc(line.lstrip('# ')))
  h.append('<'+tag+'>'+line+'</'+tag+'>')
 if in_table:h.append('</tbody></table></div>')
 h.append('</details>')
 h.append('<details id="sources"><summary><strong>从来源反查候选</strong>可按题名和编号查找，同一份材料可能支撑多条不同判断。</summary><input type="search" id="srcq" aria-label="过滤题录" placeholder="筛选题录和关联编号">')
 for ref in sorted(refs):
  v=refs[ref];links='　'.join('<a href="#'+j+'">'+j+'</a>'for j in by_source.get(ref,[]))
  h.append('<p class="paper">'+esc(ref)+'　'+link(v)+'　'+(links or '未直接挂接')+'</p>')
 h.append('</details>')
 h.append('<h2>复盘与原始记录</h2><p><a href="history.md">推进历史</a>　<a href="README.md">续接与维护</a></p>')
 for b in reversed(batches):
  h.append('<p>'+b+'　'+ '　'.join('<a href="'+b+'/'+f+'">'+label+'</a>' for f,label in [(readings[b].split('/')[-1],'判断与推导'),('queries.jsonl','检索式'),('papers.json','原文目录'),('candidates.jsonl','候选快照')])+'</p>')
 h.append('</main><script>'+script+'</script></html>')
 generated={'methods.md':method_md,'index.html':'\n'.join(h),'current.md':'\n\n'.join(md),'history.md':'\n\n'.join(reversed(history))}
 generated['files.txt']='\n'.join(sorted(files+list(generated)))
 for sig,m in pending:
  with safe(sig).open('x',encoding='utf8') as h:json.dump(m,h,indent=2)
 for f,t in generated.items():
  b=(t+'\n').encode()
  if check:require(safe(f).read_bytes()==b,'outdated '+f)
  else:safe(f).write_bytes(b)
 print(scope,len(a),'candidates',len(files),'source files')
style="""
.tablebox{overflow-x:auto;margin:16px 0 24px}.tablebox table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.55}.tablebox th,.tablebox td{padding:10px 12px;text-align:left;border-bottom:1px solid #a1aca950;min-width:72px;vertical-align:top}.tablebox th{border-top:2px solid currentColor}.tablebox th:first-child{min-width:132px}
*{box-sizing:border-box}body{margin:0;background:#f5f4ef;color:#152e31;font:16px/1.72 system-ui,"Microsoft YaHei",sans-serif}main{max-width:940px;padding:36px 5% 80px;margin:auto}nav,.tools{display:flex;justify-content:space-between;align-items:center;gap:10px}nav,small,.meta,.paper{font-size:14px;color:#4a6265}a{color:#006965;text-underline-offset:4px}h1{font:700 clamp(28px,5vw,46px) serif;margin:.8em 0 .3em}.tools{position:sticky;top:0;background:#f5f4ef;padding:12px 0;flex-wrap:wrap}input,select{font:inherit;padding:9px;background:white;border:1px solid #9dadaa;border-radius:5px;min-width:0}input{flex:1 1 230px}details{background:white;border-top:2px solid #246b69;margin:14px 0;padding:16px 22px}details[data-g=B]{border-color:#ac7a38}details[data-g=C]{border-color:#99a4a2}summary{cursor:pointer}strong{display:block;font-size:20px;margin:6px 0}dt{font-weight:bold;color:#235753;margin-top:12px}dd{margin:2px 0}.paper{margin:5px 0}details[open] summary{border-bottom:1px solid #cddad9;padding-bottom:16px}details{scroll-margin-top:130px}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;margin-top:16px}.pair select{width:100%}details[data-g=D]{border-color:#c4c3be}#result table{table-layout:fixed;min-width:630px}#result th:first-child{width:120px}#result td{overflow-wrap:anywhere}button{font:inherit;background:#126662;color:white;border:0;border-radius:5px;padding:6px 12px;cursor:pointer}.tools{z-index:5}.tools select{max-width:100%}@media(max-width:620px){.pair{grid-template-columns:minmax(0,1fr)}.tools{position:static}details{scroll-margin-top:10px;padding:12px}.tools select{font-size:14px}}
"""
script=r"""
const $=id=>document.getElementById(id), cards=[...document.querySelectorAll('details[data-g]')];
const words=cards.map(c=>c.textContent.toLowerCase());
function show(){
 const term=$('q').value.trim().toLowerCase();let n=0;
 cards.forEach((d,i)=>{d.hidden=!!(($('t').value&&d.dataset.g!=$('t').value)||($('state').value&&d.dataset.state!=$('state').value)||!words[i].includes(term));if(!d.hidden)n++});
 $('n').textContent=n+' / '+cards.length
}
function pair(){
 const [a,b]=[$($('left').value),$($('right').value)],box=$('result');box.replaceChildren();
 if(!a||!b||a===b){box.textContent='请从另一栏选一条不同的问题。';return}
 const tab=document.createElement('table');
 function row(label,left,right,head=false){
   const tr=tab.insertRow();for(const [i,v] of [label,left,right].entries()){
     const td=document.createElement(!i||head?'th':'td');if(v instanceof Node)td.append(v.cloneNode(true));else td.textContent=v;tr.append(td)
   }
 }
 row('候选',a.querySelector('small').textContent,b.querySelector('small').textContent,true);
 row('题名',a.querySelector('strong').textContent,b.querySelector('strong').textContent);
 const common=[...a.querySelectorAll('[data-ref]')].filter(p=>b.dataset.refs.split(' ').includes(p.dataset.ref)).map(p=>p.querySelector('a,span').textContent);
 row('共同来源',common.join('、')||'题录无直接重合','同一来源也可能支持不同判断');
 const x=a.querySelectorAll('dd'),y=b.querySelectorAll('dd');
 const cells=c=>new Map([...c.querySelectorAll('dt')].map(p=>[p.textContent,p.nextElementSibling]));
  const A=cells(a),B=cells(b);
  for(const key of new Set([...A.keys(),...B.keys()]))row(key,A.get(key)||'—',B.get(key)||'—');
  box.append(tab);
}
function jump(){
 const d=$(location.hash.slice(1));if(!d||d.tagName!=='DETAILS')return;
 if(d.classList.contains('mechanism')){$('methods').open=true;$('methodq').value='';filterMethods()}
 if(d.hidden){$('q').value=$('t').value=$('state').value='';show()}
 d.open=true;d.scrollIntoView()
}
$('right').selectedIndex=cards.length>1?1:0;$('left').onchange=$('right').onchange=pair;
$('compare').addEventListener('toggle',()=>{if($('compare').open)pair()});
$('state').onchange=$('t').onchange=$('q').oninput=show;
document.querySelectorAll('[data-pick]').forEach(btn=>btn.onclick=()=>{
 $('left').value=btn.dataset.pick;if(cards.length>1&&$('right').value===btn.dataset.pick)$('right').selectedIndex=$('left').selectedIndex===0?1:0;
 $('compare').open=true;pair();location.hash='compare';jump()
});
$('srcq').oninput=function(){for(const p of $('sources').querySelectorAll('p'))p.hidden=!p.textContent.toLowerCase().includes(this.value.trim().toLowerCase())};
function filterMethods(){
 const s=$('methodq').value.trim().toLowerCase();
 for(const el of document.querySelectorAll('.mechanism'))el.hidden=!el.textContent.toLowerCase().includes(s)
}
$('methodq').oninput=filterMethods;
addEventListener('hashchange',jump);show();jump()
"""
def main(root,argv):
 global P
 P=root
 cmd=argv[0] if argv else 'check'
 args=argv[1:]
 if cmd=='find' and len(args)==1:find(args[0])
 elif cmd=='new' and len(args)==1:create(args[0])
 elif cmd in ('build','check') and not args:build(cmd=='check')
 elif cmd in ('show','compare') and args:display(*args)
 elif cmd=='move' and len(args)==5:move(*args)
 elif cmd=='sort' and len(args)==1:
  f=draft(args[0]);write_cards(f,rows(f))
 else:raise ValueError('check | build | new r01 | move r01 L001 B 15 WHY | sort r01 | show ID | compare ID ID | find REGEX')
