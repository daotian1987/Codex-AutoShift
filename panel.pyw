# -*- coding: utf-8 -*-
import sys,os,time,ctypes,threading,subprocess,msvcrt,queue,json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
import metrics as met
import policy
import continuity as link
ROOT=met.DIR
PY=Path(sys.executable).with_name('python.exe')
bg='#F3F7F5';dk='#0A322E';mint='#94F6B8';ink='#12382F';grey='#58766E'
EFFORT_LABELS={
    'low':('轻度','Low'), 'medium':('中度','Medium'),
    'high':('高度','High'), 'xhigh':('极高','XHigh'),
    'ultra':('超强','Ultra'), 'max':('最大','Max'),
    'persistent':('持续','Persistent'), 'minimal':('最低','Minimal'),
    'none':('关闭','None'),
}
DETAIL_HEIGHT=170
COMPACT_HEIGHT=56
def effort_label(s):
    return EFFORT_LABELS.get(s,('—',''))
def name(s):
    return ' '.join(effort_label(s)).strip()
def channel(d):
    return {"proxy 9676":"代理 9676","direct":"直连"}.get(d.get("transport"),"")
def problem(d):
    reason=d.get("failure") or ""
    if reason.startswith("HTTP "):return reason
    return {"network":"网络故障","stream":"响应中断","request":"请求异常"}.get(reason,"失败")
def number(n):return '—' if n is None else f'{n:,}'
def rounded(c,x,y,w,h,r,color,tags=()):
    c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,smooth=True,splinesteps=24,tags=tags)
def text(c,x,y,s,size=10,col=ink,bold=False,anchor='w',font='Microsoft YaHei UI',**kw):
    return c.create_text(x,y,text=s,font=(font,-size,'bold' if bold else 'normal'),fill=col,anchor=anchor,**kw)
