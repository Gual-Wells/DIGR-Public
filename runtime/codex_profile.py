"""Parse local DIGR invocation headers. Invalid declarations never start tasks."""
import math
import re

from .codex_research import TIERS
from .duration import parse_canonical_duration_seconds

_NAMES = {name.casefold(): name for name in TIERS}
_NAMES['standard'] = 'Light'
_PUNCTUATION = str.maketrans('（），＝', '(),=')


def _tokens(text: str) -> list[str]:
    depth, start, result = 0, 0, []
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced parameter group")
        elif char == "," and depth == 0:
            result.append(text[start:i].strip())
            start = i + 1
    if depth:
        raise ValueError("unbalanced parameter group")
    result.append(text[start:].strip())
    if not all(result):
        raise ValueError('空参数')
    return result


def _value(part: str) -> tuple[str, str] | None:
    match = re.fullmatch(r"([A-Za-z]+)\s*(?:=\s*(.+)|\((.*)\))", part)
    return (match[1], (match[2] if match[2] is not None else match[3]).strip()) if match else None


def _duration(value):
    seconds = parse_canonical_duration_seconds(value)
    if not math.isfinite(seconds):
        raise ValueError('时间必须有限')
    return seconds


def _put(fields, key, value):
    if key in fields:
        raise ValueError('参数重复 ' + key)
    fields[key] = value


def _number(key, value):
    if not re.fullmatch('[0-9]+', value):
        raise ValueError(key + ' 需要非负整数')
    num = int(value)
    if key in ('B', 'b', 'C', 'U') and num > 1:
        raise ValueError(key + ' 只接受 0 或 1')
    if (key == 'L' and num != 4) or (key == 'M' and not num):
        raise ValueError('L 只支持 4，M 至少为 1')
    return num


def preferences(header):
    explicit = {}
    options = {}
    for part in _tokens(header) if header.strip() else []:
        pair = _value(part)
        name = pair[1] if pair and pair[0].casefold() == 'preset' else part
        if name.casefold() in _NAMES:
            _put(options, 'preset', _NAMES[name.casefold()])
        elif part == '0':
            _put(options, 'local', True)
        elif not pair:
            raise ValueError('未知参数')
        elif pair[0] == 'S':
            spec = {}
            for item in _tokens(pair[1]):
                sub = _value(item)
                if not sub or sub[0] not in ('n', 'r', 't', 'b'):
                    raise ValueError('S 只接受 n、r、t、b')
                k, v = sub
                _put(spec, k, _duration(v) if k == 't' else _number(k, v))
            _put(explicit, 'S', spec)
        elif pair[0] in tuple('NRDVFLMCUB'):
            _put(explicit, pair[0], _number(*pair))
        elif pair[0] == 'T':
            _put(explicit, 'T', _duration(pair[1]))
        elif pair[0] in ('target', 'min'):
            _put(options, pair[0], _duration(pair[1]))
        elif pair[0] == 'source' and pair[1] in ('off', 'auto'):
            _put(options, 'source', pair[1])
        else:
            raise ValueError('不支持的参数，请查看 DIGR/help')
    if 'min' in options:
        if explicit.get('T', options['min']) != options['min'] or explicit.get('B') == 0:
            raise ValueError('时间约束冲突')
        explicit.update(T=options['min'], B=1)
    if 'target' in options:
        explicit.setdefault('T', options['target'])
    spec = explicit.get('S', {})
    if options.get('source') == 'off':
        if any(spec.values()):
            raise ValueError('来源参数冲突')
        explicit['S'] = {'n': 0}
    if spec.get('n') == 0 and (spec.get('r') or spec.get('t')):
        raise ValueError('来源复查和取材时间需要启用来源')
    if (explicit.get('B') and not explicit.get('T')) or (spec.get('b') and not spec.get('t')):
        raise ValueError('硬下限需要正时长')
    return dict(preset=options.get('preset','Default'), explicit=explicit,
                soft_target=options.get('target'))


def classify_invocation(message):
    text = message.lstrip()
    native = {'classification': 'NATIVE'}
    if text.startswith(('DO:', 'DO：')) and text[3:].strip():
        return dict(native, supplement=text[3:])
    key = next((k for k in ('DIGR', '深度迭代') if text.startswith(k)), None)
    if key is None:
        return native
    tail = text[len(key):].strip()
    if tail == '/help':
        return {'classification':'HELP'}
    invalid = {'classification':'INVALID'}
    if not tail:
        return dict(invalid, reason='没有任务')
    split = re.search('[:：]', tail)
    if not split:
        return dict(invalid, reason='缺少分隔符或任务') if tail.startswith(('(', '（')) else native
    pre = tail[:split.start()].strip().translate(_PUNCTUATION)
    task = tail[split.end():]
    if pre and not pre.startswith('('):
        return native
    if pre and not pre.endswith(')'):
        return dict(invalid, reason='参数括号未闭合')
    if not task.strip() or task.startswith((':', '：')):
        return dict(invalid, reason='请使用一个冒号并填写任务')
    try:
        prefs = preferences(pre[1:-1])
    except ValueError as err:
        return dict(invalid, reason=str(err))
    return {'classification':'EXECUTING', 'task':task, **prefs}
