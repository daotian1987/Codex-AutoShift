import os,sys,json,threading,subprocess,shutil,time,re,secrets,ssl,http.client,socket,tomllib,io
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
CFG=HOME/"config.toml"
HOST="chatgpt.com"
last={}
import builtins
import continuity as link
def print(*args,**kwargs):
    builtins.print(*args,**kwargs)
    if not ("--enable" in sys.argv or "--restore" in sys.argv):return
    line=" ".join(map(str,args))
    if not re.fullmatch(r"(?:transport (?:proxy 9676|direct) (?:ready|failed [A-Za-z]+)|Loopback [A-Za-z 0-9]+|Desktop [A-Za-z ]+|effort (?:low|medium|high|xhigh|max|ultra|persistent|None) -> (?:low|medium|high|xhigh|max|ultra|persistent|None)|completed effort (?:low|medium|high|xhigh|max|ultra|persistent|None) tokens (?:\d+|None) reasoning tokens (?:\d+|None)|(?:upstream HTTP|model catalog GET) \d{3}|relay received POST|relay local HTTP \d{3} [a-zA-Z ]+|relay error [A-Za-z]+|Active\..*|Restored\..*|No active test configuration\.)",line):return
    try:
        with (ROOT/"desktop-test.txt").open("a",encoding="utf8") as log:
            log.write(time.strftime("%Y-%m-%d %H:%M:%S ")+line+"\n")
    except OSError:builtins.print("Unable to save desktop-test.txt")
def diagnostic(stage,error):
    # Never print raw server bodies, headers, prompts, paths, or arbitrary stderr.
    obj=error if isinstance(error,dict) else {}
    msg=str(obj.get("message",error))+" "+str(obj.get("additionalDetails") or "")
    info=obj.get("codexErrorInfo")
    if isinstance(info,dict):info=next(iter(info),None)
    tags=[str(x) for x in (obj.get("code"),info) if x is not None and re.fullmatch(r"[-a-zA-Z0-9_]{1,42}",str(x))]
    for phrase in ("workspace routing discovery failed","workspace routing","failed to refresh","token expired","unauthorized","invalid_grant","not logged in","forbidden","authentication","login required","model not found","not supported","unsupported","invalid request","invalid_request_error","invalid model","rate limit","quota","timed out","timeout","dns","failed to lookup","certificate","tls","proxy","connection refused","connection reset","connection closed","error sending request","stream disconnected","failed to connect","network","access is denied","permission denied","invalid response","failed to parse","websocket","http error","context window","usage limit","missing required parameter","missing bearer","invalid token","invalid_api_key","model_not_found","127.0.0.1"):
        if phrase in msg.lower():tags.append(phrase)
    for label,num in re.findall(r'(?i)(os error|winerror|httpstatuscode|status(?: code)?|HTTP(?:/\d\.\d)?)["\s:=]+(\d{1,6})\b',json.dumps(error,default=str)):
        tags.append(label+"="+num)
    if tags or stage!="stderr":print(stage, " | ".join(dict.fromkeys(tags)) or "unclassified; raw message withheld",flush=True)
def relay_failure(server,reason):
    server.stage=reason
    print("relay",reason,flush=True)

from policy import classify as choose,decide,bounded,preferences,LEVELS,messages
def xmodels():
    try:
        models=json.loads((HOME/"models_cache.json").read_text(encoding="utf-8-sig"))["models"]
        return {m["slug"] for m in models if any(e["effort"]=="xhigh" for e in m.get("supported_reasoning_levels",[]))}
    except (ValueError,OSError,KeyError,TypeError):return set()
SUPPORTED=xmodels()
def route(body,key,custom=False):
    old=(body.get("reasoning") or {}).get("effort")
    new=decide(body,key,old,body.get("model") in SUPPORTED)
    if custom and old in LEVELS and messages(body):
        new=bounded(new,body.get("model") in SUPPORTED,preferences())
    if new!=old:body["reasoning"]["effort"]=new
    return old,new

