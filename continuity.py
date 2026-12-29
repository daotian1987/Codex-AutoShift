"""Stable per-user endpoint and switch, independent of the ChatGPT auth store."""
import os,sys,re,secrets,tomllib,json,hashlib,tempfile,winreg
from pathlib import Path
ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")
PORT=14036
BASE="http://127.0.0.1:"+str(PORT)
IDENT=HOME/"local_effort_endpoint.txt"
MODE=HOME/"local_effort_mode.txt"
META=HOME/"local_effort_state.json"
BACK=HOME/"config.before_local_effort.toml"
CFG=HOME/"config.toml"
RUNKEY=r"Software\Microsoft\Windows\CurrentVersion\Run"
LABEL="Codex AutoShift"
def endpoint(create=False):
    if create and not IDENT.exists():
        with IDENT.open("x",encoding="ascii") as f:f.write(secrets.token_hex(20))
    key=IDENT.read_text(encoding='ascii').strip()
    if not re.fullmatch('[0-9a-f]{40}',key):raise RuntimeError("Invalid local endpoint file")
    return "/"+key
def compatible():
    try:
        if not META.is_file() or not BACK.is_file():return False
        if hashlib.sha256(BACK.read_bytes()).hexdigest()!=json.loads(META.read_text())[0]:return False
        cfg=tomllib.loads(CFG.read_text(encoding="utf-8-sig"))
        provider=cfg['model_providers']['local_effort']
        return (cfg['model_provider']=='local_effort' and provider['base_url']==BASE+endpoint()
                and provider.get('requires_openai_auth') is True)
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError):return False
def mode():
    try:return 'auto' if MODE.read_text(encoding='ascii').strip()=='auto' else 'direct'
    except (OSError,UnicodeError):return 'direct'
def switch(value):
    if value not in ('direct','auto'):raise ValueError("invalid mode")
    with tempfile.NamedTemporaryFile(dir=HOME,delete=False) as f:
        f.write(value.encode());f.flush();os.fsync(f.fileno());tmp=Path(f.name)
    try:os.replace(tmp,MODE)
    finally:tmp.unlink(missing_ok=True)
def command():
    return '"'+str(Path(sys.executable).with_name('pythonw.exe'))+'" -B "'+str(ROOT/'panel.pyw')+'" --login'
def login_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUNKEY) as k:
            return winreg.QueryValueEx(k,LABEL)[0]==command()
    except OSError:return False
def login(enable):
    if not enable and not login_enabled():return
    if enable and len(command())>259:raise RuntimeError('Launch path too long')
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUNKEY,0,winreg.KEY_QUERY_VALUE|winreg.KEY_SET_VALUE) as k:
        try:prior=winreg.QueryValueEx(k,LABEL)[0]
        except FileNotFoundError:prior=None
        if enable:
            if prior not in (None,command()):raise RuntimeError('Different startup entry already exists')
            winreg.SetValueEx(k,LABEL,0,winreg.REG_SZ,command())
        elif prior==command():winreg.DeleteValue(k,LABEL)
