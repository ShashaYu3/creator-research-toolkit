"""Local YouTube topic research. Python 3.10+, stdlib only. Public-data API key only."""
import argparse, csv, datetime as dt, html, json, os, pathlib, sqlite3, threading, tempfile
import urllib.parse, urllib.request, urllib.error, http.server, subprocess, sys, webbrowser
from contextlib import closing
from ui_strings import translate

NAME = 'Creator Research Toolkit'
VERSION = '1.0.0'
PORT = 8766
ADDRESS = f'http://127.0.0.1:{PORT}'
SEARCH_DEFAULT = 100
DETAIL_DEFAULT = 10000
RETENTION_DAYS = 28
POLICY_VERSION = '1.0.0-privacy-1'
REPORT_FIELDS = ('title','channel_title','channel_created_at','subscribers','channel_video_count',
                 'published_at','views','likes','comments','sources','url','captured_at_utc')
EXPORTS = ('report.csv','video_history.csv','channel_history.csv')
ROOT=pathlib.Path(__file__).resolve().parent
DB=ROOT/'research.db'; CONFIG=ROOT/'config.json'; KEY=ROOT/'api_key.txt'; CONSENT=ROOT/'privacy-accepted.txt'
DEFAULT={'keywords':[],'categories':['27','28'],'region_code':'US','relevance_language':'','days_back':30,'max_results_per_source':25,'max_search_requests_per_run':4,'refresh_existing_limit':500}
CATEGORIES={'1':'电影与动画','2':'汽车','10':'音乐','15':'宠物与动物','17':'体育','19':'旅游与活动','20':'游戏','22':'人物与博客','23':'喜剧','24':'娱乐','25':'新闻与政治','26':'生活方式','27':'教育','28':'科学与技术','29':'非营利与公益'}
CATEGORY_EN = dict(zip(CATEGORIES.values(), (
    'Film & Animation','Autos & Vehicles','Music','Pets & Animals','Sports','Travel & Events',
    'Gaming','People & Blogs','Comedy','Entertainment','News & Politics','Howto & Style',
    'Education','Science & Technology','Nonprofits & Activism',
)))
BUSY=threading.Lock()
def utc():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def pacific_day(stamp=None):
    """Convert UTC to the current US Pacific calendar day, including DST on Windows."""
    stamp = stamp or dt.datetime.now(dt.timezone.utc)
    def sunday(month, occurrence, hour):
        first = dt.datetime(stamp.year, month, 1, hour, tzinfo=dt.timezone.utc)
        return first + dt.timedelta(days=(6-first.weekday())%7 + 7*(occurrence-1))
    daylight = sunday(3, 2, 10) <= stamp < sunday(11, 1, 9)
    return (stamp - dt.timedelta(hours=7 if daylight else 8)).date().isoformat()

def quota_today(db):
    return db.execute(
        'SELECT COALESCE(SUM(search_requests),0),COALESCE(SUM(detail_requests),0) '
        'FROM run_quota_days WHERE pacific_day=?', (pacific_day(),)
    ).fetchone()

def config():
    d=DEFAULT.copy()
    if CONFIG.exists():d.update(json.loads(CONFIG.read_text(encoding='utf-8')))
    return d
def connect():
    db=sqlite3.connect(DB,timeout=30);db.execute('PRAGMA busy_timeout=30000');db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA secure_delete=ON')
    db.execute('CREATE TABLE IF NOT EXISTS videos (video_id TEXT PRIMARY KEY,title TEXT,channel_id TEXT,channel_title TEXT,published_at TEXT,views INTEGER,likes INTEGER,comments INTEGER,description TEXT,first_seen TEXT,last_seen TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY,title TEXT,subscribers INTEGER,total_views INTEGER,video_count INTEGER,last_seen TEXT,created_at TEXT)')
    cols={r[1] for r in db.execute('PRAGMA table_info(channels)')}
    if 'created_at' not in cols:db.execute('ALTER TABLE channels ADD COLUMN created_at TEXT')
    db.execute('CREATE TABLE IF NOT EXISTS sightings (video_id TEXT,keyword TEXT,seen_at TEXT,views INTEGER,PRIMARY KEY(video_id,keyword,seen_at))')
    db.execute('CREATE TABLE IF NOT EXISTS runs (at TEXT,search_requests INTEGER,videos_found INTEGER,error TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS video_snapshots (video_id TEXT NOT NULL,captured_at TEXT NOT NULL,views INTEGER,likes INTEGER,comments INTEGER,PRIMARY KEY(video_id,captured_at))')
    db.execute('CREATE INDEX IF NOT EXISTS idx_snap_video ON video_snapshots(video_id,captured_at)')
    db.execute('CREATE TABLE IF NOT EXISTS channel_snapshots (channel_id TEXT NOT NULL,captured_at TEXT NOT NULL,subscribers INTEGER,total_views INTEGER,video_count INTEGER,PRIMARY KEY(channel_id,captured_at))')
    db.execute('CREATE TABLE IF NOT EXISTS discoveries (video_id TEXT NOT NULL,source_type TEXT NOT NULL,source_value TEXT NOT NULL,first_seen TEXT,last_seen TEXT,PRIMARY KEY(video_id,source_type,source_value))')
    db.execute('CREATE TABLE IF NOT EXISTS collection_runs (run_id INTEGER PRIMARY KEY AUTOINCREMENT,started_at TEXT,finished_at TEXT,search_requests INTEGER,detail_requests INTEGER,found INTEGER,refreshed INTEGER,error TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS run_quota_days (run_id INTEGER NOT NULL,pacific_day TEXT NOT NULL,search_requests INTEGER NOT NULL,detail_requests INTEGER NOT NULL,PRIMARY KEY(run_id,pacific_day))')
    db.commit();return db