def local_proxy():
    """Only use Tyty's known HTTP CONNECT listener owned by mihomo."""
    system=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"
    def read(name,*args):
        return subprocess.check_output([str(system/name),*args],timeout=2,
            creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.DEVNULL)
    try:
        lines=read("netstat.exe","-ano","-p","TCP").splitlines()
        owners={p[4] for line in lines if len(p:=line.split())==5 and
                p[1]==b"127.0.0.1:9676" and p[2]==b"0.0.0.0:0" and p[3]==b"LISTENING"}
        if not owners:return None
        tasks=read("tasklist.exe","/fi","imagename eq mihomo.exe","/fo","csv","/nh")
        if owners.intersection(re.findall(rb'"mihomo\.exe","(\d+)"',tasks,re.I)):
            return 9676
    except (OSError,subprocess.SubprocessError):
        pass
    return None

def connect_upstream():
    # No headers, body or account credentials are sent during failover.
    ctx=ssl.create_default_context()
    port=local_proxy()
    for attempt in range(2):
        if attempt:
            time.sleep(0.5)
            port=local_proxy()
        for candidate in ([port,None] if port else [None]):
            label=f"proxy {candidate}" if candidate else "direct"
            client=http.client.HTTPSConnection("127.0.0.1" if candidate else HOST,
                    candidate or 443,timeout=6,context=ctx)
            try:
                if candidate:client.set_tunnel(HOST,443)
                client.connect()
                client.sock.settimeout(120)
                print("transport",label,"ready",flush=True)
                return client,label
            except (OSError,http.client.HTTPException) as exc:
                client.close()
                print("transport",label,"failed",type(exc).__name__,flush=True)
                if attempt and not candidate:raise

class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    def server_bind(self):
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'): self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
    def handle_error(self,*args):print("request aborted",flush=True)
