"""Local text rules. State is per request history or a bounded per-session hint."""
import re,time,threading,hashlib,unicodedata
from collections import OrderedDict
LEVELS=('low','medium','high','xhigh')
cache=OrderedDict()
lock=threading.Lock()
_literal=re.compile(
    r'(?:(?:请|麻烦)?(?:你)?(?:再)?(?:直接|只需|仅需|只要|只|仅|就|原样|简单)*'
    r'(?:回复|回答|回|输出|说|复述|返回)(?:一下|一句|一个|我)?'
    r'|(?:please)?(?:just|only)?(?:reply|respond|say|output)(?:with)?(?:only)?)'
    r'[:：,，]?'
    r'(?:ok(?:ay)?|yes|no|hi|hello|test|pong|收到|好的?|明白|知道了|你好|谢谢|确认|测试|[0-9]{1,12}'
    r'|“[^”\n]{1,32}”|「[^」\n]{1,32}」|"[^"\n]{1,32}"|\x27[^\x27\n]{1,32}\x27|`[^`\n]{1,32}`)'
    r'(?:即可|就行了?|就好|就可以了?|only)?[!。.,，]*'
    r'(?:不要解释|不用解释|无需解释|不使用工具|不要多说)?[!。.]*')

def literal_reply(s):
    if len(s)>100 or '\n' in s:return False
    return bool(_literal.fullmatch(''.join(unicodedata.normalize('NFKC',s).lower().split())))

def classify(text,prev='medium',failures=0):
    s=text.strip().lower()
    if not s:return prev
    if literal_reply(s):return 'low'
    if re.search(r'^(另一个问题|换个话题|新任务|new task)',s):prev='medium';failures=0
    if re.match(r'^(翻译|润色|改写|纠正错别字|提取文字|translate|rephrase|只需翻译|把.{0,16}翻译)',s) and len(s)<900:return 'low'
    if re.fullmatch(r'(谢谢|你好|早上好|hello|hi|thanks|晚安|收到)([，。！,.! ]{1,3}(请)?只回复.{0,24})?[。！.! ]*',s):return 'low'
    if re.search(r'还是不行|仍然失败|又失败|依旧报错|还没解决|仍然报错|still fail|failed again',s):
        return 'xhigh' if failures or prev in ('high','xhigh') else 'high'
    follow=bool(re.match(r'^(那你|再|也|请)?(继续|接着|按上面|按刚才|重试|沿用|照这个|在此基础|同样|下一步|上一个|刚才|这个|把它|把上面|修复它|怎么验证|为什么|然后|再试|continue|go on|same as|try again)',s))
    if re.search(r'简短总结|用一句话|只要结论|仅列出|精简成',s) and len(s)<120:return 'low'
    groups=[r'并发|死锁|竞态|锁顺序|线程安全|deadlock|race condition',r'架构|分布式|跨服务|微服务|architecture',r'事务|幂等|数据一致性|一致性协议|回滚|容错',r'证明|最优解|穷举|时间复杂度|推导|prove\b',r'重构|迁移|跨文件|多模块|refactor',r'排查|调试|根因|定位故障|debug|traceback',r'性能瓶颈|内存泄漏|性能优化|时序分析|电路设计|pcb布局']
    hits=sum(bool(re.search(p,s)) for p in groups)
    constraints=len(re.findall(r'必须|不得|不能|同时|至少|至多|不超过|保证|兼容|验证|分别|约束',s))
    if hits>=3 or (hits>=2 and constraints>=2) or (hits>=1 and constraints>=4) or (hits and len(s)>2200):
        level=3
    elif hits or constraints>=3 or len(s)>1400 or re.search('深入分析|复杂问题|系统设计',s):level=2
    elif len(s)<70 and re.match(r'你好|谢谢|请问.{0,15}是什么|hello|hi\b|计算一下',s):level=0
    else:level=1
    if follow:
        if level==1 and len(s)<45:return prev
        level=max(level,LEVELS.index(prev))
    return LEVELS[level]
def messages(body):
    result=[]
    for x in body.get("input",[]):
        if not isinstance(x,dict) or x.get("role")!="user":continue
        c=x.get("content",[])
        t=c if isinstance(c,str) else "\n".join(i.get('text','') for i in c if isinstance(i,dict) and i.get('type') in ('input_text','text'))
        t=t.strip()
        if not t or t.startswith(('<environment_context>','<permissions instructions>','# AGENTS.md instructions','<system-reminder>','<user_instructions>')):continue
        result.append(t)
    return result[-10:]
def decide(body,key,old,allow_x):
    turns=messages(body)
    if not turns or old not in LEVELS:return old
    sid=hashlib.sha256(str(key).encode()).digest() if key else None
    now=time.monotonic()
    with lock:
        prev,fail,stamp,digest=cache.get(sid,(old,0,0,None))
        if now-stamp>3600 or len(turns)>1:prev,fail,digest=old,0,None
        for t in turns:
            token=hashlib.sha256(t.encode()).digest()
            if token==digest and len(turns)==1:continue
            prev=classify(t,prev,fail)
            if re.search(r'还是不行|仍然失败|又失败|依旧报错|还没解决|仍然报错|still fail|failed again',t,re.I):fail+=1
            elif not re.search('继续|重试|接着',t):fail=0
            digest=token
        if prev=='xhigh' and not allow_x:prev='high'
        if sid:
            cache[sid]=(prev,fail,now,digest);cache.move_to_end(sid)
            while len(cache)>256:cache.popitem(last=False)
        return prev

# Preferences are shared with the persistent relay. Tests and direct mode bypass them.
import json
from pathlib import Path
OPTIONS=Path(__file__).with_name('autoshift-options.json')
DEFAULTS=dict(dark=False,floating=True,strategy='标准',minimum='low',maximum='xhigh')
STRATEGIES=('标准','轻量优先','深入优先')
def preferences():
    try:
        p=json.loads(OPTIONS.read_text(encoding='utf8'))
        if not isinstance(p,dict):raise ValueError
        if p.get('strategy') not in STRATEGIES:raise ValueError
        if LEVELS.index(p.get('minimum'))>LEVELS.index(p.get('maximum')):raise ValueError
        if any(type(p.get(k)) is not bool for k in ('dark','floating')):raise ValueError
        return {k:p[k] for k in DEFAULTS}
    except (OSError,ValueError):return DEFAULTS.copy()

def bounded(level,model_has_x,p):
    if level not in LEVELS:return level
    index=LEVELS.index(level)
    if index==1:
        index={'轻量优先':0,'标准':1,'深入优先':2}[p['strategy']]
    return LEVELS[min(3 if model_has_x else 2,LEVELS.index(p['maximum']),
                      max(LEVELS.index(p['minimum']),index))]