def accepted():
    return CONSENT.is_file() and CONSENT.read_text(encoding='utf-8').strip()==POLICY_VERSION

def cleanup(db):
    cutoff=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=RETENTION_DAYS)).isoformat(timespec='seconds')
    db.execute('BEGIN IMMEDIATE')
    try:
        expired_api_rows=0
        for table,column in (('video_snapshots','captured_at'),('channel_snapshots','captured_at'),
                             ('sightings','seen_at'),('discoveries','last_seen'),
                             ('videos','last_seen'),('channels','last_seen')):
            expired_api_rows+=db.execute(f"DELETE FROM {table} WHERE {column} IS NULL OR {column}<=?",(cutoff,)).rowcount
        db.execute('DELETE FROM runs WHERE at<=?',(cutoff,))
        db.execute('DELETE FROM run_quota_days WHERE run_id IN (SELECT run_id FROM collection_runs WHERE started_at<=?)',(cutoff,))
        db.execute('DELETE FROM collection_runs WHERE started_at<=?',(cutoff,))
        for name in EXPORTS:
            path=ROOT/name
            if not path.is_file():
                continue
            try:
                with path.open(encoding='utf-8-sig',newline='') as handle:
                    reader=csv.reader(handle)
                    header=tuple(next(reader,()))
                    time_column=header.index('captured_at_utc') if 'captured_at_utc' in header else None
                    invalidate=(time_column is None or (name=='report.csv' and header!=REPORT_FIELDS)
                                or any(len(row)<=time_column or not row[time_column] or row[time_column]<=cutoff
                                       for row in reader))
                if invalidate:
                    path.unlink(missing_ok=True)
            except (OSError,UnicodeError,csv.Error) as error:
                print(f'Retention could not inspect or remove {name}: {error}',file=sys.stderr)
        db.commit()
    except Exception:
        db.rollback()
        raise
    if expired_api_rows:
        db.execute('PRAGMA wal_checkpoint(TRUNCATE)')

def maintenance():
    with closing(connect()) as db:
        cleanup(db)

def require_consent():
    if not accepted():
        raise RuntimeError('Review and accept the terms and privacy policy in the dashboard first / 请先在看板阅读并同意条款及隐私政策。')

def atomic_csv(filename,fields,rows):
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8-sig',newline='',dir=ROOT,delete=False) as handle:
            temp=pathlib.Path(handle.name)
            writer=csv.writer(handle)
            writer.writerow(fields)
            writer.writerows(rows)
        temp.replace(ROOT/filename)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

def request(endpoint,params,key):
    url='https://www.googleapis.com/youtube/v3/'+endpoint+'?'+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={'User-Agent':f'CreatorResearchToolkit/{VERSION}','X-Goog-Api-Key':key})
    try:
        with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'YouTube API HTTP {e.code} ({endpoint})') from None
    except (urllib.error.URLError,TimeoutError):
        raise RuntimeError(f'YouTube API connection failed ({endpoint})') from None
def batches(seq,n=50):
    for i in range(0,len(seq),n):yield seq[i:i+n]
def load_key():
    key=os.environ.get('YOUTUBE_API_KEY','').strip()
    if not key and KEY.exists():
        key=next((line.strip() for line in KEY.read_text(encoding='utf-8-sig').splitlines() if line.strip()),'')
    return key