class Relay(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send_error(self,code,message=None,explain=None):
        relay_failure(self.server,"local HTTP "+str(code)+" "+self.server.stage)
        super().send_error(code)
    def do_GET(self):
        if self.path in (self.server.prefix+"/health","/local-effort-health"):
            self.send_response(204);self.send_header("X-Local-Effort","ok");self.send_header("X-AutoShift-Version","8");self.end_headers();return
        if (self.path.partition("?")[0]==self.server.prefix+"/responses"
                and self.headers.get("Upgrade","").lower()=="websocket"):
            # The built-in provider probes WebSocket before falling back to SSE.
            self.send_response(426)
            self.send_header("Content-Length","0")
            self.end_headers()
            return
        # Only return the existing model list, never cache identity or headers.
        if self.path.partition("?")[0]!=self.server.prefix+"/models" or self.headers.get("Origin"):
            status,data=404,b'{}'
        elif not self.headers.get("Authorization","").startswith("Bearer "):
            status,data=401,b'{}'
        else:
            try:
                models=json.loads((HOME/"models_cache.json").read_text(encoding="utf-8-sig"))["models"]
                if not isinstance(models,list) or not models:raise ValueError()
                status,data=200,json.dumps({"models":models},ensure_ascii=False).encode()
            except (OSError,ValueError,KeyError,TypeError):
                status,data=503,b'{}'
        print("model catalog GET",status,flush=True)
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)
    def do_POST(self):
        self.server.stage="received POST"
        print("relay received POST",flush=True)
        path=self.path.partition("?")[0]
        compact=path==self.server.prefix+"/responses/compact"
        if not compact and path!=self.server.prefix+"/responses":
            self.server.stage="unexpected path";self.send_error(404);return
        if self.headers.get("Origin"):
            self.server.stage="browser origin denied";self.send_error(403);return
        if not self.headers.get("Authorization","").startswith("Bearer "):
            self.server.stage="missing bearer";self.send_error(401);return
        self.server.stage="reading body"
        sent=False;started=time.time();finished=False;old=new=None
        conn=None;transport=None;failure="request"
        try:
            if self.headers.get("Transfer-Encoding"):
                self.server.stage="unsupported transfer encoding";self.send_error(411);return
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=32*1024*1024:self.send_error(413);return
            data=self.rfile.read(n)
            enc=self.headers.get("Content-Encoding","identity")
            if enc=="zstd":
                import zstandard
                with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)) as f:data=f.read(33554433)
                if len(data)>33554432:self.send_error(413);return
            elif enc!="identity":self.server.stage="unsupported content encoding";self.send_error(415);return
            self.server.stage="decoding JSON"
            body=json.loads(data)
            direct=compact or (self.server.stable and link.mode()=="direct")
            if direct:
                old=new=(body.get("reasoning") or {}).get("effort")
            else:
                old,new=route(body,self.headers.get("session_id") or self.headers.get("x-codex-thread-id"),custom=self.server.stable)
            if getattr(self.server,"fixed",None):
                new=self.server.fixed
                body.setdefault("reasoning",{})["effort"]=new
            if "--enable" in sys.argv and not compact:
                import metrics
                metrics.event(started,old,new,"pending")
            if not compact:print("effort",old,"->",new,flush=True)
            if not self.server.stable:self.server.sent.append(new)
            headers={k:v for k,v in self.headers.items() if k.lower() not in ("host","content-length","content-encoding","transfer-encoding","connection","accept-encoding","proxy-authorization","cookie","forwarded","upgrade") and not k.lower().startswith("x-forwarded")}
            self.server.stage="connecting to official upstream"
            failure="network"
            conn,transport=connect_upstream()
            if "--enable" in sys.argv and not compact:
                metrics.event(started,old,new,"pending",transport=transport)
            # Never replay a POST, including a lost response or a partial stream.
            upstream_path="/backend-api/codex/responses"+("/compact" if compact else "")
            conn.request("POST",upstream_path,data if direct else json.dumps(body,ensure_ascii=False).encode(),headers)
            res=conn.getresponse()
            failure="HTTP "+str(res.status) if res.status>=400 else "stream"
            self.server.stage="upstream HTTP "+str(res.status)
            print(self.server.stage,flush=True)
            self.send_response(res.status)
            for k,v in res.getheaders():
                if k.lower() in ("content-type","retry-after","x-request-id","content-encoding") or k.lower().startswith("x-codex-"):self.send_header(k,v)
            self.end_headers();sent=True
            if compact:
                shutil.copyfileobj(res,self.wfile)
                return
            if hasattr(self.server,"capture"):self.server.answer=""
            for line in res:
                if hasattr(self.server,"capture") and line.startswith(b"data:") and b"response.output_text.delta" in line:
                    try:self.server.answer+=json.loads(line[5:]).get("delta","")
                    except ValueError:pass
                if res.status>=400 or (line.startswith(b"data:") and (b'"response.failed"' in line or b'"error"' in line)):
                    try:
                        event=json.loads(line.removeprefix(b"data:").strip())
                        err=(event.get("response") or event).get("error")
                        if err:diagnostic("upstream error",err)
                    except (ValueError,AttributeError):pass
                if line.startswith(b"data: {") and b"response.completed" in line:
                    try:
                        r=json.loads(line[6:])["response"];u=r.get("usage") or {}
                        if "--enable" in sys.argv:
                            metrics.event(started,old,new,"done",r,transport=transport);finished=True
                        if hasattr(self.server,"capture"):self.server.capture(r)
                        print("completed effort",(r.get("reasoning") or {}).get("effort"),"tokens",u.get("total_tokens"),"reasoning tokens",(u.get("output_tokens_details") or {}).get("reasoning_tokens"),flush=True)
                    except Exception:pass
                self.wfile.write(line);self.wfile.flush()
        except Exception as e:
            print("relay error",type(e).__name__,flush=True);diagnostic("transport",e)
            if not sent:self.send_error(502)
        finally:
            if conn is not None:conn.close()
            if "--enable" in sys.argv and not compact and not finished and new is not None:
                import metrics
                metrics.event(started,old,new,"error",transport=transport,failure=failure)
def start(stable=False):
    try:server=Server(("127.0.0.1",link.PORT if stable else 0),Relay)
    except OSError as exc:
        if stable:raise RuntimeError("Port 14036 unavailable. No port change or process termination.") from exc
        raise
    server.stable=stable
    server.sent=[]
    server.stage="no local request observed"
    try:server.prefix=link.endpoint(create=True) if stable else "/"+secrets.token_hex(20)
    except Exception:
        server.server_close()
        raise
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server
def fields(server):
    return dict(name="Local effort test",base_url=f"http://127.0.0.1:{server.server_port}{server.prefix}",wire_api="responses",requires_openai_auth=True,request_max_retries=0,stream_max_retries=0)
