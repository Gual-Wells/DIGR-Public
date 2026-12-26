"""Source checks and paths shared by the local command line."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).absolute().parents[1]


def local_path(value, *, output=False):
    name = os.fspath(value)
    if name.startswith(('//', '\\\\')) or not name.strip():
        raise ValueError('只接受本地路径')
    path = Path(os.path.abspath(name))
    if output and path.is_relative_to(ROOT):
        raise ValueError('请在源码仓库之外保存自己的工作')
    for item in [*reversed(path.parents), path]:
        try:
            info = item.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise ValueError('路径经过重定向')
        if item == path and not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise ValueError('只接受普通目录或文件')
    return path


def verify():
    raw = local_path(ROOT / 'codex/manifest.json').read_bytes()
    manifest = json.loads(raw)
    version = local_path(ROOT / 'codex/VERSION').read_text('utf8').strip()
    if manifest['version'] != version or not manifest['files']:
        raise ValueError('本地版本不一致')
    for name, expected in manifest['files'].items():
        if Path(name).anchor or ':' in name or chr(92) in name:
            raise ValueError('无效的清单路径')
        candidate = ROOT / name
        if not candidate.is_relative_to(ROOT) or '..' in candidate.parts:
            raise ValueError('无效的清单路径')
        if sha256(local_path(candidate).read_bytes()).hexdigest() != expected:
            raise ValueError('文件与本地清单不符 ' + name)
    return dict(version=version, pin=version+'@'+sha256(raw).hexdigest(),
                files=len(manifest['files']), status='LOCAL_FILE_INTEGRITY')