def collect():
    maintenance()
    require_consent()
    key=load_key()
    if not key:raise RuntimeError('Add a YouTube Data API key to api_key.txt / 请在 api_key.txt 填写 YouTube Data API 密钥。')
    cfg=config();sources=[('keyword',s.strip()) for s in cfg.get('keywords',[]) if s.strip()]+[('category',str(s)) for s in cfg.get('categories',[]) if str(s) in CATEGORIES]
    maxreq=max(1,min(50,int(cfg['max_search_requests_per_run'])));maxresults=max(1,min(250,int(cfg['max_results_per_source'])))
    now=utc();since=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=int(cfg['days_back']))).isoformat().replace('+00:00','Z')
    db=connect();db.execute('INSERT INTO collection_runs (started_at,search_requests,detail_requests,found,refreshed,error) VALUES (?,?,?,?,?,?)',(now,0,0,0,0,''));runid=db.execute('SELECT last_insert_rowid()').fetchone()[0];db.commit()
    search_calls=0;detail_calls=0;found={};discovery=[];error='';refreshed=0
    def fetch(endpoint, params):
        nonlocal search_calls, detail_calls
        is_search = endpoint == 'search'
        search_calls += int(is_search)
        detail_calls += int(not is_search)
        db.execute(
            'INSERT INTO run_quota_days VALUES (?,?,?,?) ON CONFLICT(run_id,pacific_day) DO UPDATE SET '
            'search_requests=search_requests+excluded.search_requests,detail_requests=detail_requests+excluded.detail_requests',
            (runid,pacific_day(),int(is_search),int(not is_search))
        )
        db.execute('UPDATE collection_runs SET search_requests=?,detail_requests=? WHERE run_id=?',
                   (search_calls,detail_calls,runid))
        db.commit()
        return request(endpoint,params,key)
    try:
        # Round-robin sources across runs; all sources visited over multiple days if quota cap is small.
        offset=(db.execute('SELECT COUNT(*) FROM collection_runs').fetchone()[0]-1)*maxreq
        if sources:sources=sources[offset%len(sources):]+sources[:offset%len(sources)]
        for typ,val in sources:
            if search_calls>=maxreq:break
            token=None;remaining=maxresults
            while remaining>0 and search_calls<maxreq:
                p={'part':'snippet','type':'video','order':'date','publishedAfter':since,'maxResults':min(50,remaining)}
                if cfg.get('region_code'):p['regionCode']=cfg['region_code']
                if cfg.get('relevance_language'):p['relevanceLanguage']=cfg['relevance_language']
                if typ=='keyword':p['q']=val
                else:p['videoCategoryId']=val
                if token:p['pageToken']=token
                data=fetch('search',p)
                for item in data.get('items',[]):
                    vid=item.get('id',{}).get('videoId')
                    if vid:found[vid]=1;discovery.append((vid,typ,val))
                remaining-=len(data.get('items',[]));token=data.get('nextPageToken')
                if not token or not data.get('items'):break
        # Refresh previously found videos, even if they no longer appear in recent search results.
        old=[x[0] for x in db.execute('SELECT video_id FROM videos ORDER BY COALESCE(last_seen,first_seen) ASC LIMIT ?', (max(0,int(cfg.get('refresh_existing_limit',500))),))]
        ids=list(dict.fromkeys(list(found)+old))
        channel_ids=set()
        for batch in batches(ids):
            data=fetch('videos',{'part':'snippet,statistics','id':','.join(batch)})
            for item in data.get('items',[]):
                s=item['snippet'];st=item.get('statistics',{});vid=item['id'];cid=s['channelId'];channel_ids.add(cid)
                views=int(st['viewCount']) if 'viewCount' in st else None;likes=int(st['likeCount']) if 'likeCount' in st else None;comments=int(st['commentCount']) if 'commentCount' in st else None
                db.execute('INSERT INTO videos (video_id,title,channel_id,channel_title,published_at,views,likes,comments,description,first_seen,last_seen) VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(video_id) DO UPDATE SET title=excluded.title,channel_id=excluded.channel_id,channel_title=excluded.channel_title,published_at=excluded.published_at,views=excluded.views,likes=excluded.likes,comments=excluded.comments,description=excluded.description,last_seen=excluded.last_seen',(vid,s['title'],cid,s['channelTitle'],s['publishedAt'],views,likes,comments,s.get('description',''),now,now))
                db.execute('INSERT OR IGNORE INTO video_snapshots VALUES (?,?,?,?,?)',(vid,now,views,likes,comments));refreshed+=1
        for batch in batches(sorted(channel_ids)):
            data=fetch('channels',{'part':'snippet,statistics','id':','.join(batch)})
            for item in data.get('items',[]):
                s=item['snippet'];st=item.get('statistics',{});cid=item['id'];subs=None if st.get('hiddenSubscriberCount') or 'subscriberCount' not in st else int(st['subscriberCount']);views=int(st['viewCount']) if 'viewCount' in st else None;n=int(st['videoCount']) if 'videoCount' in st else None
                db.execute('INSERT INTO channels (channel_id,title,subscribers,total_views,video_count,last_seen,created_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(channel_id) DO UPDATE SET title=excluded.title,subscribers=excluded.subscribers,total_views=excluded.total_views,video_count=excluded.video_count,last_seen=excluded.last_seen,created_at=excluded.created_at',(cid,s['title'],subs,views,n,now,s.get('publishedAt')))
                db.execute('INSERT OR IGNORE INTO channel_snapshots VALUES (?,?,?,?,?)',(cid,now,subs,views,n))
        for vid,typ,val in discovery:
            db.execute('INSERT INTO discoveries VALUES (?,?,?,?,?) ON CONFLICT(video_id,source_type,source_value) DO UPDATE SET last_seen=excluded.last_seen',(vid,typ,val,now,now))
            if typ=='keyword':db.execute('INSERT OR IGNORE INTO sightings VALUES (?,?,?,(SELECT views FROM videos WHERE video_id=?))',(vid,val,now,vid))
    except Exception as e:error=str(e);print('ERROR:',error)
    finally:
        db.execute('UPDATE collection_runs SET finished_at=?,search_requests=?,detail_requests=?,found=?,refreshed=?,error=? WHERE run_id=?',(utc(),search_calls,detail_calls,len(found),refreshed,error,runid))
        db.execute('INSERT INTO runs VALUES (?,?,?,?)',(now,search_calls,len(found),error));db.commit();db.close()
    print(f'Run complete: search requests={search_calls}, detail units={detail_calls}, discovered={len(found)}, refreshed={refreshed}')
    if error:raise RuntimeError(error)

