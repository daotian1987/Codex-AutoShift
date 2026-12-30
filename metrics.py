"""The monitor keeps numeric metadata only. Works with the older router log too."""
import os, json, re, time, datetime as dt, threading, tomllib, urllib.parse, http.client
from pathlib import Path
DIR=Path(__file__).resolve().parent
HOME=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
META=HOME/'local_effort_state.json'
EVENTS=DIR/'monitor.json'
LOG=DIR/'desktop-test.txt'
LOCK=threading.Lock()
LEVELS=('minimal','low','medium','high','xhigh','max','ultra','persistent','none')
def level(x):
    return x if x in LEVELS else None
def num(x):
    return x if type(x) is int and x>=0 else None
def event(start,old,new,phase,resp=None,*,transport=None,failure=None):
    try:
        u=(resp or {}).get("usage") or {}
        data=dict(start=start,stamp=time.time(),old=level(old),target=level(new),phase=phase,transport=transport,failure=failure,
                  actual=level(((resp or {}).get("reasoning") or {}).get("effort")),
                  total=num(u.get("total_tokens")),input=num(u.get("input_tokens")),
                  cached=num((u.get("input_tokens_details") or {}).get("cached_tokens")),
                  reasoning=num((u.get("output_tokens_details") or {}).get("reasoning_tokens")))
        with LOCK:
            tmp=EVENTS.with_suffix('.new')
            tmp.write_text(json.dumps(data),encoding="utf8")
            os.replace(tmp,EVENTS)
    except (ValueError,TypeError,OSError,AttributeError):pass
def rate(d):
    n,c=d.get('input'),d.get('cached')
    if not n or c is None or not 0<=c<=n:return None
    return c*100/n
service_v8=False
def health():
    global service_v8
    try:
        cfg=tomllib.loads((HOME/'config.toml').read_text(encoding='utf-8-sig'))
        if cfg.get('model_provider')!='local_effort':return False
        u=urllib.parse.urlsplit(cfg['model_providers']['local_effort']['base_url'])
        if u.hostname!='127.0.0.1' or not u.port:return False
        c=http.client.HTTPConnection('127.0.0.1',u.port,timeout=.6)
        try:
            c.request('GET',u.path+'/health')
            resp=c.getresponse();service_v8=resp.getheader("X-AutoShift-Version")=="8";return resp.status==204 and resp.getheader("X-Local-Effort")=="ok"
        finally:c.close()
    except (KeyError,ValueError,OSError,http.client.HTTPException):return False
def latest():
    if not LOG.exists():return {}
    with LOG.open('rb') as f:
        f.seek(max(0,LOG.stat().st_size-16384))
        lines=f.read().decode('utf8','ignore').splitlines()
    data={};since=0;v6=False
    for l in lines:
        if len(l)<22:continue
        msg=l[20:]
        if not msg.startswith(('Active.','Restored.','effort ','completed effort ','relay error','relay local HTTP','upstream HTTP')):continue
        try:t=dt.datetime.fromisoformat(l[:19]).timestamp()
        except ValueError:continue
        if msg.startswith(('Active.','Restored.')):
            data={};since=t;v6='V6.' in msg or 'V7.' in msg or 'V8.' in msg
        elif msg.startswith('effort '):
            x=msg.split()
            if len(x)==4:data=dict(start=t,stamp=t,old=level(x[1]),target=level(x[3]),phase='pending')
        elif msg.startswith('completed effort ') and data:
            m=re.fullmatch(r'completed effort (\w+) tokens (\d+) reasoning tokens (\d+|None)',msg)
            if m:data.update(stamp=t,actual=level(m[1]),total=int(m[2]),reasoning=int(m[3]) if m[3].isdigit() else None,phase='done')
        elif data and (msg.startswith(('relay error','relay local HTTP')) or re.match('upstream HTTP [45]',msg)):
            data.update(phase='error',stamp=t)
    if (v6 or not since) and EVENTS.exists():
        try:
            d=json.loads(EVENTS.read_text(encoding='utf8'))
            if d['start']>=since:return d
        except (OSError,ValueError,KeyError):pass
    return data
def enrich(data):
    # Match by completion time AND total, never by a potentially ambiguous time alone.
    if not data or data.get('phase')!='done':return data
    day=dt.datetime.fromtimestamp(data['stamp'])
    files=[]
    for offset in (0,1):
        folder=HOME/'sessions'/(day-dt.timedelta(days=offset)).strftime('%Y/%m/%d')
        files.extend(folder.glob('*.jsonl'))
    matches=[]
    for f in sorted(files,reverse=True)[:24]:
        try:
            with f.open('rb') as fp:
                head=json.loads(fp.readline())
                if head.get('payload',{}).get('model_provider')!='local_effort':continue
                n=f.stat().st_size
                if n>4_000_000:fp.seek(n-4_000_000);fp.readline()
                effort=None
                for line in fp:
                    if b'"turn_context"' not in line[:180] and b'"token_count"' not in line[:220]:continue
                    row=json.loads(line);p=row.get('payload',{})
                    if row['type']=='turn_context':effort=level(p.get('effort'))
                    if p.get('type')!='token_count':continue
                    usage=(p.get('info') or {}).get('last_token_usage') or {}
                    if usage.get('total_tokens')!=data.get('total'):continue
                    t=dt.datetime.fromisoformat(row['timestamp']).timestamp()
                    if abs(data['stamp']-t)<4:matches.append((effort,usage))
        except (OSError,ValueError,KeyError,AttributeError):continue
    if len(matches)==1:
        eff,u=matches[0]
        data['client']=eff
        for k,key in [('input','input_tokens'),('cached','cached_input_tokens'),('reasoning','reasoning_output_tokens')]:
            if data.get(k) is None:data[k]=num(u.get(key))
    return data
