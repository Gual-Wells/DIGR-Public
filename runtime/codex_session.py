"""One continuous line of work in an explicit local folder."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import os
import time

from .codex_profile import classify_invocation
from .codex_research import derive, reference, text
from .codex_visits import summarize_visits
from .local import local_path


def _encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(',', ':')).encode()


def _save(root, task):
    data = _encode({'task':task, 'digest':sha256(_encode(task)).hexdigest()})
    tmp = root / 'task.next'
    with tmp.open('xb') as fp:
        fp.write(data + b'\n')
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(tmp, root / 'task.json')


def _read(root, pin):
    envelope = json.loads(local_path(root / 'task.json').read_bytes())
    task = envelope['task']
    if sha256(_encode(task)).hexdigest() != envelope['digest']:
        raise ValueError('任务记录已变化，请检查原文件')
    if pin != task['pin']:
        raise ValueError('请用建立任务时的本地版本继续')
    return task


def create(directory, pin, message):
    call = classify_invocation(message)
    if call['classification'] != 'EXECUTING':
        raise ValueError(call.get('reason', '没有正式任务'))
    root = local_path(directory, output=True)
    record = dict(pin=pin, state='ACTIVE', inputs=[message], call=call, plan=None,
                  entries=[], visits=[], active=None, history=[], result=None)
    root.mkdir(parents=True, exist_ok=False)
    _save(root, record)
    return status(record)


@contextmanager
def session(directory, pin, *, edit):
    root = local_path(directory, output=True)
    if not edit:
        yield _read(root, pin)
        return
    lock = root / '.editing'
    lock.touch(exist_ok=False)
    try:
        record = _read(root, pin)
        yield record
        _save(root, record)
    finally:
        lock.unlink()


def _plan(task, opts):
    call = task['call']
    user = call['explicit']
    fixed = {'M':user.get('M', 1)}
    fixed.update({k:user[k] for k in ('C','U') if k in user})
    review = dict(preset=call['preset'], reference=reference(call['preset']),
                  inputs=[dict(text=t) for t in task['inputs']], soft_target=call['soft_target'])
    assessment = dict(scope=opts.scope, profile=opts.profile, reason=opts.reason)
    if opts.scope == 'direct':
        if not opts.quote or not opts.result:
            raise ValueError('限定任务须给出原话片段和可观察的交付结果')
        assessment['boundary'] = dict(quote=opts.quote, result=opts.result)
    else:
        assessment.update(question=opts.question, alternative=opts.alternative,
                          discriminator=opts.test)
    if opts.faces:
        if user.get('S',{}).get('n') == 0:
            raise ValueError('当前任务已关闭取材')
        assessment['axes'] = {'S':{'work':opts.faces}}
    if opts.scope == 'research':
        if 'C' not in user:
            assessment['review_risk'] = '核对最强异议对当前结论的影响'
        if 'U' not in user:
            assessment['intent_ambiguity'] = '检查任务理解中自行补入的假设'
    return derive(assessment, user, fixed, review, {})


def _visit(task, category=None):
    if category is not None:
        if task['active']:
            raise ValueError('请先结束当前计时段')
        if category == 'SOURCE' and not task['plan']['source_faces']:
            raise ValueError('需要启用取材')
        event = 'BEGIN'
    else:
        category = task['active']
        if not category:
            raise ValueError('没有正在计时的工作')
        event = 'END'
    task['visits'].append(dict(schema_version=1, event_id=str(len(task['visits']) + 1),
                               run_id='task', actor_id='Main', line_id='Main',
                               event=event, category=category, at_ns=time.time_ns()))
    task['active'] = category if event == 'BEGIN' else None


def _add(task, opts):
    plan = task['plan']
    axis = opts.axis
    if axis in ('S','SR'):
        faces = plan['source_faces']
        if opts.face is None and len(faces) == 1:
            opts.face = faces[0]
        if opts.face not in faces:
            raise ValueError('请指定计划中的来源问题')
        if axis == 'SR' and not any(e['axis']=='S' and e['face']==opts.face for e in task['entries']):
            raise ValueError('先登记实际查阅的原件')
    elif opts.face is not None:
        raise ValueError('仅来源记录接受 --face')
    if axis in ('C','U') and not plan['parameters'][axis]:
        raise ValueError('本任务没有启用该项复核')
    if task['call']['explicit'].get(axis) == 0:
        raise ValueError('该项已明确关闭')
    entry = dict(axis=axis, finding=text('finding',opts.finding),
                 basis=text('basis',opts.basis), decision=text('decision',opts.decision),
                 face=opts.face)
    for prev in task['entries']:
        if prev['axis']==axis and prev['face']==opts.face:
            if entry['finding']==prev['finding'] or (axis in ('S','F') and entry['basis']==prev['basis']):
                raise ValueError('重复记录不能计作新工作')
    task['entries'].append(entry)


def status(task):
    counts = Counter(e['axis'] for e in task['entries'])
    totals = summarize_visits(task['visits'], run_id='task')
    clock = dict(T=totals['T_closed_seconds'], t=totals['t_closed_seconds'],
                 active=task['active'], gaps=len(totals['gaps']))
    missing = {}
    plan = task['plan']
    if not plan:
        missing['plan'] = 1
    else:
        required = plan['minima']
        for key, value in required.items():
            if key != 'S' and counts[key] < value:
                missing[key] = value - counts[key]
        for face in plan['source_faces']:
            for axis, field in [('S','n'), ('SR','r')]:
                minimum = required['S'].get(field, 0)
                done = sum(e['axis']==axis and e['face']==face for e in task['entries'])
                if done < minimum:
                    missing[axis+' / '+face] = minimum - done
        p = plan['parameters']
        for value, limit, key in [(p['T'], p['B'], 'T'),(p['S']['t'], p['S']['b'], 't')]:
            if limit and value > clock[key]:
                missing[key + '_seconds'] = value - clock[key]
        if task['active']:
            missing['end'] = 1
    return dict(state=task['state'], inputs=task['inputs'], pin=task['pin'],
                preset=task['call']['preset'], explicit=task['call']['explicit'],
                plan=plan, counts=dict(counts), clock=clock, missing=missing,
                last=task['entries'][-1] if task['entries'] else None, result=task['result'])


def apply(task, opts):
    action = opts.action
    if action == 'status':
        return status(task)
    if action == 'history':
        return {k:task[k] for k in ('inputs','history','entries','visits','result')}
    if task['state'] in ('CANCELLED','FINISHED'):
        raise ValueError('任务已关闭')
    if action == 'cancel':
        task['state'] = 'CANCELLED'
        task['active'] = None
    elif action == 'resume':
        if task['state'] != 'PAUSED':
            raise ValueError('任务未暂停')
        task['state'] = 'ACTIVE'
    elif task['state'] != 'ACTIVE':
        raise ValueError('任务已暂停')
    elif action == 'pause':
        task['active'] = None
        task['state'] = 'PAUSED'
    elif action == 'supplement':
        update = classify_invocation(opts.message)
        if not update.get('supplement'):
            raise ValueError('需要 DO 补充消息')
        task['inputs'].append(opts.message)
        task['plan'] = None
        task['entries'] = []
        task['active'] = None
    elif action == 'plan':
        if task['active']:
            raise ValueError('请先结束当前计时段')
        task['plan'] = _plan(task, opts)
        task['entries'] = []
    elif not task['plan']:
        raise ValueError('先按当前委托登记计划')
    elif action == 'note':
        _add(task, opts)
    elif action == 'begin':
        _visit(task, opts.kind)
    elif action == 'end':
        _visit(task)
    elif action == 'finish':
        missing = status(task)['missing']
        if missing:
            raise ValueError('仍缺 ' + json.dumps(missing, ensure_ascii=False))
        task['result'] = dict(conclusion=text('conclusion', opts.conclusion),
                              check=text('check',opts.check), limits=opts.limits)
        task['state'] = 'FINISHED'
    else:
        raise ValueError('未知动作')
    item = dict(action=action, at_ns=time.time_ns(), revision=len(task['inputs']))
    if action == 'plan':
        item['plan'] = task['plan']
    if action == 'note':
        item['entry'] = task['entries'][-1]
    task['history'].append(item)
    return status(task)