def value(v):return json.dumps(v,ensure_ascii=False)
def test(server):
    model=tomllib.loads(CFG.read_text(encoding='utf-8-sig'))["model"]
    cli=shutil.which("codex.exe")
    if not cli:
        bins=list((Path(os.environ["LOCALAPPDATA"])/"OpenAI/Codex/bin").glob("*/codex.exe"))
        cli=str(max(bins,key=lambda f:f.stat().st_mtime))
    cmd=[cli,"app-server","--stdio","--log-dir",str(Path.cwd())]
    provider="openai" if "--builtin" in sys.argv else "local_effort"
    for k,v in {"model_provider":provider,"openai_base_url":fields(server)["base_url"],"model_reasoning_effort":"medium","project_doc_max_bytes":0,"sqlite_home":str(Path.cwd()),"log_dir":str(Path.cwd()),**{"model_providers.local_effort."+k:v for k,v in fields(server).items()}}.items():
        cmd+=["-c",k+"="+value(v)]
    env={k:v for k,v in os.environ.items() if not k.startswith(("CODEX_","OPENAI_"))}
    env["CODEX_HOME"]=str(HOME)
    env["NO_PROXY"]=",".join(filter(None,[env.get("NO_PROXY") or env.get("no_proxy"),"127.0.0.1","localhost","::1"]))
    print("diagnostics v2; local proxy bypass set for loopback",flush=True)
    import queue
    proc=subprocess.Popen(cmd,stdin=-1,stdout=-1,stderr=subprocess.PIPE,env=env)
    codes=[]
    def diagnostics():
        for line in proc.stderr:
            try:
                log=json.loads(line)
                if log.get("level") in ("WARN","ERROR"):diagnostic("stderr",log.get("fields",{}).get("message",""))
            except ValueError:diagnostic("stderr",line.decode("utf8","replace"))
            codes.extend(re.findall(rb"os error (\d+)",line))
    threading.Thread(target=diagnostics,daemon=True).start()
    q=queue.Queue()
    def reader():
        try:
            for line in proc.stdout:q.put(json.loads(line))
        finally:q.put(None)
    threading.Thread(target=reader,daemon=True).start()
    def send(i,method,params):
        d=dict(method=method,params=params)
        if i:d["id"]=i
        proc.stdin.write(json.dumps(d).encode()+b"\n");proc.stdin.flush()
    def wait(i):
        end=time.monotonic()+90
        while True:
            try:m=q.get(timeout=max(0,end-time.monotonic()))
            except queue.Empty:raise RuntimeError("Timed out waiting for App Server: "+server.stage) from None
            if not m:
                proc.wait(timeout=3)
                detail="Windows error "+codes[-1].decode() if codes else "exit "+str(proc.returncode)
                raise RuntimeError("Codex App Server stopped before reply: "+detail)
            if m.get("method")=="error":
                diagnostic("app event",m.get("params",{}).get("error"))
            if i and m.get("id")==i:
                if "error" in m:diagnostic("RPC "+str(i),m["error"])
                if "error" in m:raise RuntimeError("App Server error "+str(m["error"].get("code")))
                return m["result"]
            if not i and m.get("method")=="turn/completed":
                t=m["params"]["turn"]
                print("turn",t["status"])
                if t["status"]!="completed":
                    diagnostic("turn failure",t.get("error"))
                    raise RuntimeError("Failed at stage: "+server.stage)
                return
    try:
        send(1,"initialize",dict(capabilities=dict(experimentalApi=True),clientInfo=dict(name="local_effort_probe",version="1.0")))
        wait(1);send(None,"initialized",{})
        if "--benchmark" in sys.argv:
            from bench import benchmark
            return benchmark(server,send,wait,model,SUPPORTED)
        send(2,"thread/start",dict(model=model,modelProvider=provider,ephemeral=True,sandbox="read-only",approvalPolicy="never",cwd=str(Path.cwd())))
        t=wait(2)
        if t["modelProvider"]!=provider:raise RuntimeError("provider mismatch")
        print("provider confirmed",provider)
        for i,prompt in enumerate(["你好。请只回复 OK，不使用工具。","并发死锁是本轮的测试标签。请只回复 OK，不使用工具。"],3):
            server.stage="no local request observed"
            print("starting turn",i-2,flush=True)
            send(i,"turn/start",dict(threadId=t["thread"]["id"],input=[dict(type="text",text=prompt)],effort="medium"))
            wait(i);wait(None)
    finally:
        proc.stdin.close()
        try:proc.wait(4)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    if server.sent!=["low","high"]:raise RuntimeError("Unexpected routing sequence")
    print("Two live turns completed; outbound low/high verified.")
    return 0
