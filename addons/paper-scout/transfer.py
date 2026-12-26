from html import escape as esc
import re

def ingest(entries, refs, ids, methods, r):
 for v in entries:
  key=v['id']
  if not re.fullmatch('M[0-9]{3,}',key) or any(not v[f].strip() for f in ('title','field','use','limit','need')):raise ValueError(key)
  if not v['refs'] or set(v['refs'])-refs.keys() or set(v['targets'])-ids or not all(t.strip()for t in v['targets'].values()):raise ValueError('method links '+key)
  if key in methods and not v.get('change'):raise ValueError('give change reason '+key)
  methods[key]=dict(v,origin=r)

def render(methods,refs,cards,link):
 by={c['id']:[]for c in cards};names={c['id']:c['name']for c in cards}
 md=['# 文献方法与可用条件','[候选列表](index.html)　[查找方法](index.html#methods)','先核对原方法需要的输入和限制，再读各条迁移设想。能否用于新的问题，仍需结合具体条件验证。']
 h=['<details id="methods"><summary><strong>跨领域方法 · '+str(len(methods))+' 条</strong>按工具、适用条件或候选编号查找。迁移设想与原作分开标注。</summary><input type="search" id="methodq" placeholder="例如 抽样、控制、L001" aria-label="搜索方法">']
 for k,v in sorted(methods.items()):
  title=k+'　'+v['title']
  md.append('## '+title+' · '+v['field'])
  h.append('<details class="mechanism" id="'+k+'"><summary><small>'+esc(v['field']+' / '+v['origin'])+'</small><strong>'+esc(title)+'</strong>'+esc(v['use'])+'</summary>')
  for f,t in [('use','可借的做法'),('need','需要的条件'),('limit','失效边界'),('change','修订')]:
   if not v.get(f):continue
   md.append('**'+t+'**　'+v[f])
   if f!='use':h.append('<p><b>'+t+'</b>　'+esc(v[f])+'</p>')
  for p in v['refs']:
   ref=refs[p]
   md.append('原作　'+link(ref,True)+'　'+ref['check'])
   h.append('<p class="paper">原作　'+link(ref)+'　'+esc(ref['check'])+'</p>')
  for i,n in v['targets'].items():
   md.append('迁移设想　['+i+' '+names[i]+'](index.html#'+i+')　'+n)
   h.append('<p>迁移设想　<a href="#'+i+'">'+esc(i+' '+names[i])+'</a>　'+esc(n)+'</p>')
   by[i].append('<p><a href="#'+k+'">'+esc(title)+'</a>　'+esc(n)+'</p>')
  h.append('</details>')
 h.append('</details>')
 return ''.join(h),'\n\n'.join(md),by