def records(db):
    db.row_factory=sqlite3.Row
    rows=[dict(r) for r in db.execute(
        "SELECT v.*,c.subscribers,c.created_at AS channel_created_at,c.video_count AS channel_video_count,c.last_seen AS channel_captured_at "
        "FROM videos v LEFT JOIN channels c ON c.channel_id=v.channel_id ORDER BY v.views DESC, v.video_id"
    )]
    sources={}
    source_times={}
    for vid,typ,value,seen in db.execute('SELECT video_id,source_type,source_value,last_seen FROM discoveries ORDER BY source_type,source_value'):
        if seen: source_times.setdefault(vid,[]).append(seen)
        sources.setdefault(vid,[]).append(('C: '+CATEGORIES.get(value,value)) if typ=='category' else ('K: '+value))
    for r in rows:
        r['sources']=', '.join(sources.get(r['video_id'],[]))
        r['url']='https://www.youtube.com/watch?v='+r['video_id']
        r['captured_at_utc']=min(t for t in [r['last_seen'],r['channel_captured_at'],*source_times.get(r['video_id'],[])] if t)
    return rows

def export():
    maintenance()
    require_consent()
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        rows=records(db)
        atomic_csv('report.csv',REPORT_FIELDS,([row[k] for k in REPORT_FIELDS] for row in rows))
        atomic_csv('video_history.csv',('video_id','captured_at_utc','views','likes','comments'),
                   db.execute('SELECT * FROM video_snapshots ORDER BY video_id,captured_at'))
        atomic_csv('channel_history.csv',('channel_id','captured_at_utc','subscribers','total_views','video_count'),
                   db.execute('SELECT * FROM channel_snapshots ORDER BY channel_id,captured_at'))
    print('Exported report.csv, video_history.csv, channel_history.csv')

