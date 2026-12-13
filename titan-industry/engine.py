import sqlite3, re, unicodedata, json, time, uuid

def normalize(s):
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))))

def tokens(s):
    return set(normalize(s).split())-{'de','du','des','la','le','les','d','en','et','a'}

class Engine:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=30)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS registry(kind TEXT,id TEXT,label TEXT,key TEXT,source TEXT,PRIMARY KEY(kind,id),UNIQUE(kind,key)); CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,payload TEXT,state TEXT DEFAULT 'pending',attempts INTEGER DEFAULT 0,lease REAL,token TEXT,error TEXT);''')
    def reserve(self,kind,id,label,source):
        key=normalize(label)
        if not key or not id: raise ValueError('invalid record')
        with self.db:
            self.db.execute('INSERT INTO registry VALUES(?,?,?,?,?)',(kind,id,label,key,source))
    def candidates(self,kind,label,threshold=.65):
        a=tokens(label); out=[]
        for id,name in self.db.execute('SELECT id,label FROM registry WHERE kind=?',(kind,)):
            b=tokens(name); score=len(a&b)/max(1,len(a|b))
            if score>=threshold or normalize(label)==normalize(name): out.append((id,name,score))
        return sorted(out,key=lambda x:-x[2])
    def enqueue(self,id,payload):
        with self.db: self.db.execute('INSERT INTO queue(id,payload) VALUES(?,?)',(id,json.dumps(payload)))
    def claim(self,seconds=300,max_attempts=3):
        now=time.time(); token=uuid.uuid4().hex
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute("UPDATE queue SET state=CASE WHEN attempts>=? THEN 'failed' ELSE 'pending' END,token=NULL,lease=NULL WHERE state='running' AND lease<=?",(max_attempts,now))
            row=self.db.execute("SELECT id,payload FROM queue WHERE state='pending' AND attempts<? ORDER BY id LIMIT 1",(max_attempts,)).fetchone()
            if not row:return None
            self.db.execute("UPDATE queue SET state='running',attempts=attempts+1,lease=?,token=? WHERE id=?",(now+seconds,token,row[0]))
            return row[0],json.loads(row[1]),token
    def finish(self,id,token,error=None,max_attempts=3):
        with self.db:
            cur=self.db.execute("UPDATE queue SET state=CASE WHEN ? IS NULL THEN 'done' WHEN attempts>=? THEN 'failed' ELSE 'pending' END,error=?,token=NULL,lease=NULL WHERE id=? AND token=? AND state='running' AND lease>?",(error,max_attempts,error,id,token,time.time()))
            if cur.rowcount!=1:raise ValueError('stale claim')
