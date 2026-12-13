"""Local durable storage. All mutations are transactional; no network access."""
import contextlib, datetime as dt, hashlib, json, os, pathlib, sqlite3, tempfile, uuid, zipfile

SCHEMA = 1

def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def uid(): return str(uuid.uuid4())

class Store:
    def __init__(self, path):
        self.path=pathlib.Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db=sqlite3.connect(self.path, timeout=5)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        version=self.db.execute('PRAGMA user_version').fetchone()[0]
        if version not in (0,SCHEMA): raise ValueError('Unsupported database version')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL DEFAULT '', body TEXT NOT NULL DEFAULT '', project TEXT NOT NULL DEFAULT '', next_step TEXT NOT NULL DEFAULT '', parent TEXT REFERENCES items(id), base_revision TEXT, cursor INTEGER DEFAULT 0, scroll INTEGER DEFAULT 0, status TEXT DEFAULT 'open', updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS revisions(id TEXT PRIMARY KEY,item TEXT REFERENCES items(id), body TEXT,title TEXT,next_step TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS frames(seq INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT REFERENCES items(id), cursor INTEGER,scroll INTEGER,created TEXT);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,item TEXT REFERENCES items(id),line INTEGER,text TEXT,done INTEGER DEFAULT 0,due TEXT,reminder TEXT,ack INTEGER DEFAULT 0);
        PRAGMA user_version=1;
        ''')
        if self.db.execute('PRAGMA quick_check').fetchone()[0]!='ok': raise ValueError('Database integrity failure')
    @contextlib.contextmanager
    def tx(self):
        with self.db: yield self.db
    def get(self, id): return self.db.execute('SELECT * FROM items WHERE id=?',(id,)).fetchone()
    def items(self, query='', kind=None):
        sql="SELECT * FROM items WHERE status!='deleted'"; args=[]
        if kind: sql+=' AND kind=?'; args.append(kind)
        if query:
            sql+=" AND instr(lower(title||' '||body||' '||project||' '||next_step),lower(?))>0"; args.append(query)
        return self.db.execute(sql+' ORDER BY updated DESC',args).fetchall()
    def setting(self,k,default=None):
        r=self.db.execute('SELECT value FROM settings WHERE key=?',(k,)).fetchone()
        return json.loads(r[0]) if r else default
    def _set(self,k,v): self.db.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,json.dumps(v,ensure_ascii=False)))
    def set(self,k,v):
        with self.tx(): self._set(k,v)
    def _revision(self,id):
        r=self.get(id); rev=uid()
        self.db.execute('INSERT INTO revisions VALUES(?,?,?,?,?,?)',(rev,id,r['body'],r['title'],r['next_step'],now())); return rev
    def _new(self,body='',kind='capture',title='',project='',parent=None,base=None):
        id=uid(); self.db.execute('INSERT INTO items(id,kind,title,body,project,parent,base_revision,updated) VALUES(?,?,?,?,?,?,?,?)',(id,kind,title,body,project,parent,base,now())); self._revision(id); return id
    def create(self,body='',kind='capture',title='',project=''):
        with self.tx():
            id=self._new(body,kind,title,project); self._sync_tasks(id,body); return id
    def import_vscode(self, drafts):
        """Create independent notes atomically; never overwrite existing work."""
        ids, skipped = [], 0
        with self.tx():
            for draft in drafts:
                key = 'vscode-import:' + draft.fingerprint
                if self.setting(key) is not None:
                    skipped += 1
                    continue
                id = self._new(draft.body, 'capture', draft.title, 'VS Code 匯入')
                self._sync_tasks(id, draft.body)
                self._set(key, {'item': id, 'uri': draft.uri, 'source': draft.origin, 'imported_at': now()})
                ids.append(id)
        return ids, skipped

    def save(self,id,body,title,next_step,project,cursor,scroll):
        with self.tx():
            old=self.get(id)
            if old is None: raise ValueError('Missing item')
            changed=(old['body'],old['title'],old['next_step'],old['project'])!=(body,title,next_step,project)
            self.db.execute('UPDATE items SET body=?,title=?,next_step=?,project=?,cursor=?,scroll=?,updated=? WHERE id=?',(body,title,next_step,project,cursor,scroll,now() if changed else old['updated'],id))
            if changed:
                self._revision(id); self._sync_tasks(id,body)
    def activate(self,id):
        with self.tx(): self._set('active',id)
    def _push(self,source):
        if source and self.get(source):
            x=self.get(source); self.db.execute('INSERT INTO frames(item,cursor,scroll,created) VALUES(?,?,?,?)',(source,x['cursor'],x['scroll'],now()))
    def expand(self,id,source):
        with self.tx():
            if source!=id:self._push(source)
            self.db.execute("UPDATE items SET kind='work',updated=? WHERE id=?",(now(),id)); self._set('active',id); self._set('draft',None)
    def branch(self,source,body):
        with self.tx():
            p=self.get(source); base=self._revision(source); id=self._new(body,'branch','',p['project'],source,base); self._sync_tasks(id,body); self._push(source); self._set('active',id); return id
    def frame(self): return self.db.execute('SELECT f.*,i.title,i.body,i.next_step FROM frames f JOIN items i ON i.id=f.item WHERE i.status!=\'deleted\' ORDER BY seq DESC LIMIT 1').fetchone()
    def back(self):
        with self.tx():
            r=self.frame()
            if not r:return None
            self.db.execute('DELETE FROM frames WHERE seq>=?',(r['seq'],)); self.db.execute('UPDATE items SET cursor=?,scroll=? WHERE id=?',(r['cursor'],r['scroll'],r['item'])); self._set('active',r['item']); return r['item']
    def return_conclusion(self,branch,text):
        with self.tx():
            s=self.get(branch); p=self.get(s['parent']) if s['parent'] else None
            if not p:raise ValueError('No source')
            rev=self._revision(branch); marker=f'來源：{branch}'
            digest=hashlib.sha256((branch+'\0'+text).encode()).hexdigest()
            if self.setting('conclusion:'+digest):
                self._set('active',p['id']); return p['id']
            body=p['body']+'\n\n## 支線結論\n'+text+'\n\n'+marker+' / '+rev+'\n'
            self.db.execute('UPDATE items SET body=?,updated=? WHERE id=?',(body,now(),p['id'])); self._revision(p['id']); self._sync_tasks(p['id'],body); self._set('conclusion:'+digest,True); self._set('active',p['id']); f=self.frame()
            if f and f['item']==p['id']:self.db.execute('DELETE FROM frames WHERE seq=?',(f['seq'],))
            return p['id']
    def _sync_tasks(self,id,body):
        import re
        old=list(self.db.execute('SELECT * FROM tasks WHERE item=?',(id,))); used=set()
        fence=None
        for n,line in enumerate(body.splitlines()):
            fm=re.match(r'^\s*(`{3,}|~{3,})',line)
            if fm:
                if fence is None:fence=fm[1][0]
                elif fm[1][0]==fence:fence=None
                continue
            if fence:continue
            m=re.match(r'^\s*[-*+]\s+\[([ xX])\]\s+(.+)$',line)
            if not m:continue
            text=m[2].strip(); done=int(m[1].lower()=='x')
            candidate=next((r for r in old if r['id'] not in used and r['text']==text and r['line']==n),None)
            if not candidate:
                matches=[r for r in old if r['id'] not in used and r['text']==text]
                candidate=matches[0] if len(matches)==1 else None
            if candidate:
                used.add(candidate['id']); self.db.execute('UPDATE tasks SET line=?,done=?,ack=CASE WHEN ?=1 OR done!=? THEN 1 ELSE ack END WHERE id=?',(n,done,done,done,candidate['id']))
            else:self.db.execute('INSERT INTO tasks(id,item,line,text,done) VALUES(?,?,?,?,?)',(uid(),id,n,text,done))
        for r in old:
            if r['id'] not in used:self.db.execute('DELETE FROM tasks WHERE id=?',(r['id'],))
    def tasks(self):return self.db.execute("SELECT t.*,i.title,i.project FROM tasks t JOIN items i ON i.id=t.item WHERE i.status!='deleted' ORDER BY t.done, CASE WHEN due IS NULL THEN 1 ELSE 0 END,due").fetchall()
    def task_schedule(self,id,due,reminder):
        with self.tx():self.db.execute('UPDATE tasks SET due=?,reminder=?,ack=0 WHERE id=?',(due,reminder,id))
    def task_done(self,id):
        with self.tx():
            r=self.db.execute('SELECT * FROM tasks WHERE id=?',(id,)).fetchone(); item=self.get(r['item']); lines=item['body'].splitlines(keepends=True)
            import re
            if r['line']>=len(lines) or not re.match(r'^\s*[-*+]\s+\[[ xX]\]',lines[r['line']]):raise ValueError('Task source changed')
            lines[r['line']]=re.sub(r'\[[ xX]\]','[ ]' if r['done'] else '[x]',lines[r['line']],count=1); body=''.join(lines)
            self.db.execute('UPDATE items SET body=?,updated=? WHERE id=?',(body,now(),r['item'])); self._revision(r['item']);self._sync_tasks(r['item'],body)
    def due(self):return self.db.execute("SELECT t.* FROM tasks t JOIN items i ON i.id=t.item WHERE t.done=0 AND t.ack=0 AND t.reminder IS NOT NULL AND t.reminder<=? AND i.status!='deleted'",(now(),)).fetchall()
    def ack(self,id):
        with self.tx():self.db.execute('UPDATE tasks SET ack=1 WHERE id=?',(id,))
    def revisions(self,id):return self.db.execute('SELECT * FROM revisions WHERE item=? ORDER BY created DESC',(id,)).fetchall()
    def restore_revision(self,id,rev):
        with self.tx():
            r=self.db.execute('SELECT * FROM revisions WHERE id=? AND item=?',(rev,id)).fetchone()
            if not r:raise ValueError('Missing revision')
            self.db.execute('UPDATE items SET body=?,title=?,next_step=?,updated=? WHERE id=?',(r['body'],r['title'],r['next_step'],now(),id));self._revision(id);self._sync_tasks(id,r['body'])
    def delete(self,id):
        with self.tx():self.db.execute("UPDATE items SET status='deleted' WHERE id=?",(id,))
    def recover(self,id):
        with self.tx():self.db.execute("UPDATE items SET status='open' WHERE id=?",(id,))
    def backup(self,dest):
        dest=pathlib.Path(dest); tmp=dest.with_name(dest.name+'.partial')
        with tempfile.TemporaryDirectory() as d:
            snapshot=pathlib.Path(d)/'threadback.db'
            with contextlib.closing(sqlite3.connect(snapshot)) as target:self.db.backup(target); assert target.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            data=snapshot.read_bytes(); manifest={'format':1,'schema':SCHEMA,'created':now(),'sha256':hashlib.sha256(data).hexdigest()}
            try:
                with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('manifest.json',json.dumps(manifest));z.writestr('threadback.db',data)
                with zipfile.ZipFile(tmp) as z:assert z.testzip() is None
                os.replace(tmp,dest)
            finally:tmp.unlink(missing_ok=True)
    @staticmethod
    def restore(src,dest):
        dest=pathlib.Path(dest)
        if dest.exists():raise ValueError('Select a new database path')
        with zipfile.ZipFile(src) as z:
            if sorted(z.namelist())!=['manifest.json','threadback.db']:raise ValueError('Invalid archive')
            if z.getinfo('threadback.db').file_size>2*1024**3:raise ValueError('Archive too large')
            if z.getinfo('manifest.json').file_size>65536:raise ValueError('Invalid manifest')
            manifest=json.loads(z.read('manifest.json'));data=z.read('threadback.db')
            if manifest['format']!=1 or manifest['schema']!=SCHEMA or hashlib.sha256(data).hexdigest()!=manifest['sha256']:raise ValueError('Invalid backup')
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:f.write(data);tmp=pathlib.Path(f.name)
        try:
            with contextlib.closing(sqlite3.connect(tmp)) as db:
                if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA user_version').fetchone()[0]!=SCHEMA or db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Database check failed')
            os.link(tmp,dest)
        finally:tmp.unlink(missing_ok=True)
    def export(self,dest):
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            rows=[dict(r) for r in self.items()]
            for r in rows:z.writestr('notes/'+r['id']+'.md',r['body'])
            z.writestr('metadata.json',json.dumps({'items':rows,'tasks':[dict(r) for r in self.tasks()],'frames':[dict(r) for r in self.db.execute('SELECT * FROM frames')]},ensure_ascii=False,indent=2))
    def close(self):self.db.close()
