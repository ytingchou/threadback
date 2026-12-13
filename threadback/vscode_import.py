"""Read-only VS Code text working-copy recovery and explicit live-export import."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, unquote

MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 100 * 1024 * 1024
SCHEMES = {'file', 'untitled', 'vscode-remote'}

@dataclass(frozen=True)
class Draft:
    uri: str
    title: str
    body: str
    scope: str
    origin: str

    @property
    def fingerprint(self):
        # Separate workspaces may have different Untitled-1 documents.
        data = json.dumps([self.scope, self.uri, self.body], ensure_ascii=False)
        return hashlib.sha256(data.encode('utf-8')).hexdigest()


def default_roots():
    appdata = os.environ.get('APPDATA')
    if not appdata:
        return []
    return [Path(appdata) / name / 'Backups' for name in ('Code', 'Code - Insiders', 'Code - OSS')]


def _plain(path):
    return not path.is_symlink() and not getattr(path, 'is_junction', lambda: False)()


def _title(uri, body):
    parsed = urlsplit(uri)
    name = PurePosixPath(unquote(parsed.path)).name or 'Untitled'
    if parsed.scheme == 'untitled':
        first = next((line.strip() for line in body.splitlines() if line.strip()), '')
        if first:
            return f'{name} · {first[:60]}'
    return name


def parse_backup(data, scope, origin):
    # VS Code writes URI + optional JSON metadata + LF + UTF-8 text.
    header, sep, body_bytes = data.partition(b'\n')
    if not sep or not header or len(header) > 40000:
        raise ValueError('Invalid backup preamble')
    uri, _, metadata = header.decode('utf-8').rstrip('\r').partition(' ')
    parsed = urlsplit(uri)
    if parsed.scheme not in SCHEMES or not parsed.path:
        raise ValueError('Not a supported text editor URI')
    if metadata:
        meta = json.loads(metadata)
        if not isinstance(meta, dict) or meta.get('typeId', ''):
            raise ValueError('Not a standard text working copy')
    body = body_bytes.decode('utf-8')
    if '\x00' in body:
        raise ValueError('Binary content')
    return Draft(uri, _title(uri, body), body, scope, origin)


def scan_backups(roots):
    drafts, issues, seen = [], [], set()
    total = 0
    for supplied in roots:
        root = Path(supplied)
        if (root / 'Backups').is_dir():
            root = root / 'Backups'
        elif (root / 'data' / 'user-data' / 'Backups').is_dir():
            root = root / 'data' / 'user-data' / 'Backups'
        if not root.is_dir() or not _plain(root):
            continue
        # A Backups root, a workspace backup folder, or a scheme folder.
        try:
            dirs = [root] if root.name in SCHEMES else [p for p in root.iterdir() if p.is_dir() and _plain(p)]
            scheme_dirs = [p for d in dirs for p in ([d] if d.name in SCHEMES else d.iterdir()) if p.name in SCHEMES and p.is_dir() and _plain(p)]
        except OSError as e:
            issues.append(f'{root}: {e}'); continue
        for folder in scheme_dirs:
            try:
                files = sorted(folder.iterdir())
            except OSError as e:
                issues.append(f'{folder}: {e}'); continue
            for path in files:
                if not path.is_file() or not _plain(path):
                    continue
                try:
                    canonical = str(path.resolve())
                    if canonical in seen:
                        continue
                    seen.add(canonical)
                    before = path.stat()
                    if before.st_size > MAX_FILE or total + before.st_size > MAX_TOTAL:
                        raise ValueError('Size limit exceeded; try a smaller selection or live export')
                    with path.open('rb') as f:
                        data = f.read(MAX_FILE + 1)
                    after = path.stat()
                    if len(data) > MAX_FILE or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or len(data) != after.st_size:
                        raise ValueError('Backup changed while reading; rescan')
                    total += len(data)
                    # Stable per-workspace identity regardless of which root was selected.
                    scope = 'backup:' + str(folder.parent.resolve())
                    drafts.append(parse_backup(data, scope, canonical))
                except (OSError, ValueError, UnicodeError) as e:
                    issues.append(f'{path.name}: {e}')
    return drafts, issues


def read_live_export(path):
    path = Path(path)
    with path.open('rb') as f:
        data = f.read(MAX_TOTAL + 1)
    if len(data) > MAX_TOTAL:
        raise ValueError('Export exceeds 100 MiB limit')
    payload = json.loads(data.decode('utf-8'))
    if not isinstance(payload, dict) or payload.get('format') != 'threadback-vscode-drafts-v1' or not isinstance(payload.get('drafts'), list):
        raise ValueError('Invalid Threadback VS Code export')
    scope = payload.get('scope')
    if not isinstance(scope, str) or not scope or len(scope) > 4096:
        raise ValueError('Missing VS Code window identity')
    drafts, issues = [], []
    for i, record in enumerate(payload['drafts'], 1):
        try:
            uri, title, body = (record[k] for k in ('uri', 'title', 'body'))
            if not all(isinstance(v, str) for v in (uri, title, body)) or not uri or not title or len(uri) > 16384 or len(title) > 4096 or '\x00' in body or len(body.encode('utf-8')) > MAX_FILE:
                raise ValueError('Invalid text or size limit exceeded')
            drafts.append(Draft(uri, title, body, 'live:' + scope, str(path)))
        except (KeyError, TypeError, ValueError, UnicodeError) as e:
            issues.append(f'Entry {i}: {e}')
    return drafts, issues
