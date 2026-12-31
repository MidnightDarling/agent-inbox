"""Local, read-only sources for the three inboxes."""
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
import json, sqlite3, re, time
from app_database import db
import system

HOME = Path.home()
CODEX = HOME / '.codex'
AG = HOME / '.gemini/antigravity/conversation_summaries.db'
CLAUDE = HOME / '.claude/projects'
DESKTOP = system.client_data() / 'Claude/claude-code-sessions'
NAMES = ['GPT','Antigravity','Claude Code','Hermes','Grok','Muse','Claude Duet','Grok Build']
UUID = r'[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}'

def clean(s, n=220):
    s = ' '.join((s or '').split())
    s = re.sub(r'!?\[([^\]]{1,120})\]\([^)]+\)',r'\1',s)
    return s.replace('**','').replace(chr(96),'').lstrip('# >-')[:n]

def stamp(s):
    return datetime.fromisoformat(s).timestamp()

@dataclass(frozen=True)
class Note:
    app:int
    key:str
    target:str
    title:str
    body:str
    at:float
    unread:bool=False

# What a reader that keeps its records in parts says of a part it looked at. The store remembers every part it was
# told of and changes only those a look names: a part a look did not get to keeps what it had.

@dataclass(frozen=True)
class Missed:
    """This part could not be read from `since` on. The store keeps that moment and hands it back, so the part is
    read again from there once it can be, however long that takes and across restarts, while the others go on."""
    part:str
    since:float

@dataclass(frozen=True)
class Read:
    """This part was read. It is known from now on, so that it is missed, not forgotten, if it is ever not there."""
    part:str

@dataclass(frozen=True)
class Gone:
    """This part is no longer to be kept: the store forgets it."""
    part:str

PARTS = (Missed, Read, Gone)

def gpt(since):
    with db(CODEX/'thread_history_1.sqlite') as h, db(CODEX/'state_5.sqlite') as s:
        recent = h.execute("""select thread_id,turn_id,final_agent_item_id,completed_at
             from thread_turns where status='completed' and final_agent_item_id is not null
             and completed_at>=? order by completed_at desc""",(int(since),))
        for tid,turn,item,ts in recent:
            row=s.execute("""select coalesce(nullif(name,''),substr(title,1,96))
                 from threads where id=? and archived=0 and source not like '{%'""",(tid,)).fetchone()
            if not row: continue
            answer=h.execute("""select item_json from thread_items
                  where thread_id=? and turn_id=? and item_id=?""",(tid,turn,item)).fetchone()
            if not answer: continue
            data=json.loads(answer[0])
            if data.get('phase')=='commentary': continue
            yield Note(0,'g:'+turn,tid,clean(row[0],96),clean(data.get('text')),ts)

def antigravity(since):
    with db(AG) as c:
        rows=c.execute("""select conversation_id,title,last_modified_time,last_user_input_step_index,
               step_count,last_user_input_time from conversation_summaries
               where status='CASCADE_RUN_STATUS_IDLE' and not_fully_idle=0 and killed=0
               and nesting_depth=0 order by last_modified_time desc""")
        for tid,title,modified,user,count,user_time in rows:
            ts=stamp(modified)
            if ts<since: continue
            last=c.execute("""select agent_step_byte_offsets,agent_body from conversations_fts
                  where conversation_id=? order by chunk_index desc limit 1""",(tid,)).fetchone()
            if not last or not last[0] or not last[1]: continue
            offsets=json.loads(last[0])
            if not offsets: continue
            step,start=offsets[-1]
            if step<=user or step<count-1: continue
            body=clean(last[1].encode('utf8')[start:].decode('utf8','ignore'))
            if body:
                turn=user_time if user>=0 else str(step)
                yield Note(1,'a:'+tid+':'+turn,tid,clean(title,96),body,ts)

def started_by_another(sid):
    """Whether this Claude was started by another conversation, to do something for it. It is then no conversation of
    the user's: the desktop app does not list it, so it has no title and nowhere to go back to, and the conversation
    that started it tells what came of it."""
    for path in CLAUDE.glob('*/'+sid+'.jsonl'):
        with path.open('rb') as f:
            for line in f:
                if b'"entrypoint"' not in line: continue
                try: return json.loads(line).get('entrypointInherited') is True
                except (ValueError,AttributeError): continue
    return False