import tempfile,hashlib
BACK=HOME/"config.before_local_effort.toml"
META=HOME/"local_effort_state.json"
def digest(b):return hashlib.sha256(b).hexdigest()
def atomic(path,data,before):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
    try:
        if path.read_bytes()!=before:raise RuntimeError("Config changed; stopped")
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
def loopback_list(old):
    entries={v.strip().lower() for v in old.split(",")}
    extra=[x for x in ("127.0.0.1","localhost","::1") if x not in entries]
    return ",".join(([old] if old else [])+extra) if "*" not in entries else old

def env_change(revert=False):
    import winreg,ctypes
    state=HOME/"local_effort_loopback.json"
    if revert and not state.exists():return
    if not revert and state.exists():raise RuntimeError("Run restore.cmd before enabling again")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,"Environment",0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as key:
        try:old,kind=winreg.QueryValueEx(key,"NO_PROXY")
        except FileNotFoundError:old,kind=None,winreg.REG_SZ
        if kind not in (winreg.REG_SZ,winreg.REG_EXPAND_SZ):raise RuntimeError("Unexpected NO_PROXY type")
        if revert:
            before,typ,applied=json.loads(state.read_text(encoding="utf8"))
            if old==applied:
                if before is None:winreg.DeleteValue(key,"NO_PROXY")
                else:winreg.SetValueEx(key,"NO_PROXY",0,typ,before)
            elif old!=before:
                raise RuntimeError("NO_PROXY edited separately; your edit retained. Review local_effort_loopback.json")
            state.unlink()
        else:
            new=loopback_list(old if old is not None else os.environ.get("NO_PROXY",""))
            if new==old:return
            with state.open("x",encoding="utf8") as f:json.dump([old,kind,new],f)
            winreg.SetValueEx(key,"NO_PROXY",0,kind,new)
    # Notify Explorer so newly launched desktop clients inherit the change.
    result=ctypes.c_size_t()
    ok=ctypes.windll.user32.SendMessageTimeoutW(65535,26,0,ctypes.c_wchar_p("Environment"),2,2000,ctypes.byref(result))
    print("Loopback environment restored" if revert else "Loopback environment applied",flush=True)
    if not ok:
        print("Loopback notification incomplete",flush=True)
        # Other applications may not pick up the change until their next launch.

import ctypes as ct
from ctypes import wintypes as w
def preflight(srv):
    c=http.client.HTTPConnection("127.0.0.1",srv.server_port,timeout=4)
    try:
        c.request("GET",srv.prefix+"/health")
        resp=c.getresponse()
        if resp.status!=204:raise RuntimeError("Loopback check failed")
    finally:c.close()
    print("Loopback direct check OK",flush=True)
    import urllib.request
    proxy=urllib.request.getproxies().get("http")
    print("Loopback HTTP proxy detected" if proxy else "Loopback HTTP proxy not detected",flush=True)

def cover_existing():
    """Add the built-in provider to this installation without editing threads."""
    if not link.compatible():raise RuntimeError("Check local provider before migration")
    raw=CFG.read_bytes()
    text=raw.decode("utf-8-sig")
    settings=tomllib.loads(text)
    url=link.BASE+link.endpoint()
    if "openai_base_url" in settings:
        if settings["openai_base_url"]==url:return
        raise RuntimeError("Custom OpenAI endpoint already configured")
    marker='# local-effort-test-end'
    if text.count(marker)!=1:raise RuntimeError("Missing or ambiguous AutoShift section")
    newline="\r\n" if "\r\n" in text else "\n"
    updated=text.replace(marker,"openai_base_url = "+value(url)+newline+marker)
    if tomllib.loads(updated)!=dict(settings,openai_base_url=url):
        raise RuntimeError("Unexpected configuration change")
    after=(raw[:3] if raw.startswith(b"\xef\xbb\xbf") else b"")+updated.encode()
    # Keep the original backup and digest. Restore removes our tagged blocks
    # from migrated configs, preserving unrelated edits made since activation.
    atomic(CFG,after,raw)