def H(x):return html.escape(str('' if x is None else x),quote=True).replace('⟦','&#10214;')
def N(x):return '—' if x is None else f'{x:,}' if isinstance(x,int) else str(x)
CSS='''body{font:14px system-ui,Segoe UI,Arial;max-width:1700px;margin:22px auto;padding:0 24px;background:#f5f7fb;color:#17243b}h1{margin-bottom:4px}h2{margin-top:26px}small,.muted{color:#64748b}a{color:#1655a4;text-decoration:none}a:hover{text-decoration:underline}.cards{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}.card{background:white;border:1px solid #dce4f0;border-radius:10px;padding:14px;min-width:160px}.num{font-size:25px;font-weight:750}form{background:white;padding:14px;border:1px solid #dce4f0;border-radius:10px;margin:14px 0;display:flex;gap:12px;flex-wrap:wrap;align-items:end}label{display:flex;flex-direction:column;gap:5px}input,select,textarea{padding:8px;border:1px solid #b7c5d8;border-radius:6px;font:inherit}textarea{min-width:300px}button{background:#1459a0;color:white;border:0;padding:10px 14px;border-radius:7px;cursor:pointer}.tablewrap{overflow:auto;max-height:65vh;background:white;border:1px solid #dce4f0}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{padding:9px;border-bottom:1px solid #e5eaf3;text-align:left}th{background:#e8eef8;position:sticky;top:0;z-index:1;cursor:pointer}th:hover{background:#d2e2f8}td:first-child{max-width:380px;white-space:normal;min-width:260px}tr:hover td{background:#f2f7ff}.tag{background:#e6edf8;padding:3px 7px;border-radius:5px}.help{background:#fff7e5;padding:10px;border-radius:7px}.tabs a{display:inline-block;margin-right:12px;padding:8px}.tabs .active{font-weight:700;border-bottom:3px solid #1558a9}.small{font-size:12px}.flex{display:flex;gap:16px;flex-wrap:wrap}.full{width:100%}'''
def dashboard(open_browser=False):
    legal_links = ('<a href="/terms">⟦用户条款⟧</a> · <a href="/privacy">⟦隐私政策⟧</a> · '
                   '<a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a> · '
                   '<a href="https://policies.google.com/privacy">Google Privacy Policy</a>')
    allowed_hosts = {f'127.0.0.1:{PORT}',f'localhost:{PORT}'}

    class Handler(http.server.BaseHTTPRequestHandler):
        def language(self):
            chosen=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('lang',[None])[0]
            if chosen in ('en','zh'):return chosen
            return 'zh' if 'crt_lang=zh' in self.headers.get('Cookie','').split('; ') else 'en'
        def log_message(self,*a):pass
        def send(self,s,status=200,typ='text/html; charset=utf-8'):
            language=self.language()
            b=translate(s,language).encode('utf-8') if isinstance(s,str) else s
            self.send_response(status)
            self.send_header('Set-Cookie',f'crt_lang={language}; Path=/; Max-Age=31536000; SameSite=Lax')
            self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
        def do_POST(self):
            if self.headers.get('Host','') not in allowed_hosts:return self.send('Invalid host',403)
            if self.headers.get('Origin') not in (None,ADDRESS):return self.send('⟦无效来源⟧',403)
            if self.headers.get('Content-Length','0').isdigit() and int(self.headers.get('Content-Length','0'))<=12000:
                data=urllib.parse.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode('utf-8'))
            else:return self.send('⟦无效表单⟧',400)
            path=urllib.parse.urlsplit(self.path).path
            if path=='/accept':
                if data.get('accept')!=['yes']:return self.send('⟦请先同意隐私政策和条款。⟧',400)
                CONSENT.write_text(POLICY_VERSION,encoding='utf-8')
                self.send_response(303)
                self.send_header('Location','/')
                self.end_headers()
                return
            if not accepted():return self.send('⟦请先同意隐私政策和条款。⟧',403)
            if path=='/config':
                cfg=config();cfg['keywords']=[x.strip() for x in data.get('keywords',[''])[0].splitlines() if x.strip()][:100]
                cfg['categories']=[x for x in data.get('categories',[]) if x in CATEGORIES]
                for field,lo,hi in [('days_back',1,365),('max_results_per_source',1,250),('max_search_requests_per_run',1,50),('refresh_existing_limit',0,5000)]:
                    try:cfg[field]=max(lo,min(hi,int(data.get(field,[str(cfg[field])])[0])))
                    except ValueError:return self.send('⟦无效数字⟧',400)
                cfg['region_code']=data.get('region_code',['US'])[0].upper()[:2];cfg['relevance_language']=data.get('relevance_language',[''])[0][:10]
                CONFIG.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
                self.send('<meta charset="utf-8"><p>⟦配置已保存。下一次运行 update_now.bat 时生效。⟧</p><a href="/settings">⟦返回设置⟧</a>');return
            if path=='/collect':
                if not load_key():
                    return self.send('⟦API 密钥尚未配置。请在 api_key.txt 中填写后开始采集。⟧',400)
                if not BUSY.acquire(blocking=False):return self.send('⟦已有后台采集正在运行。⟧',409)
                def worker():
                    try:
                        with (ROOT/'last_collect.log').open('w',encoding='utf-8') as f:
                            subprocess.run([sys.executable,str(ROOT/'research.py'),'collect'],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT,timeout=1800)
                    finally:BUSY.release()
                threading.Thread(target=worker,daemon=True).start()
                return self.send('<meta charset="utf-8"><p>⟦已启动后台采集。完成后刷新页面；详情查看 last_collect.log。⟧</p><a href="/">⟦返回看板⟧</a>')
            return self.send('⟦未找到⟧',404)
        def do_GET(self):
            if self.headers.get('Host','') not in allowed_hosts:return self.send('Invalid host',403)
            path=urllib.parse.urlsplit(self.path).path
            if path=='/favicon.ico':return self.send(b'',204)
            if path=='/youtube-attribution.png':
                return self.send((ROOT/'developed-with-youtube.png').read_bytes(),typ='image/png')
            if path in ('/terms','/privacy'):
                lang='zh-CN' if self.language()=='zh' else 'en'
                name=('TERMS' if path=='/terms' else 'PRIVACY')+'.'+lang+'.md'
                document=(ROOT/name).read_text(encoding='utf-8')
                return self.send(f'<meta charset="utf-8"><style>{CSS} pre{{white-space:pre-wrap}}</style>'
                                 f'<nav>{legal_links} · <a href="/">⟦返回看板⟧</a></nav><pre>{H(document)}</pre>')
            if not accepted():
                title=NAME if self.language()=='en' else '创作者研究工具箱'
                return self.send(f'<meta charset="utf-8"><title>{title}</title><style>{CSS}</style>'
                                 f'<h1>{title}</h1><p><a href="?lang=en">English</a> · <a href="?lang=zh">中文</a></p><p>{legal_links}</p>'
                                 '<form action="/accept" method="post"><label>'
                                 '<input type="checkbox" name="accept" value="yes" required>'
                                 '⟦我已阅读并同意用户条款和隐私政策。⟧</label>'
                                 '<button>⟦同意并继续⟧</button></form>')
            if path=='/export':export();return self.send('<meta charset="utf-8">⟦已导出 CSV 到程序目录。⟧<a href="/">⟦返回⟧</a>')
            cfg=config();db=connect();cleanup(db)
            language=self.language()
            title=NAME if language=='en' else '创作者研究工具箱'
            search_used,detail_used=quota_today(db)
            latest=db.execute('SELECT started_at FROM collection_runs ORDER BY run_id DESC LIMIT 1').fetchone()
            nvid=db.execute('SELECT COUNT(*) FROM videos').fetchone()[0];nchan=db.execute('SELECT COUNT(*) FROM channels').fetchone()[0];nsnap=db.execute('SELECT COUNT(*) FROM video_snapshots').fetchone()[0]
            header=f'<!doctype html><html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{CSS}</style><h1>{title}</h1><p class="muted">⟦公开视频研究 · YouTube Data API v3⟧</p><p><a href="https://www.youtube.com/" rel="noopener"><img src="/youtube-attribution.png" alt="Developed with YouTube" style="width:150px;height:auto;vertical-align:middle"></a> · {legal_links}</p><nav class="tabs"><a href="?lang=en">English</a><a href="?lang=zh">中文</a><a href="/">⟦视频分析⟧</a><a href="/settings">⟦采集设置⟧</a><a href="/history">⟦历史曲线⟧</a><a href="/runs">⟦采集记录⟧</a><a href="/export">⟦导出 CSV⟧</a></nav><div class="cards"><div class="card">⟦视频数⟧<div class="num">{nvid:,}</div></div><div class="card">⟦频道数⟧<div class="num">{nchan:,}</div></div><div class="card">⟦视频快照⟧<div class="num">{nsnap:,}</div></div><div class="card">⟦最近采集⟧<div>{H(latest[0][:19]) if latest else "⟦暂无⟧"} UTC</div></div><div class="card">⟦本地配额估算（太平洋时间午夜重置）⟧<br>⟦搜索⟧ {search_used}/{SEARCH_DEFAULT} · ⟦剩余⟧ {max(0,SEARCH_DEFAULT-search_used)}<br>⟦明细⟧ {detail_used}/{DETAIL_DEFAULT} · ⟦剩余⟧ {max(0,DETAIL_DEFAULT-detail_used)}<br><small>⟦仅统计本工具请求，并非 Google Cloud 实时余额。⟧</small></div></div>'
            if path=='/settings':
                cbs=''.join(f'<label style="display:inline-flex;align-items:center;margin:5px"><input type="checkbox" name="categories" value="{id}" {"checked" if id in cfg.get("categories",[]) else ""}> {H(CATEGORY_EN.get(label,label) if language=="en" else label)} ({id})</label>' for id,label in CATEGORIES.items())
                content=f'''<h2>⟦API 采集设置⟧</h2><p class="help">⟦关键词和类别是独立来源；可同时开启。类别搜索使用 YouTube 官方 videoCategoryId，并非整个平台的完整类别数据。更改配置后点击“开始采集”或运行 update_now.bat。多来源超过单次搜索上限时，程序轮换采集。⟧</p><form method="post" action="/config"><label>⟦关键词（每行一个；可留空）⟧<textarea name="keywords" rows="9">{H(chr(10).join(cfg.get('keywords',[])))}</textarea></label><div><b>⟦视频类别⟧</b><div style="max-width:650px">{cbs}</div></div><label>⟦地区代码⟧<input name="region_code" value="{H(cfg.get('region_code','US'))}"></label><label>⟦相关语言（可留空）⟧<input name="relevance_language" value="{H(cfg.get('relevance_language',''))}"></label><label>⟦最近 N 天⟧<input type="number" name="days_back" value="{cfg['days_back']}"></label><label>⟦每来源最多结果⟧<input type="number" name="max_results_per_source" value="{cfg['max_results_per_source']}"></label><label>⟦单次最多搜索请求⟧<input type="number" name="max_search_requests_per_run" value="{cfg['max_search_requests_per_run']}"></label><label>⟦每次刷新已有视频数⟧<input type="number" name="refresh_existing_limit" value="{cfg['refresh_existing_limit']}"></label><button>⟦保存采集配置⟧</button></form><form method="post" action="/collect"><button>⟦立即运行 API 采集⟧</button><span class="muted">⟦保留近 28 天的采集数据。刷新旧视频也消耗明细配额。⟧</span></form>'''
            elif path=='/runs':
                content='<h2>⟦采集日志⟧</h2><div class="tablewrap"><table><tr><th>⟦开始时间 UTC⟧</th><th>⟦结束时间 UTC⟧</th><th>⟦搜索请求⟧</th><th>⟦明细请求⟧</th><th>⟦搜索发现⟧</th><th>⟦刷新视频⟧</th><th>⟦错误⟧</th></tr>'
                for row in db.execute('SELECT started_at,finished_at,search_requests,detail_requests,found,refreshed,error FROM collection_runs ORDER BY run_id DESC LIMIT 100'):content+='<tr>'+''.join('<td>'+H(v)+'</td>' for v in row)+'</tr>'
                content+='</table></div>'
            elif path=='/history':
                ids=db.execute('SELECT video_id,title FROM videos ORDER BY views DESC LIMIT 500').fetchall();qs=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query);vid=qs.get('v',[ids[0][0] if ids else ''])[0]
                choices=''.join(f'<option value="{H(v)}" {"selected" if v==vid else ""}>{H(t[:100])}</option>' for v,t in ids)
                series=[{'at':t,'views':v} for t,v in db.execute('SELECT captured_at,views FROM video_snapshots WHERE video_id=? AND views IS NOT NULL ORDER BY captured_at',(vid,))]
                content=f'<h2>⟦视频播放量历史曲线⟧</h2><form method="get" action="/history"><label>⟦选择视频⟧<select name="v" style="max-width:750px">{choices}</select></label><button>⟦查看曲线⟧</button></form><p class="muted">⟦仅显示近 28 天的播放量原始快照。⟧</p><div class="card"><svg id="chart" width="100%" height="330" viewBox="0 0 1000 330" role="img" aria-label="⟦播放量随采集时间变化⟧"></svg><div id="points"></div></div>'
                content+='''<script>const points='''+json.dumps(series,ensure_ascii=False).replace('<',r'<')+''';const svg=document.getElementById('chart');if(points.length<2){svg.innerHTML='<text x="40" y="160" font-size="22">⟦需要至少两次不同时间的采集才能绘制曲线⟧</text>';}else{const lo=Math.min(...points.map(p=>p.views)),hi=Math.max(...points.map(p=>p.views));const start=Date.parse(points[0].at),end=Date.parse(points.at(-1).at);let coords=points.map(p=>[60+900*(Date.parse(p.at)-start)/Math.max(1,end-start),290-245*(p.views-lo)/Math.max(1,hi-lo)]);svg.innerHTML='<line x1="60" y1="290" x2="970" y2="290" stroke="#888"/><line x1="60" y1="35" x2="60" y2="290" stroke="#888"/><polyline fill="none" stroke="#1766b0" stroke-width="3" points="'+coords.map(p=>p.join(',')).join(' ')+'"/>'+coords.map((p,i)=>'<circle cx="'+p[0]+'" cy="'+p[1]+'" r="4" fill="#1766b0"><title>'+points[i].at+' '+points[i].views.toLocaleString()+'</title></circle>').join('')+'<text x="65" y="25">'+hi.toLocaleString()+' views</text><text x="65" y="315">'+points[0].at.slice(0,10)+'</text><text x="840" y="315">'+points.at(-1).at.slice(0,10)+'</text>';}document.getElementById('points').textContent=points.length+'⟦ 个快照；最新播放量 ⟧'+(points.at(-1)?.views.toLocaleString()||'—')+' views';</script>'''
            else:
                data=records(db)
                if language=='en':
                    for row in data:
                        row['sources']=', '.join('C: '+CATEGORY_EN.get(v[3:],v[3:]) if v.startswith('C: ') else v for v in row['sources'].split(', '))
                content='<h2>⟦视频分析⟧</h2>'
                content+='''<div class="flex"><label>⟦搜索标题/频道/来源⟧<input id="search" placeholder="⟦输入筛选词⟧"></label><label>⟦筛选类型⟧<select id="preset"><option value="all">⟦全部⟧</option><option value="new">⟦新频道（≤365天）⟧</option><option value="small">⟦小频道（≤1万订阅）⟧</option></select></label><label>⟦最低播放量⟧<input id="minviews" type="number" value="0" min="0"></label><label>⟦最大订阅数⟧<input id="maxsubs" type="number" min="0" placeholder="⟦不限⟧"></label><label>⟦频道最大年龄(天)⟧<input id="maxage" type="number" min="0" placeholder="⟦不限⟧"></label><label>⟦只看类别/关键词⟧<select id="src"><option value="">⟦所有来源⟧</option>'''
                srcs=sorted(set(s.strip() for r in data for s in r['sources'].split(', ') if s.strip()))
                content+=''.join(f'<option value="{H(s)}">{H(s)}</option>' for s in srcs)+'</select></label></div>'
                content+='<p class="muted" id="count"></p><div class="tablewrap"><table id="results"><thead><tr>'
                cols=[('title','⟦视频标题⟧'),('channel','⟦频道⟧'),('created','⟦频道创建⟧'),('subs','⟦订阅数⟧'),('videos','⟦频道视频数⟧'),('published','⟦发布时间⟧'),('views','⟦播放量⟧'),('sources','⟦采集来源⟧')]
                content+=''.join(f'<th data-col="{k}">{H(translate(t,self.language()))} ↕</th>' for k,t in cols)+'</tr></thead><tbody>'
                for r in data:
                    attrs={'title':r['title'],'channel':r['channel_title'],'created':r['channel_created_at'],'subs':r['subscribers'],'videos':r['channel_video_count'],'published':r['published_at'],'views':r['views'],'sources':r['sources']}
                    content+='<tr '+ ' '.join('data-'+k+'="'+H(v)+'"' for k,v in attrs.items())+'><td><a href="'+H(r['url'])+'" target="_blank" rel="noopener">'+H(r['title'])+'</a> <a title="⟦历史曲线⟧" href="/history?v='+urllib.parse.quote(r['video_id'])+'">▥</a></td>'
                    content+=''.join('<td>'+H(N(attrs[k]))+'</td>' for k,_ in cols[1:])+'</tr>'
                content+='</tbody></table></div><p class="muted">⟦点击表头可排序；筛选仅作用于本地已收录数据。类别搜索按 YouTube 视频分类进行，无法保证覆盖该类别所有视频。频道创建时间不是频道开始创作时间。⟧</p>'
                content+='''<script>
const table=document.getElementById('results'),body=table.tBodies[0];let sort='views',desc=true;
const numeric=new Set(['subs','videos','views']);
function n(x){const z=Number(x);return x===''?-Infinity:(Number.isFinite(z)?z:-Infinity)}
function withinDays(created,days){return Date.parse(created)>=Date.now()-days*86400000}
function redraw(){let q=document.getElementById('search').value.toLowerCase(),preset=document.getElementById('preset').value,minimum=n(document.getElementById('minviews').value||'0'),maxs=document.getElementById('maxsubs').value,maxa=document.getElementById('maxage').value,src=document.getElementById('src').value;let rows=[...body.rows];rows.sort((a,b)=>{let x=a.dataset[sort]||'',y=b.dataset[sort]||'';let v=numeric.has(sort)?n(x)-n(y):x.localeCompare(y,document.documentElement.lang);return (desc?-1:1)*v});rows.forEach(r=>body.appendChild(r));let count=0;rows.forEach(r=>{let d=r.dataset;let ok=(d.title+' '+d.channel+' '+d.sources).toLowerCase().includes(q)&&n(d.views)>=minimum&&(!maxs||(d.subs!==''&&n(d.subs)<=n(maxs)))&&(!maxa||withinDays(d.created,n(maxa)))&&(!src||d.sources.split(', ').includes(src));if(preset==='new')ok=ok&&withinDays(d.created,365);if(preset==='small')ok=ok&&d.subs!==''&&n(d.subs)<=10000;r.style.display=ok?'':'none';if(ok)count++});document.getElementById('count').textContent='⟦显示 ⟧'+count+' / '+rows.length+'⟦ 条视频；排序：⟧'+sort+(desc?'⟦ 降序⟧':'⟦ 升序⟧')}
document.querySelectorAll('#results th').forEach(th=>th.onclick=()=>{const k=th.dataset.col;desc=sort===k?!desc:true;sort=k;redraw()});['search','preset','minviews','maxsubs','maxage','src'].forEach(id=>document.getElementById(id).addEventListener('input',redraw));redraw();
</script>'''
            db.close();self.send(header+content+'</html>')
    maintenance()
    def maintain_while_open():
        while not stop.wait(300):
            try:
                maintenance()
            except (OSError,sqlite3.Error) as error:
                print('Retention maintenance:',error,file=sys.stderr)
    stop=threading.Event()
    with http.server.ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as server:
        print(f'{NAME} | {ADDRESS}',flush=True)
        if open_browser:
            threading.Thread(target=webbrowser.open,args=(ADDRESS,),daemon=True).start()
        threading.Thread(target=maintain_while_open,daemon=True).start()
        try:
            server.serve_forever()
        finally:
            stop.set()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['collect','export','dashboard']);p.add_argument('--open-browser',action='store_true');args=p.parse_args()
    try:{'collect':collect,'export':export,'dashboard':lambda:dashboard(args.open_browser)}[args.command]()
    except Exception as e:print('ERROR:',e);sys.exit(1)