class Panel:
 def __init__(self,root,watch=False,testing=False):
    self.root=root; self.testing=testing;self.opts=policy.preferences()
    self.top=tk.Toplevel(root);self.top.withdraw();self.top.overrideredirect(True);self.top.attributes('-topmost',True)
    self.top.configure(bg=dk);self.short=False
    self.logo=tk.PhotoImage(file=str(ROOT/'AutoShift48.png'))
    self.small=tk.PhotoImage(file=str(ROOT/'AutoShift32.png'))
    root.title('Codex AutoShift   ·   控制中心');root.configure(bg=bg);root.resizable(False,False)
    root.iconbitmap(str(ROOT/'AutoShift.ico'));root.protocol('WM_DELETE_WINDOW',self.close_options)
    root.geometry('466x624')
    self.c=tk.Canvas(root,width=466,height=624,bg=bg,highlightthickness=0);self.c.pack()
    self.f=tk.Canvas(self.top,width=326,height=DETAIL_HEIGHT,bg=dk,highlightthickness=0);self.f.pack()
    self.f.bind('<ButtonPress-1>',self.dragstart);self.f.bind('<B1-Motion>',self.drag)
    self.f.bind('<ButtonRelease-1>',self.release);self.f.bind('<Button-3>',lambda e:self.show())
    self.float_hidden=False
    self.f.configure(cursor='arrow')
    self.f.bind('<Motion>',self.hover_float)
    self.f.bind('<Leave>',lambda e:self.f.configure(cursor='arrow'))
    self.x=max(0,root.winfo_screenwidth()-356);self.y=86
    try:
        x,y=json.loads((ROOT/'position.json').read_text());self.move(x,y)
    except Exception:pass
    self.login=link.login_enabled() if met.META.exists() else False
    self.mode=link.mode();self.retry_at=0;self.failures=0;self.hold=False;self.ready_since=None;self.can_restore=False
    self.active=False;self.checked=False;self.data={};self.jobs={};self.status='正在检查本地路由…'
    self.waiting=False;self.events=queue.Queue();self.closing=False;self.last=None
    self.closed=threading.Event()
    if watch:root.withdraw()
    if not testing:
        threading.Thread(target=self.watch,daemon=True).start()
        root.after(200,self.tick)
    self.render()
 def move(self,x,y):
    height=COMPACT_HEIGHT if self.short else DETAIL_HEIGHT
    self.x=max(0,min(int(x),self.root.winfo_screenwidth()-326))
    self.y=max(0,min(int(y),self.root.winfo_screenheight()-height))
    self.top.geometry(f'326x{height}+{self.x}+{self.y}')
 def float_hit(self,x,y):
    middle=28 if self.short else 23
    if abs(y-middle)<=16:
        if 256<=x<288:return 'size'
        if 290<=x<322:return 'hide'
    return None
 def hover_float(self,e):
    self.f.configure(cursor='hand2' if self.float_hit(e.x,e.y) else 'arrow')
 def dragstart(self,e):
    self.offset=e.x,e.y;self.dragged=False
    self.pressed=self.float_hit(e.x,e.y)
 def drag(self,e):
    if self.pressed:return
    x=e.x_root-self.offset[0];y=e.y_root-self.offset[1]
    if abs(x-self.x)+abs(y-self.y)>3:self.dragged=True
    if self.dragged:self.move(x,y)
 def release(self,e):
    if getattr(self,'dragged',False):
        try:(ROOT/'position.json').write_text(json.dumps([self.x,self.y]))
        except OSError:pass
    elif self.pressed:
        if self.pressed!=self.float_hit(e.x,e.y):return
        if self.pressed=='hide':
            self.float_hidden=True;self.render()
        else:
            self.short=not self.short;self.floatdraw()
    elif self.float_hit(e.x,e.y):return
    else:self.show()
 def show(self):
    self.root.deiconify();self.root.lift();self.root.focus_force()
 def reopen_float(self):
    self.float_hidden=False;self.render()
 def close_options(self):
    if not self.active and not self.jobs and not self.waiting:
        self.quit();return
    win=self.dialog('exit_win','关闭')
    if not win:return
    base,fg,mut,paper,accent,edge,soft=self.palette()
    tk.Label(win,text='关闭 AutoShift',font=('Microsoft YaHei UI',-17,'bold'),fg=fg,bg=base).pack(anchor='w',padx=20,pady=(18,6))
    tk.Label(win,text='只关闭界面会保留后台服务，双击桌面图标即可重新打开。' if self.active else '任务正在进行，可先收起面板。',fg=mut,bg=base,font=('Microsoft YaHei UI',-13)).pack(padx=20,pady=6)
    def stop_all():
        if self.can_restore and not self.busy():
            win.destroy();self.uninstall()
    def exit_ui():
        if not self.busy():self.quit()
    def choice(label,fn,color):
        tk.Button(win,text=label,command=fn,bg=paper,fg=color,relief='flat',font=('Microsoft YaHei UI',-14),cursor='hand2',pady=6).pack(fill='x',padx=20,pady=5)
    if self.active and not self.busy():choice('关闭面板和悬浮窗',exit_ui,accent)
    if self.can_restore and not self.busy():choice('彻底停用并还原…',stop_all,'#db624d' if self.opts['dark'] else '#ab452d')
    choice('收起面板',self.close,fg)
    choice('取消',win.destroy,mut)
    win.grab_set()
 def close(self):
    if self.active or self.jobs or self.waiting:
        for key in ('settings_win','results','exit_win'):
            w=getattr(self,key,None)
            if w and w.winfo_exists():w.destroy()
        self.root.withdraw()
    else:self.quit()
 def quit(self):
    self.closed.set();self.root.destroy()
 def palette(self):
    if self.opts['dark']:
        return '#101c21','#edf8f6','#a8c3be','#1c3238','#75e6ba','#31464d','#2a4545'
    return '#f4f7f6','#102f30','#546c70','#ffffff','#00765b','#d9e5e1','#dcefe8'
 def busy(self):
    return bool(set(self.jobs)-{'enable'}) or self.waiting or not self.checked
 def bind(self,c,tag,fn):
    c.tag_bind(tag,'<Button-1>',lambda e:fn())
    c.tag_bind(tag,'<Enter>',lambda e:c.configure(cursor='hand2'))
    c.tag_bind(tag,'<Leave>',lambda e:c.configure(cursor=''))
 def render(self):
    c=self.c;c.delete('all')
    base,fg,mut,paper,accent,edge,soft=self.palette()
    c.configure(bg=base,cursor='');self.root.configure(bg=base)
    on=self.active;busy=self.busy()
    need=met.META.exists() or link.BACK.exists() or (met.HOME/'local_effort_loopback.json').exists()
    self.can_restore=need and not busy
    c.create_image(17,14,image=self.logo,anchor='nw')
    text(c,71,29,'Codex AutoShift',21,fg,True,font='Segoe UI')
    text(c,72,52,'控制中心   /   V8.0.1',12,mut)
    label=('检测中' if not self.checked else '服务已连接' if on else '连接中' if 'enable' in self.jobs else '未连接' if need else '未开启')
    c.create_oval(348,34,357,43,fill='#12ba83' if on else mut,outline='')
    text(c,366,38,label,13,accent if on else mut,True)
    if on:
        rounded(c,20,78,426,44,17,edge)
        for i,(key,title) in enumerate((('auto','自动调档'),('direct','直通模式'))):
            x=23+i*210;chosen=key==self.mode
            rounded(c,x,81,210,38,13,paper if chosen else edge,key)
            text(c,x+105,100,title,15,accent if chosen else mut,True,'center',tags=key)
            if chosen:c.create_line(x+48,100,x+52,104,x+60,94,width=2,fill=accent)
            elif not busy:self.bind(c,key,lambda k=key:self.change(k))
    else:
        enabled=not busy and 'enable' not in self.jobs
        rounded(c,20,78,426,44,16,'#08674f' if enabled else edge,'start')
        text(c,233,100,('重新连接本地服务' if need else '开启自动调档') if enabled else label+'…',15,'white' if enabled else mut,True,'center',tags='start')
        if enabled:self.bind(c,'start',self.auto)
    text(c,24,144,self.status,12,mut,width=420)
    self.dashboard(c)
    text(c,23,400,'测试与报告',15,fg,True)
    if self.float_hidden and self.opts['floating'] and on:
        self.bind(c,text(c,162,400,'显示悬浮窗',13,accent,True),self.reopen_float)
    text(c,442,400,'查看上次报告  ›',13,accent,True,'e',tags='report')
    self.bind(c,'report',self.report)
    for x,key,title,sub in [(20,'test','连接测试','2 次模型请求'),(238,'benchmark','用量对比','10 次模型请求')]:
        rounded(c,x,421,208,69,17,edge,key);rounded(c,x+1,422,206,67,16,paper,key)
        text(c,x+15,442,title if key not in self.jobs else '测试中…',15,fg if not busy else mut,True,tags=key)
        text(c,x+15,468,sub,12,mut,tags=key)
        text(c,x+181,454,'›',24,accent if not busy else mut,True,'center','Segoe UI',tags=key)
        if not busy:self.bind(c,key,lambda k=key:self.run(k))
    text(c,24,524,'登录 Windows 时自动重连',14,fg,True,tags='login')
    rounded(c,399,512,45,25,13,'#008964' if self.login else '#778890','login')
    x=431 if self.login else 412
    c.create_oval(x-9,515,x+9,533,fill='white',outline='',tags='login')
    if not busy:self.bind(c,'login',self.toggle_login)
    c.create_line(22,556,444,556,fill=edge)
    for x,title,fn in [(24,'使用说明',self.help),(104,'打开文件夹',lambda:os.startfile(str(ROOT))),(204,'更多设置',self.settings)]:
        item=text(c,x,589,title,13,mut,True)
        self.bind(c,item,fn)
    if on or self.jobs:
        rounded(c,286,570,76,38,14,soft,'fold')
        text(c,324,589,'收起',14,accent,True,'center',tags='fold')
        self.bind(c,'fold',self.close)
    rounded(c,369,570,77,38,14,paper,'close')
    text(c,407,589,'关闭',14,fg,True,'center',tags='close')
    self.bind(c,'close',self.close_options)
    if on and self.opts['floating'] and not self.float_hidden:self.floatdraw()
    else:self.top.withdraw()
 def dashboard(self,c):
    d=self.data if self.active else {}
    phase=d.get('phase');done=phase=='done'
    actual=d.get('actual') if done else None
    colors={'low':'#78f2be','medium':'#80c7ff','high':'#ffe17b','xhigh':'#ffa96e','ultra':'#ff9299'}
    dim='#bad5d0';bright=colors.get(actual,dim)
    rounded(c,20,168,426,202,25,'#0b3735')
    text(c,40,193,'最近一次请求',14,'white',True)
    state={'pending':'等待模型响应','done':'已完成','error':problem(d)}.get(phase,'等待请求' if self.active else '服务未连接')
    if d.get('stamp'):state+=time.strftime('   ·   %H:%M:%S',time.localtime(d['stamp']))
    text(c,425,193,state,12,dim,False,'e')
    old=effort_label(d.get('old'))[1] or '—'
    new=effort_label(actual)[1] or '—'
    text(c,40,237,old,25 if len(old)<7 else 18,dim,True,font='Segoe UI')
    c.create_line(145,239,178,239,arrow=tk.LAST,width=2,fill=bright)
    text(c,198,237,new,29 if len(new)<7 else 20,bright,True,font='Segoe UI')
    text(c,424,241,'实际档位' if actual else '未确认' if done else '等待回执' if phase=='pending' else '暂无回执',12,bright,False,'e')
    for i,(k,color) in enumerate(colors.items()):
        x=40+i*78
        rounded(c,x,268,72,5,3,color if k==actual else '#39605e')
        text(c,x+36,287,effort_label(k)[0],12,color if k==actual else dim,k==actual,'center')
    if getattr(self,'shown',None)!=actual and actual in colors:
        start=list(colors).index(self.shown if self.shown in colors else d['old'] if d.get('old') in colors else actual)
        end=list(colors).index(actual)
        if start!=end:
            item=c.create_rectangle(0,0,0,0,fill=bright,outline='')
            def slide(n=0):
                if not c.type(item):return
                x=40+78*(end+(start-end)*(1-n/10)**3)
                c.coords(item,x,268,x+72,273)
                if n<10:c.after(20,slide,n+1)
                else:c.delete(item)
            slide()
    self.shown=actual
    c.create_line(40,305,426,305,fill='#325a58')
    r=met.rate(d) if done else None
    for x,title,value in [(40,'总 Token',number(d.get('total'))),(176,'推理 Token',number(d.get('reasoning'))),(315,'缓存命中率','—' if r is None else f'{r:.2f}%')]:
        text(c,x,322,title,12,dim)
        text(c,x,345,value if done else '—',19 if len(value)<10 else 16,'white',True,font='Segoe UI')
 def help(self):
    for file in ('V8使用说明.txt','使用说明.md','README.md'):
        if (ROOT/file).exists():os.startfile(str(ROOT/file));return
    messagebox.showinfo('使用说明','自动调档根据任务选择推理强度，直通模式保留客户端档位。',parent=self.root)
 def dialog(self,key,title):
    win=getattr(self,key,None)
    if win and win.winfo_exists():win.deiconify();win.lift();win.focus_force();return
    win=tk.Toplevel(self.root);setattr(self,key,win)
    win.title('AutoShift  ·  '+title);win.resizable(False,False)
    win.transient(self.root);win.iconbitmap(str(ROOT/'AutoShift.ico'))
    win.configure(bg=self.palette()[0]);win.bind('<Escape>',lambda e:win.destroy())
    return win
 def report(self):
    win=self.dialog('results','用量对比')
    if not win:return
    base,fg,mut,paper,accent,edge,soft=self.palette()
    c=tk.Canvas(win,width=466,height=502,highlightthickness=0,bg=base);c.pack()
    text(c,24,36,'用量对比',21,fg,True)
    keys=('low','high','auto')
    cols=('input','output','reasoning','total')
    for file in ('benchmark-result.json','benchmark-last.json'):
        path=ROOT/file
        try:
            obj=json.loads(path.read_text(encoding='utf-8-sig'))
            vals=obj['totals']
            if obj['complete'] is not True or not all(type(vals[k][a]) is int and vals[k][a]>=0 for a in cols for k in keys):continue
            stamp=time.strftime('%Y-%m-%d   %H:%M',time.localtime(path.stat().st_mtime))
            break
        except (OSError,ValueError,KeyError,TypeError):pass
    else:
        text(c,233,182,'暂无完整报告',20,fg,True,'center')
        text(c,233,233,'完成一次用量对比后，即可在这里查看结果。',13,mut,False,'center')
        text(c,233,269,'查看报告不会发起模型请求。',13,accent,False,'center')
        return
    text(c,442,36,stamp,12,mut,False,'e')
    text(c,24,78,('上次完整报告  ·  ' if 'last' in file else '')+str(obj.get('model') or '')[:32]+'   /   标准策略',12,mut)
    peak=max(1,max(vals[k]['total'] for k in keys))
    for i,(k,title) in enumerate(zip(keys,('固定 Low','固定 High','自动调档'))):
        y=122+44*i;v=vals[k]['total']
        text(c,24,y,title,13,fg,True);rounded(c,114,y-6,225,12,6,edge)
        if v:rounded(c,114,y-6,max(12,225*v/peak),12,6,'#12ae85' if i==2 else '#789997')
        text(c,442,y,number(v),15,fg,True,'e')
    rounded(c,20,242,426,141,18,paper)
    for x,title,k in zip((36,182,299,423),('Token','低档','高档','自动'),(None,*keys)):
        anchor='w' if not k else 'e'
        text(c,x,264,title,13,mut,True,anchor)
        for j,(a,cn) in enumerate(zip(cols,('输入','输出','其中推理'))):
            text(c,x,296+j*31,cn if not k else number(vals[k][a]),13,accent if k=='auto' else fg,k=='auto',anchor)
    ref=vals['high']['total']
    diff=f"{(vals['auto']['total']/ref-1)*100:+.2f}%" if ref else '—'
    text(c,24,414,'自动相对固定 High 的总量变化   '+diff,15,accent,True)
    text(c,24,459,'推理已计入输出。各组复用相同档位的样本，输入长度可能不同。\n本次差异不能换算成订阅额度或费用的节省比例。',12,mut,width=417)
 def settings(self):
    win=self.dialog('settings_win','更多设置')
    if not win:return
    base,fg,mut,paper,accent,edge,soft=self.palette()
    box=tk.Frame(win,bg=base,padx=22,pady=14);box.pack(fill='both')
    def label(s,b=False):
        tk.Label(box,text=s,fg=fg if b else mut,bg=base,font=('Microsoft YaHei UI',-15 if b else -12,'bold' if b else 'normal'),anchor='w',justify='left').pack(fill='x',pady=(9,4))
    def button(parent,title,fn,primary=False,warn=False):
        return tk.Button(parent,text=title,command=fn,bg='#08765c' if primary else paper,fg='white' if primary else ('#ed775b' if self.opts['dark'] else '#ab452d') if warn else fg,relief='flat',font=('Microsoft YaHei UI',-13),padx=12,pady=5,cursor='hand2')
    label('显示',True)
    values={}
    for k,name_ in [('floating','服务连接后显示悬浮窗'),('dark','深色模式')]:
        values[k]=tk.BooleanVar(win,self.opts[k])
        tk.Checkbutton(box,variable=values[k],text=name_,bg=base,fg=fg,selectcolor=paper,activebackground=base,activeforeground=fg,font=('Microsoft YaHei UI',-13),anchor='w').pack(fill='x')
    label('自动调档',True)
    for k,title,items in [('strategy','调档策略',policy.STRATEGIES),('minimum','最低档位',policy.LEVELS),('maximum','最高档位',policy.LEVELS)]:
        row=tk.Frame(box,bg=base);row.pack(fill='x',pady=3)
        tk.Label(row,text=title,bg=base,fg=fg,font=('Microsoft YaHei UI',-13)).pack(side='left')
        values[k]=tk.StringVar(win,self.opts[k])
        menu=tk.OptionMenu(row,values[k],*items)
        menu.configure(bg=paper,fg=fg,relief='flat',highlightthickness=0,width=14,font=('Microsoft YaHei UI',-13))
        menu.pack(side='right')
    label('轻量优先将 Medium 调到 Low，深入优先调到 High。\n只影响自动模式。模型不支持 XHigh 时，最高使用 High。')
    if self.active and not met.service_v8:label('旧版服务正在运行。调档设置将在下次服务启动时生效。')
    label('本地服务   ·   127.0.0.1 : 14036',True)
    row=tk.Frame(box,bg=base);row.pack(fill='x',pady=5)
    def logs():
        path=ROOT/'desktop-test.txt'
        if path.exists():os.startfile(str(path))
        else:messagebox.showinfo('运行日志','暂时没有日志。',parent=win)
    def restore():
        if not self.can_restore or self.busy():return
        win.destroy();self.uninstall()
    button(row,'运行日志',logs).pack(side='left')
    danger=button(row,'彻底停用并还原',restore,warn=True);danger.pack(side='right')
    if not self.can_restore:danger.configure(state='disabled')
    label('彻底停用会断开已绑定的对话。只暂停调档请切换到直通。')
    row=tk.Frame(box,bg=base);row.pack(fill='x',pady=(18,6))
    def reset():
        for k,v in policy.DEFAULTS.items():values[k].set(v)
    def apply():
        opts={k:v.get() for k,v in values.items()}
        if policy.LEVELS.index(opts['minimum'])>policy.LEVELS.index(opts['maximum']):
            messagebox.showwarning('档位范围','最低档位不能高于最高档位。',parent=win);return
        tmp=policy.OPTIONS.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(opts,ensure_ascii=False),encoding='utf8')
            tmp.replace(policy.OPTIONS)
        except OSError:
            messagebox.showerror('保存失败','文件没有写入，请检查程序目录的写入权限。',parent=win);return
        self.opts=opts;self.float_hidden=False;win.destroy()
        if getattr(self,'results',None) and self.results.winfo_exists():self.results.destroy()
        self.render()
    button(row,'恢复默认设置',reset).pack(side='left')
    button(row,'保存设置',apply,True).pack(side='right')
    button(row,'取消',win.destroy).pack(side='right',padx=8)
 def floatdraw(self):
    c=self.f;c.delete('all');d=self.data
    self.move(self.x,self.y)
    c.create_image(10,12 if self.short else 8,image=self.small,anchor='nw')
    phase=d.get('phase')
    actual=d.get('actual') if phase=='done' else None
    status={'pending':'请求中','error':problem(d)}.get(phase)
    r=met.rate(d); pct='—' if r is None else f'{r:.2f}%'
    stamp=time.strftime('%H:%M:%S',time.localtime(d['stamp'])) if d.get('stamp') else ''
    title={'pending':'路由中','error':'路由失败','done':'上次路由'}.get(phase,'等待路由')
    if self.short:
        text(c,50,16,title+'  '+stamp,12,'#C1E5D9')
        text(c,50,38,name(d.get('old'))+'  →  '+(status or name(actual)),13,mint if not status else '#FFCE86',True)
        text(c,248,16,number(d.get('total'))+' T',12,'#F8FFF9',True,'e','Segoe UI')
    else:
        text(c,50,24,title+'  '+stamp,13,'#F8FFF9',True)
        text(c,247,24,'自动调档' if self.mode=='auto' else '直通模式',12,'#B3D9C9',False,'e')
        c.create_line(16,46,310,46,fill='#27534A')
        rounded(c,184,54,126,55,10,'#154740')
        text(c,79,68,'调档前',12,'#AECDC4',False,'center')
        text(c,247,68,'调档后',12,'#AECDC4',False,'center')
        text(c,79,91,name(d.get('old')),15,'white',True,'center')
        text(c,163,88,'→',20,'#AECDC4',True,'center')
        text(c,247,91,status or name(actual),15,mint if not status else '#FFCE86',True,'center')
        text(c,17,126,'Token 消耗',12,'#AECDC4')
        text(c,309,126,'缓存命中率',12,'#AECDC4',False,'e')
        text(c,16,148,number(d.get('total')),20,'#FFFFFF',True,'w','Segoe UI')
        text(c,309,148,pct,20,mint,True,'e','Segoe UI')
    y=28 if self.short else 23
    for x in (272,306):
        rounded(c,x-14,y-14,28,28,10,'#194c45')
    direction=-1 if self.short else 1
    c.create_line(266,y+3*direction,272,y-3*direction,278,y+3*direction,fill='#deffed',width=2)
    for k in (-1,1):c.create_line(301,y-5*k,311,y+5*k,fill='#deffed',width=2)
    self.top.deiconify()
 def watch(self):
    active=False;last_health=0;last_sig=None;d={};retry=0
    while not self.closed.is_set():
        try:
            now=time.monotonic()
            if not met.META.exists():active=False;last_health=0
            elif now-last_health>=3:active=met.health();last_health=now
            if active:
                sig=tuple(f.stat().st_mtime_ns if f.exists() else 0 for f in (met.EVENTS,met.LOG))
                if sig!=last_sig:
                    last_sig=sig;d=met.latest();retry=now+.9
                if d.get("phase")=="done" and retry and now>=retry and (d.get("input") is None or d.get("cached") is None):
                    d=met.enrich(d);retry=0
            else:d={};last_sig=None
            self.events.put((active,d.copy()))
        except Exception:pass
        self.closed.wait(.4)
 def toggle_login(self):
    try:
        if self.active or link.compatible():link.login(not self.login)
        self.login=not self.login
        self.status='登录重连将在启用后生效。' if self.login else '已取消登录重连，手动打开面板仍能重连。'
    except (OSError,RuntimeError):self.status='登录启动项未能更新，原设置保留。'
    self.render()
 def change(self,mode):
    if not link.compatible():
        self.status='请先还原旧版，再使用新版启用。';self.render();return
    try:
        link.switch(mode);self.mode=mode
        self.status='已切到直通。下次请求沿用客户端档位。' if mode=='direct' else '自动调档已开启，下一次请求生效。'
    except OSError:self.status='无法保存模式，未切换。'
    self.render()
 def auto(self):
    if self.active:self.change('auto');return
    self.hold=False;self.failures=0
    self.run('enable')
 def stop(self):
    if self.active:self.change('direct')
 def uninstall(self):
    if not messagebox.askokcancel('彻底停用并还原','此操作会停止服务，移除登录重连，并还原原配置。已绑定路由的对话会断开。只想停用自动调档，请取消并选择直通。',parent=self.root):return
    self.hold=True;self.run('restore')
 def run(self,mode):
    if mode in ('test','benchmark'):
        count=2 if mode=='test' else 10
        if not messagebox.askokcancel('确认测试',f'即将使用现有登录发起 {count} 次真实模型请求，消耗账号额度。',parent=self.root):return
    resume=mode=='enable' and link.compatible()
    flags=[]
    if mode=='enable':
        if resume:flags.append('--resume')
        elif self.login:flags.append('--login-start')
    filename={'enable':'activation.log','restore':'restore.log','test':'live-test.txt','benchmark':'benchmark-log.txt'}[mode]
    path=ROOT/filename
    try:
        with path.open('wb') as out:
            p=subprocess.Popen([str(PY),'-B','-u',str(ROOT/'router.py'),'--'+mode,'--managed',*flags],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        self.status='无法启动，请检查 Python 3.11 及文件夹权限。';self.render();return
    self.jobs[mode]=(p,path)
    self.waiting=mode=='enable' and not resume
    self.status={'enable':'正在重新连接固定端口…' if resume else '正在启动本地路由，无需退出 ChatGPT。','restore':'正在恢复原始配置…','test':'正在测试连接，请稍候…','benchmark':'正在对比 4 组任务，请稍候…'}[mode];self.render()
 def tick(self):
    if (ROOT/'show.panel').exists():
        try:(ROOT/'show.panel').unlink();self.show()
        except OSError:pass
    active=self.active;data=self.data
    if not self.checked and self.events.empty():
        self.root.after(150,self.tick);return
    while not self.events.empty():active,data=self.events.get()
    if active!=self.active or not self.checked:
        self.active=active;self.checked=True
        if active:
            self.waiting=False;self.ready_since=time.monotonic();self.mode=link.mode()
            self.status="已连接。下一次请求将自动选择推理档位。" if self.mode=="auto" else "已连接。直通模式沿用客户端的推理档位。"
        else:
            self.top.withdraw();self.status='路由未连接。请先恢复配置。' if met.META.exists() else '可直接开启自动调档，无需关闭 ChatGPT。'
    if active and data!=self.data and data and not (set(self.jobs)-{"enable"}):
        if data.get("phase")=="done":self.status="自动调档将按任务难度选择推理强度。" if self.mode=='auto' else "直通模式保留客户端设置，仍可查看用量。" 
        elif data.get("phase")=="pending":self.status="已收到客户端请求，正在等待模型响应。"
        elif data.get("phase")=="error":self.status=problem(data)+"  ·  "+(channel(data) or "未确认连接")+"，详见 desktop-test.txt。"
    self.data=data
    for mode,(proc,path) in list(self.jobs.items()):
        rc=proc.poll()
        if rc is None:continue
        del self.jobs[mode]
        if mode=='enable':
            self.waiting=False
            if met.META.exists():
                self.failures+=1;self.retry_at=time.monotonic()+min(30,2**min(self.failures,5))
                self.active=False;self.top.withdraw()
        if mode=='restore':self.hold=False
        if rc:
            self.status='操作未完成，请查看 '+path.name
            if mode=='enable' and path.exists() and 'Port 14036 unavailable' in path.read_text(encoding='utf8',errors='replace'):
                self.status='端口 14036 已被占用，请检查 activation.log。'
            self.show()
        elif mode=='restore':self.status='已恢复，请重新启动 ChatGPT。'
        elif mode=='test':self.status='连接测试通过，详情见 live-test.txt。'
        elif mode=='benchmark':self.status='用量对比完成，可随时查看上次报告。'
        if mode in ('test','benchmark'):self.show()
        if mode=='benchmark' and not rc:
            if getattr(self,'results',None) and self.results.winfo_exists():self.results.destroy()
            self.report()
    if self.active:
        self.mode=link.mode()
        if self.ready_since and time.monotonic()-self.ready_since>10:self.failures=0
    elif not self.hold and not self.jobs and met.META.exists() and self.failures<4 and time.monotonic()>=self.retry_at and link.compatible():
        self.run('enable')
    sig=(self.active,str(self.data),self.checked,self.status,self.waiting,self.mode,tuple(self.jobs))
    if self.last!=sig:self.last=sig;self.render()
    if self.checked and not self.active and not self.jobs and self.root.state()=='withdrawn':
        if met.META.exists():self.show()
        else:self.quit();return
    self.root.after(250,self.tick)
def main():
    if '--login' in sys.argv and not link.compatible():return
    lock=(ROOT/'panel.lock').open('a+b')
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        if '--watch' not in sys.argv and '--login' not in sys.argv:(ROOT/'show.panel').touch()
        return
    os.chdir(ROOT)
    root=tk.Tk()
    panel=Panel(root,'--watch' in sys.argv or '--login' in sys.argv)
    root.mainloop()
if __name__=='__main__':main()