def enable(server):
    if BACK.exists() or META.exists():raise RuntimeError("Restore previous test first")
    raw=CFG.read_bytes()
    d=tomllib.loads(raw.decode("utf-8-sig"))
    if "openai_base_url" in d or "model_provider" in d or "local_effort" in d.get("model_providers",{}):raise RuntimeError("Provider already configured; no change")
    bom=b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    prefix=('# local-effort-test-start\nmodel_provider = "local_effort"\nopenai_base_url = '+value(fields(server)['base_url'])+'\n# local-effort-test-end\n').encode()
    suffix=("\n# local-effort-provider-start\n[model_providers.local_effort]\n"+"".join(k+" = "+value(v)+"\n" for k,v in fields(server).items())+"# local-effort-provider-end\n").encode()
    after=bom+prefix+raw[len(bom):]+suffix
    tomllib.loads(after.decode('utf-8-sig'))
    with BACK.open('xb') as f:f.write(raw)
    with META.open('x') as f:json.dump([digest(raw),digest(after)],f)
    atomic(CFG,after,raw)
def restore():
    if not META.exists():
        if BACK.exists():raise RuntimeError("Incomplete state; check backup")
        print("No active test configuration.");return
    original,active=json.loads(META.read_text())
    raw=BACK.read_bytes()
    if digest(raw)!=original:raise RuntimeError("Backup mismatch")
    now=CFG.read_bytes()
    if digest(now)==active:atomic(CFG,raw,now)
    elif now!=raw:
        text=now.decode("utf-8-sig")
        url=tomllib.loads(text.lstrip("\ufeff"))['model_providers']['local_effort']['base_url']
        extra=r'(?:openai_base_url = '+re.escape(value(url))+r'\r?\n)?'
        text,n=re.subn(r'(?m)^# local-effort-test-start\r?\nmodel_provider = "local_effort"\r?\n'+extra+r'# local-effort-test-end\r?\n','',text)
        text,m=re.subn(r'(?ms)^# local-effort-provider-start\r?\n\[model_providers\.local_effort\]\r?\n(?:[a-z_]+ = [^\n]*\n)+# local-effort-provider-end\r?\n','',text)
        if (n,m)!=(1,1):raise RuntimeError("Concurrent edits: restore manually from "+str(BACK))
        tomllib.loads(text.lstrip("\ufeff"))
        bom=b"\xef\xbb\xbf" if now.startswith(b"\xef\xbb\xbf") else b""
        atomic(CFG,bom+text.encode(),now)
    META.unlink();BACK.unlink()
    print("Restored. Restart desktop client to reload settings.")
def main():
    if "--cover-existing" in sys.argv:
        import metrics
        if not metrics.health():raise RuntimeError("Local router unavailable")
        cover_existing()
        return
    if "--restore" in sys.argv:
        restore()
        try:env_change(True)
        finally:link.login(False)
        return
    if not set(sys.argv).intersection(("--enable","--test","--benchmark")):raise SystemExit("Unknown mode")
    import zstandard
    if "--test" in sys.argv or "--benchmark" in sys.argv:
        srv=start()
        try:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                cwd=Path.cwd()
                try:os.chdir(d);return test(srv)
                finally:os.chdir(cwd)
        finally:srv.shutdown();srv.server_close()
    resume=link.compatible()
    if not resume:
        if "--resume" in sys.argv:raise RuntimeError("Configuration changed; resume cancelled")
        if META.exists() or BACK.exists() or (HOME/"local_effort_loopback.json").exists():
            raise RuntimeError("Run restore.cmd first")
    srv=start(stable=True)
    try:
        preflight(srv)
        if resume:
            if not link.compatible():raise RuntimeError("Configuration changed during restart")
        else:
            link.switch("auto")
            enable(srv)
            try:
                env_change()
                if "--login-start" in sys.argv:link.login(True)
            except Exception:
                restore();env_change(True);raise
        print("Active. V8.0. Stable loopback 14036. Mode "+link.mode(),flush=True)
        if "--managed" not in sys.argv:
            subprocess.Popen([str(Path(sys.executable).with_name("pythonw.exe")),"-B",str(ROOT/"panel.pyw"),"--watch"],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        while META.exists():time.sleep(.5)
    finally:srv.shutdown();srv.server_close()
if __name__=="__main__":
    try:main()
    except RuntimeError as exc:
        print("Test stopped:",exc);sys.exit(1)
    except Exception as exc:
        diagnostic(type(exc).__name__,exc);sys.exit(1)







