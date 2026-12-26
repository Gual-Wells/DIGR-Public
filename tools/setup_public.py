"""Create a new project rule file without editing existing rules."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).absolute().parents[1]))
from runtime.local import ROOT, local_path, verify


def rules(mode):
    sections = ['rules/working.md']
    if mode in ('full','runtime'):
        sections += ['codex/PROTOCOL.md','codex/HELP.md']
    if mode in ('full','paper'):
        sections += ['rules/research.md']
    return '\n\n'.join((ROOT/n).read_text('utf8').strip() for n in sections) + '\n'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['rules'])
    cli.add_argument('mode',choices=['full','runtime','paper'])
    cli.add_argument('--out',required=True)
    args = cli.parse_args()
    verify()
    dest = local_path(args.out, output=True)
    if dest.suffix.lower() != '.md':
        raise ValueError('请选择新的 Markdown 文件')
    body = rules(args.mode)
    with dest.open('x',encoding='utf8',newline='\n') as fp:
        fp.write(body)
    print(dest)


if __name__ == '__main__':
    try:
        main()
    except (ValueError,OSError) as err:
        sys.exit(str(err))
