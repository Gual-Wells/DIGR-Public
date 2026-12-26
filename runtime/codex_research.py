"""Local DIGR depth references and task-specific research planning."""
from collections.abc import Mapping
AXES = ('N', 'R', 'D', 'V', 'S', 'F')
SCOPES = ('direct', 'focused', 'research')
TIERS = {
    #           N   R  D  V  F  S.n S.r
    'Light':   (2,  1, 1, 1, 1, 1, 0),
    'Less':    (6,  2, 2, 2, 2, 2, 1),
    'Default': (12, 4, 3, 3, 3, 3, 1),
    'More':    (18, 6, 4, 4, 4, 4, 2),
    'Max':     (24, 8, 6, 6, 6, 6, 3),
}


def reference(tier):
    n, r, d, v, f, sn, sr = TIERS[tier]
    return dict(N=n, R=r, D=d, V=v, F=f, S=dict(n=sn, r=sr, t=0, b=0),
                L=4, M=1, C=0, U=0, T=0, B=0)


def text(name, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + ' must be nonempty text')
    return value.strip()


# Profiles describe different opportunities, not labels inferred from words.
# 3 leads, 2 develops, 1 scouts. Main can choose any priority on any axis.
PROFILES = {
    #              N  R  D  V  S  F
    'discovery': (2, 2, 3, 3, 3, 2),
    'diagnosis': (2, 3, 3, 1, 3, 2),
    'construction': (3, 2, 2, 1, 2, 3),
    'argument': (2, 3, 3, 2, 3, 1),
    'creation': (3, 2, 2, 3, 1, 2),
}
PRIORITIES = ('off', 'scout', 'develop', 'lead')
PROMPTS = dict(N='哪项推进会改变交付物？', R='哪条前提变化会推翻整个方案？',
               D='另一个问题表述能否消掉最困难的一步？', V='让陌生领域自行提出问题，保留意外发现。',
               S='哪一项原件或冲突证据会改变决定？', F='寻找可借用的构造、失败案例、弃案和新实现。')


