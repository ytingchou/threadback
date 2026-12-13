"""Context management queries and lossless maintenance for the local database."""
import datetime as dt
import json
import zlib


def unpack_body(value):
    if isinstance(value, bytes):
        return zlib.decompress(value).decode('utf-8')
    return value


class ContextFeatures:
    def init_context(self):
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS pinned(item TEXT PRIMARY KEY REFERENCES items(id))')
            self.db.execute('CREATE TABLE IF NOT EXISTS parking(item TEXT PRIMARY KEY REFERENCES items(id), mode TEXT NOT NULL, target TEXT, ready INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL)')
            self.db.execute('CREATE INDEX IF NOT EXISTS idx_items_project_status_updated ON items(project,status,updated DESC)')
            self.db.execute('CREATE INDEX IF NOT EXISTS idx_revisions_item_created ON revisions(item,created DESC)')
            self.db.execute('CREATE INDEX IF NOT EXISTS idx_tasks_item ON tasks(item)')
            self.db.execute('CREATE INDEX IF NOT EXISTS idx_tasks_reminder ON tasks(done,ack,reminder)')
            # FTS is optional on builds that do not ship the trigram tokenizer.
            self.fts = False
            try:
                triggers = self.db.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND name IN ('note_search_insert','note_search_delete','note_search_update')").fetchone()[0]
                existed = self.db.execute("SELECT 1 FROM sqlite_master WHERE name='note_search'").fetchone()
                self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS note_search USING fts5(title,body,project,next_step,content='items',content_rowid='rowid',tokenize='trigram')")
                for suffix, event, statements in (
                    ('insert','INSERT',"INSERT INTO note_search(rowid,title,body,project,next_step) VALUES(new.rowid,new.title,new.body,new.project,new.next_step);"),
                    ('delete','DELETE',"INSERT INTO note_search(note_search,rowid,title,body,project,next_step) VALUES('delete',old.rowid,old.title,old.body,old.project,old.next_step);"),
                    ('update','UPDATE OF title,body,project,next_step',"INSERT INTO note_search(note_search,rowid,title,body,project,next_step) VALUES('delete',old.rowid,old.title,old.body,old.project,old.next_step); INSERT INTO note_search(rowid,title,body,project,next_step) VALUES(new.rowid,new.title,new.body,new.project,new.next_step);")):
                    self.db.execute(f'CREATE TRIGGER IF NOT EXISTS note_search_{suffix} AFTER {event} ON items BEGIN {statements} END')
                if not existed or triggers!=3:self.db.execute("INSERT INTO note_search(note_search) VALUES('rebuild')")
                self.fts=True
            except Exception:
                for suffix in ('insert','delete','update'):self.db.execute(f'DROP TRIGGER IF EXISTS note_search_{suffix}')
            self.db.execute('PRAGMA user_version=2')
        self.db.create_function('revision_text',1,unpack_body)

    def projects(self):
        return [r[0] for r in self.db.execute("SELECT DISTINCT project FROM items WHERE status!='deleted' AND project!='' ORDER BY project COLLATE NOCASE")]

    def summaries(self, query='', project=None, limit=200, include_closed=False):
        # The UI never loads every full note body into memory.
        sql="SELECT i.id,i.kind,i.title,substr(i.body,1,240) AS body,i.project,i.next_step,i.status,i.updated, EXISTS(SELECT 1 FROM pinned p WHERE p.item=i.id) AS pinned FROM items i WHERE i.status!='deleted'"
        args=[]
        if not include_closed and not query:
            sql+=" AND i.status='open' AND NOT EXISTS(SELECT 1 FROM parking p WHERE p.item=i.id)"
        if project is not None:sql+=' AND i.project=?';args.append(project)
        if query:
            if self.fts and len(query)>=3 and '\x00' not in query:
                sql+=' AND i.rowid IN (SELECT rowid FROM note_search WHERE note_search MATCH ?)';args.append('"'+query.replace('"','""')+'"')
            else:
                sql+=" AND instr(lower(i.title||' '||i.body||' '||i.project||' '||i.next_step),lower(?))>0";args.append(query)
        sql+=' ORDER BY pinned DESC,i.updated DESC LIMIT ?';args.append(limit)
        return self.db.execute(sql,args).fetchall()

    def pin(self,id):
        with self.tx():
            if self.db.execute('SELECT 1 FROM pinned WHERE item=?',(id,)).fetchone():
                self.db.execute('DELETE FROM pinned WHERE item=?',(id,));return False
            self.db.execute('INSERT INTO pinned VALUES(?)',(id,));return True

    def frames(self):
        return self.db.execute("SELECT f.*,i.title,substr(i.body,1,240) AS body,i.project,i.next_step FROM frames f JOIN items i ON i.id=f.item WHERE i.status!='deleted' ORDER BY f.seq DESC").fetchall()

    def jump_frame(self, seq):
        with self.tx():
            r=self.db.execute("SELECT f.* FROM frames f JOIN items i ON i.id=f.item WHERE seq=? AND i.status!='deleted'",(seq,)).fetchone()
            if not r:return None
            self.db.execute('DELETE FROM frames WHERE seq=?',(seq,))
            self.db.execute('UPDATE items SET cursor=?,scroll=? WHERE id=?',(r['cursor'],r['scroll'],r['item']))
            self._set('active',r['item']);return r['item']

    def park(self, id, mode, target=None):
        if mode not in ('manual','time','after','project'):raise ValueError('Invalid parking mode')
        if mode!='manual' and not target:raise ValueError('Missing parking target')
        if mode=='time':
            t=dt.datetime.fromisoformat(target)
            if t.tzinfo is None:raise ValueError('Use timezone-aware time')
            target=t.astimezone(dt.timezone.utc).isoformat()
        if mode=='after' and (id==target or not self.get(target)):raise ValueError('Choose another existing work item')
        with self.tx():
            self.db.execute('INSERT INTO parking VALUES(?,?,?,?,?) ON CONFLICT(item) DO UPDATE SET mode=excluded.mode,target=excluded.target,ready=0,created=excluded.created',(id,mode,target,0,dt.datetime.now(dt.timezone.utc).isoformat()))
            if self.setting('active')==id:self._set('active',None)

    def parking_items(self):
        with self.tx():
            self.db.execute("UPDATE parking SET ready=1 WHERE (mode='time' AND target<=?) OR (mode='after' AND target IN (SELECT id FROM items WHERE status='done'))",(dt.datetime.now(dt.timezone.utc).isoformat(),))
        return self.db.execute("SELECT p.*,i.title,substr(i.body,1,240) AS body,i.project,i.next_step FROM parking p JOIN items i ON i.id=p.item WHERE i.status!='deleted' ORDER BY ready DESC,p.created DESC").fetchall()

    def surface_project(self, project):
        if project:
            with self.tx():self.db.execute("UPDATE parking SET ready=1 WHERE mode='project' AND target=?",(project,))

    def unpark(self,id):
        with self.tx():self.db.execute('DELETE FROM parking WHERE item=?',(id,))

    def complete(self,id):
        with self.tx():
            self.db.execute("UPDATE items SET status=CASE WHEN status='done' THEN 'open' ELSE 'done' END WHERE id=? AND status!='deleted'",(id,))

    def branch_tree(self,id):
        # Find the root, then walk the actual immutable parent relations.
        seen=set(); root=id
        while root not in seen:
            seen.add(root);r=self.get(root)
            if not r or not r['parent']:break
            root=r['parent']
        return self.db.execute('''WITH RECURSIVE tree(id,depth,path) AS (SELECT ?,0,? UNION ALL SELECT i.id,t.depth+1,t.path||','||i.id FROM items i JOIN tree t ON i.parent=t.id WHERE instr(t.path,i.id)=0) SELECT i.id,i.parent,i.base_revision,i.title,substr(i.body,1,240) AS body,i.status,i.updated,t.depth FROM tree t JOIN items i ON i.id=t.id ORDER BY t.path''',(root,root)).fetchall()

    def history_matches(self,query,limit=100):
        if not query:return []
        return self.db.execute("SELECT r.id,r.item,r.title,r.created,substr(revision_text(r.body),1,240) AS body FROM revisions r JOIN items i ON i.id=r.item WHERE i.status!='deleted' AND instr(lower(r.title||' '||revision_text(r.body)||' '||r.next_step),lower(?))>0 ORDER BY r.created DESC LIMIT ?",(query,limit)).fetchall()

    def revision_detail(self,id,revision):
        r=self.db.execute('SELECT * FROM revisions WHERE item=? AND id=?',(id,revision)).fetchone()
        if not r:return None
        result=dict(r);result['body']=unpack_body(result['body']);return result

    def compact_history(self, keep=20, batch=250):
        # Compress old content losslessly; never delete versions or break branch references.
        with self.tx():
            rows=self.db.execute('''WITH ranked AS (SELECT id,row_number() OVER(PARTITION BY item ORDER BY created DESC,id DESC) AS rank FROM revisions) SELECT r.id FROM ranked JOIN revisions r USING(id) WHERE rank>? AND typeof(body)='text' AND length(body)>128 LIMIT ?''',(keep,batch)).fetchall()
            count=0
            for r in rows:
                body=self.db.execute('SELECT body FROM revisions WHERE id=?',(r['id'],)).fetchone()[0]
                raw=body.encode('utf-8');compressed=zlib.compress(raw,6)
                self.db.execute('UPDATE revisions SET body=? WHERE id=?',(compressed,r['id']));count+=1
        return count