def not_conversations(targets):
    """Those of the Claude conversations in the store that are none: earlier versions took them in. One the desktop app
    lists is a conversation, also where its replies were taken in before it was listed."""
    found=set()
    for sid in targets:
        try:
            if re.fullmatch(UUID,sid) and started_by_another(sid): found.add(sid)
        except OSError: continue
    return found-listed() if found else found

def listed():
    """The Claude sessions that the desktop app lists."""
    found=set()
    for path in DESKTOP.glob('*/*/local_*.json'):
        try: found.add(json.loads(path.read_bytes())['cliSessionId'])
        except (ValueError,KeyError,TypeError,OSError): continue
    return found

class Claude:
    def __init__(self):
        self.meta={}
        self.cached={}
        self.offset={}
        self.pending={}
    def look_up(self):
        """Take in the names of the conversations that the desktop app lists."""
        for path in DESKTOP.glob('*/*/local_*.json'):
            try:
                m=path.stat().st_mtime_ns
                if self.cached.get(path)==m: continue
                d=json.loads(path.read_bytes())
                self.meta[d['cliSessionId']]=(d['sessionId'],clean(d.get('title'),96))
                self.cached[path]=m
            except (ValueError,KeyError,OSError): continue
    def scan(self,since):
        if not CLAUDE.is_dir(): raise FileNotFoundError()
        self.look_up()
        paths=[]
        for path in CLAUDE.glob('*/*.jsonl'):
            if not re.fullmatch(UUID,path.stem): continue
            try: st=path.stat()
            except OSError: continue
            if st.st_mtime>=since: paths.append((st.st_mtime,st.st_size,path))
        for _,size,path in sorted(paths,reverse=True):
            offset=self.offset.get(path)
            if offset==size: continue
            if offset is None or offset>size: offset=max(0,size-524288)
            with path.open('rb') as f:
                f.seek(offset)
                while line:=f.readline():
                    if not line.endswith(b'\n'): break
                    offset=f.tell()
                    if b'"assistant"' not in line or b'end_turn' not in line: continue
                    try: d=json.loads(line)
                    except ValueError: continue
                    msg=d.get('message') or {}
                    if d.get('type')!='assistant' or d.get('isSidechain') or msg.get('stop_reason')!='end_turn': continue
                    body=clean(' '.join(a['text'] for a in msg.get('content',[]) if a.get('type')=='text'))
                    if not body or not d.get('timestamp'): continue
                    at=stamp(d['timestamp'])
                    if at<since:continue
                    sid=path.stem
                    key='c:'+sid+':'+(msg.get('id') or d['uuid'])
                    self.pending[key]=(sid,body,at,d.get('entrypoint')=='claude-desktop',Path(d.get('cwd') or '').name,
                        d.get('entrypointInherited') is True)
                self.offset[path]=offset
        for key,(sid,body,at,desktop,folder,inherited) in list(self.pending.items()):
            if desktop and sid not in self.meta and time.time()-at<8: continue
            # Started by another conversation, and not one the desktop app lists: see started_by_another.
            if inherited and sid not in self.meta:
                del self.pending[key]
                continue
            link,title=self.meta.get(sid,(sid,''))
            yield Note(2,key,link,title or folder,body,at)
            del self.pending[key]
    # The store asks this once, with the conversations it holds, and forgets those named in the answer.
    scan.unwanted=not_conversations

# How the keys of GPT's questions begin (questions.py). They stand among its replies.
QUESTION = "q:"