def _amount(level, base, work):
    if level == 0:
        return 0
    amount = (0, max(1, (base + 2) // 3), base, (3 * base + 1) // 2)[level]
    return max(len(work), amount)


def derive(assessment, explicit, fixed, review, exclusions):
    if not isinstance(assessment, Mapping):
        raise ValueError('Explain the actual deliverable and the decision at stake')
    scope = assessment.get('scope', 'research')
    if scope not in SCOPES:
        raise ValueError('Choose direct, focused or research')
    reason = text('basis for the scope', assessment.get('reason'))
    profile = assessment.get('profile', 'discovery')
    if profile not in PROFILES:
        raise ValueError('Unknown research profile')
    boundary = assessment.get('boundary')
    question = {}
    if scope == 'direct':
        # Direct is an opt-in for a bounded change, including in Max. No lexical
        # classifier can establish that a quote actually limits a commission.
        if not isinstance(boundary, Mapping):
            raise ValueError('A direct edit needs its actual boundary quote and observable result')
        quote = text('scope quote', boundary.get('quote'))
        if quote not in review['inputs'][-1]['text']:
            raise ValueError('Use the current user wording for the boundary quote')
        question = {'quote': quote, 'result': text('observable result', boundary.get('result'))}
    else:
        for key in ('question', 'alternative', 'discriminator'):
            question[key] = text(key, assessment.get(key))
        if len(set(question.values())) != len(question):
            raise ValueError('Distinguish the open question, competing answer and discriminating evidence')
    tier = review['preset']
    base = review['reference']
    supplied = assessment.get('axes', {})
    if not isinstance(supplied, Mapping) or set(supplied) - set(AXES):
        raise ValueError('Use N/R/D/V/S/F for work priorities')
    levels = dict(zip(AXES, PROFILES[profile]))
    axes, amounts, hard = {}, {}, {}
    for k in AXES:
        entry = supplied.get(k, {})
        if not isinstance(entry, Mapping) or not isinstance(entry.get('work', []), list):
            raise ValueError('Supply a question list for ' + k)
        work = [text(k, w) for w in entry.get('work', [])]
        if len(set(w.casefold() for w in work)) != len(work):
            raise ValueError('Repeated work on ' + k)
        level = levels[k]
        if scope == 'direct':
            level = int(bool(work) or k == 'N')
        if scope == 'focused':
            level = max(1, level - 1)
        if 'priority' in entry:
            level = PRIORITIES.index(entry['priority'])
        if k in exclusions:
            level = 0
        forced = explicit.get(k) if k != 'S' else explicit.get('S', {}).get('n')
        if k == 'S' and (explicit.get('S', {}).get('r') or explicit.get('S', {}).get('t')):
            level = max(1, level)
        if not level and scope != 'direct' and forced is None and k not in exclusions:
            text('why the question does not arise for ' + k, entry.get('reason'))
        if forced is not None and forced > 0:
            level = max(1, level)
        if forced == 0:
            level = 0
        if level and not work and k == 'S':
            work = [question.get('question', question.get('result'))]
        axes[k] = {'priority': PRIORITIES[level], 'work': work if level else [],
                   'reason': entry.get('reason') or (reason if scope == 'direct' else PROMPTS[k])}
        if k == 'S':
            continue
        if forced is not None:
            hard[k] = forced
        amounts[k] = forced if forced is not None else (
            max(1, len(work)) if level and scope == 'direct' else _amount(level, base[k], work))
    spec = explicit.get('S', {})
    faces = axes['S']['work']
    if len(faces) != len(set(faces)):
        raise ValueError('Use distinct source questions')
    if not faces and (spec.get('r') or spec.get('n') or spec.get('t')):
        raise ValueError('Source rework requires an active source question')
    # Minimum n/r per source only when explicitly supplied. Unequal attention
    # within a single task is intentional.
    priorities = supplied.get('S', {}).get('priorities', {})
    if not isinstance(priorities, Mapping) or set(priorities) - set(faces):
        raise ValueError('Source priority must name a planned question')
    by_face = {}
    for face in faces:
        weight = PRIORITIES.index(priorities.get(face, axes['S']['priority']))
        if not weight:
            raise ValueError('Remove inactive source questions from the work list')
        by_face[face] = {'n': spec.get('n', _amount(weight, base['S']['n'], [])),
                         'r': spec.get('r', base['S']['r'] if weight > 1 else 0)}
    source = {k: max((f[k] for f in by_face.values()), default=0) for k in ('n', 'r')}
    source.update(t=0, b=0)
    source.update(spec)
    hard['S'] = dict(spec)
    amounts.update(S=source, T=explicit.get('T', 0), B=explicit.get('B', 0),
                   L=4, M=fixed['M'])
    if amounts['B'] and 'T' not in explicit or source['b'] and 't' not in spec:
        raise ValueError('Hard clocks need an explicit duration')
    for key, name in (('C', 'review_risk'), ('U', 'intent_ambiguity')):
        finding = assessment.get(name)
        if finding is not None:
            text(name, finding)
        amounts[key] = fixed.get(key, int(bool(finding)))
        axes[key] = {'reason': finding or ('用户指定' if key in fixed else '未提出额外复审问题'),
                     'work': [finding] if finding else []}
    if scope == 'research' and not any(amounts[k] for k in ('D', 'V', 'F')) and not faces:
        if not all(k in hard for k in ('D', 'V', 'F')) or 'n' not in spec:
            raise ValueError('Name an actual avenue of inquiry or establish a bounded task')
    for key in ('M','C','U'):
        if amounts[key]:
            hard[key] = amounts[key]
    return {'preset': tier, 'scope': scope, 'profile': profile, 'reason': reason,
            'decision': question, 'parameters': amounts, 'reference': base, 'assessment': axes,
            'source_faces': faces, 'source_targets': by_face, 'minima': hard,
            'explicit': sorted(set(explicit) | (set(fixed) & {'C', 'U'})),
            'recommendations': {
                'M': 2 if scope == 'research' and profile in ('creation','discovery') and tier in ('More','Max') else 1,
                'U': int(scope == 'research' or bool(amounts['U'])),
                'C': int((scope == 'research' and tier in ('More','Max')) or bool(amounts['C']))},
            'time_basis': 'EXPLICIT_ONLY', 'soft_target': review.get('soft_target'),
            'exclusions': exclusions,
            'challenge': scope == 'research', 'comparison': scope != 'direct'}
