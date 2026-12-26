"""DIGR local. All operations are explicit and use only the Python standard library."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).absolute().parents[1]))
from runtime import codex_session
from runtime.codex_profile import classify_invocation
from runtime.codex_research import PROFILES, SCOPES
from runtime.local import ROOT, verify


def parser():
    command = argparse.ArgumentParser(description='DIGR 本地版')
    group = command.add_subparsers(dest='group', required=True)
    profile = group.add_parser('profile').add_subparsers(dest='action', required=True)
    profile.add_parser('check')
    profile.add_parser('help')
    profile.add_parser('classify').add_argument('message')
    task = group.add_parser('task').add_subparsers(dest='action', required=True)
    for name in ('create','supplement','plan','note','begin','end','pause','resume',
                 'cancel','status','history','finish'):
        sub = task.add_parser(name)
        sub.add_argument('--root', required=True)
        if name in ('create','supplement'):
            sub.add_argument('--message', required=True)
        elif name == 'plan':
            sub.add_argument('--scope', choices=SCOPES, required=True)
            sub.add_argument('--profile', choices=tuple(PROFILES), default='discovery')
            sub.add_argument('--reason', required=True)
            for field in ('quote','result','question','alternative','test'):
                sub.add_argument('--'+field)
            sub.add_argument('--face',action='append',dest='faces')
        elif name == 'note':
            sub.add_argument('axis',choices=('N','R','D','V','F','S','SR','C','U','M'))
            for field in ('finding','basis','decision'):
                sub.add_argument('--'+field,required=True)
            sub.add_argument('--face')
        elif name == 'begin':
            sub.add_argument('kind', choices=('WORK','SOURCE'))
        elif name == 'finish':
            sub.add_argument('--conclusion',required=True)
            sub.add_argument('--check',required=True)
            sub.add_argument('--limits', default='')
    return command


def main(argv=None):
    opts = parser().parse_args(argv)
    checked = verify()
    if opts.group == 'profile':
        if opts.action == 'check':
            result = checked
        elif opts.action == 'help':
            print((ROOT/'codex/HELP.md').read_text('utf8'))
            return
        else:
            result = classify_invocation(opts.message)
    elif opts.action == 'create':
        result = codex_session.create(opts.root, checked['pin'], opts.message)
    else:
        readonly = opts.action in ('status','history')
        with codex_session.session(opts.root, checked['pin'], edit=not readonly) as task:
            result = codex_session.apply(task, opts)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError,TypeError,OSError,KeyError,IndexError) as error:
        sys.exit('DIGR · ' + str(error))