class Store:
    def __init__(self,path):
        # For how many seconds a read reply is held even when its app has a hundred newer ones; None is for good.
        self.hold=0
        self.sifted=set()
        self.c=sqlite3.connect(path,timeout=4)
        try: self.prepare()
        except BaseException:
            # Left open, it would keep its file open until Python tidies up, and the panel tries again every few seconds.
            self.c.close()
            raise
    def prepare(self):
        """Give the history the tables it needs, and bring one of an earlier version up to date."""
        self.c.execute("""create table if not exists notes
            (app integer,k text primary key,target text,title text,body text,at real,unread integer)""")
        self.c.execute("create table if not exists sync(app integer primary key, last real, born real)")
        # The parts of a reader that reads in parts: each one known, and where it has to start again if it was missed.
        self.c.execute("create table if not exists parts(app integer, part text, since real, primary key(app, part))")
        if self.c.execute("pragma user_version").fetchone()[0] == 0:
            # Earlier databases numbered ZCode and Kimi at 3 and 4, with Hermes at 5 and Grok at 6. When the panel starts, more
            # than one connection finds one so, and only one may renumber it: the next would take Hermes and Grok, by then at 3
            # and 4, for the other two and delete them. So each waits for its turn to write, and then looks again.
            with self.c:
                self.c.execute("begin immediate")
                if self.c.execute("pragma user_version").fetchone()[0] == 0:
                    self.c.execute("delete from notes where app in (3, 4) or k like 'z:%' or k like 'k:%'")
                    self.c.execute("delete from sync where app in (3, 4)")
                    self.c.execute("delete from parts where app in (3, 4)")
                    for table in ("notes", "sync", "parts"):
                        self.c.execute(f"update {table} set app = app - 2 where app in (5, 6)")
                    self.c.execute("pragma user_version = 1")
    def items(self,app):
        return [Note(*r) for r in self.c.execute("select * from notes where app=? order by at desc,rowid desc",(app,))]
    def read(self,app,key=None):
        with self.c:
            self.c.execute("update notes set unread=0 where app=? and (? is null or k=?)",(app,key,key))
    def past(self,app,now):
        """The read entries of an app that need be held no longer: the key of each and its conversation."""
        if self.hold is None: return []
        return self.c.execute("""select k,target from notes where app=? and unread=0 and k not in
            (select k from notes where app=? order by at desc limit 100) and at<?""",(app,app,now-max(120,self.hold))).fetchall()
    def drop(self,keys):
        self.c.executemany("delete from notes where k=?",[(key,) for key in keys])
    def sift(self,app,unwanted):
        """The conversations held for an app that its reader no longer wants. Asked once for each app."""
        if unwanted is None or app in self.sifted: return ()
        found=unwanted([t for t, in self.c.execute("select distinct target from notes where app=?",(app,))])
        self.sifted.add(app)
        return found
    def collect(self,app,reader,start):
        now=time.time()
        row=self.c.execute("select last,born from sync where app=?",(app,)).fetchone()
        born=row[1] if row else start
        since=row[0]-120 if row else start-86400*7
        # A reader that reads in parts is told the parts it has read before, and where each one it missed starts again.
        held=dict(self.c.execute("select part,since from parts where app=?",(app,))) if getattr(reader,'parts',False) else None
        found=list(reader(since) if held is None else reader(since,held))
        marks=[n for n in found if isinstance(n,PARTS)]
        entries=sorted((n for n in found if not isinstance(n,PARTS)),key=lambda n:n.at,reverse=True)
        if not row:
            entries=[n for n in entries if n.at>=born]+[n for n in entries if n.at<born][:3]
        elif getattr(reader,'whole',False):
            # This reader hands over all its records hold. What was said before the app was connected was sorted out then.
            entries=[n for n in entries if n.at>=born]
        changed=False
        unwanted=self.sift(app,getattr(reader,'unwanted',None))
        with self.c:
            for target in unwanted:
                changed|=self.c.execute("delete from notes where app=? and target=?",(app,target)).rowcount>0
            for n in entries:
                cur=self.c.execute("insert or ignore into notes values(?,?,?,?,?,?,?)",
                  (app,n.key,n.target,n.title,n.body,n.at,int(n.at>=born)))
                changed|=cur.rowcount>0
            if changed:
                # Whether a question is over only its own reader knows, and it drops them itself.
                self.drop(key for key,_ in self.past(app,now) if not key.startswith(QUESTION))
            if not row or now-row[0]>45 or changed:
                self.c.execute("insert or replace into sync values(?,?,?)",(app,now,born))
            if held is not None:
                for mark in marks:
                    if isinstance(mark,Gone):
                        self.c.execute("delete from parts where app=? and part=?",(app,mark.part))
                    else:
                        self.c.execute("insert or replace into parts values(?,?,?)",(app,mark.part,getattr(mark,'since',None)))
        return changed
