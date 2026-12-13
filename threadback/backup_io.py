"""Bounded-memory database backups verified before publication and restoration."""
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zipfile

MAX_SIZE = 2 * 1024**3
CHUNK = 1024 * 1024


def digest_file(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(CHUNK),b''):h.update(block)
    return h.hexdigest()


def check_db(path, schema):
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA user_version').fetchone()[0]!=schema or db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Database check failed')


def extract_verified(src, dest, schemas):
    with zipfile.ZipFile(src) as z:
        if sorted(z.namelist())!=['manifest.json','threadback.db']:raise ValueError('Invalid archive')
        if z.getinfo('threadback.db').file_size>MAX_SIZE or z.getinfo('manifest.json').file_size>65536:raise ValueError('Archive too large')
        manifest=json.loads(z.read('manifest.json'))
        if manifest.get('format')!=1 or manifest.get('schema') not in schemas:raise ValueError('Unsupported backup version')
        h=hashlib.sha256();total=0
        with z.open('threadback.db') as f, open(dest,'wb') as out:
            for block in iter(lambda:f.read(CHUNK),b''):
                total+=len(block)
                if total>MAX_SIZE:raise ValueError('Archive too large')
                h.update(block);out.write(block)
            out.flush();os.fsync(out.fileno())
        if h.hexdigest()!=manifest.get('sha256'):raise ValueError('Backup checksum mismatch')
    check_db(dest,manifest['schema']);return manifest


def verify_backup(src, schemas):
    with tempfile.TemporaryDirectory() as d:return extract_verified(src,Path(d)/'verified.db',schemas)


def create_backup(db,dest,schema):
    dest=Path(dest).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        snapshot=Path(d)/'threadback.db'
        with contextlib.closing(sqlite3.connect(snapshot)) as target:
            db.backup(target);target.execute('VACUUM')
        check_db(snapshot,schema)
        if snapshot.stat().st_size>MAX_SIZE:raise ValueError('Database exceeds backup size limit')
        manifest={'format':1,'schema':schema,'created':dt.datetime.now(dt.timezone.utc).isoformat(),'sha256':digest_file(snapshot)}
        fd,name=tempfile.mkstemp(dir=dest.parent,suffix='.partial');os.close(fd);tmp=Path(name)
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('manifest.json',json.dumps(manifest));z.write(snapshot,'threadback.db')
            verify_backup(tmp,(schema,))
            with open(tmp,'r+b') as f:f.flush();os.fsync(f.fileno())
            os.replace(tmp,dest)
        finally:tmp.unlink(missing_ok=True)


def restore_backup(src,dest,schemas):
    dest=Path(dest).resolve()
    if dest.exists():raise ValueError('Select a new database path')
    dest.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=dest.parent,suffix='.partial');os.close(fd);temp=Path(name)
    try:
        extract_verified(src,temp,schemas)
        # Hard link atomically creates a new file without overwriting an existing database.
        os.link(temp,dest)
    finally:temp.unlink(missing_ok=True)
