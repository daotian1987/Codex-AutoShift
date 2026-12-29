# -*- coding: utf-8 -*-
import sys,os,time,ctypes,threading,subprocess,msvcrt,queue,json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
import metrics as met
import continuity as link
ROOT=met.DIR
PY=Path(sys.executable).with_name('python.exe')
bg='#F3F7F5';dk='#0A322E';mint='#94F6B8';ink='#12382F';grey='#58766E'
def name(s):return {'xhigh':'XHigh'}.get(s,(s or '—').capitalize())
def number(n):return '—' if n is None else f'{n:,}'
def rounded(c,x,y,w,h,r,color,tags=()):
    c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,smooth=True,splinesteps=24,tags=tags)
def text(c,x,y,s,size=10,col=ink,bold=False,anchor='w',font='Microsoft YaHei UI',**kw):
    return c.create_text(x,y,text=s,font=(font,-size,'bold' if bold else 'normal'),fill=col,anchor=anchor,**kw)
def card(c,x,y,w,h,label,sub,cmd,primary=False,enabled=True):
    color=('#08674F' if enabled else '#CDE1D9') if primary else '#FFFFFF'
    fg=('#FFFFFF' if primary else ink) if enabled else '#69847B'
    tag='b'+str(x)+'_'+str(y)
    rounded(c,x,y,w,h,15,color,tag)
    text(c,x+18,y+24,label,16,fg,True,tags=tag)
    text(c,x+18,y+49,sub,12,'#BEF4D7' if primary and enabled else grey,tags=tag)
    text(c,x+w-18,y+23,'›',24,fg,False,'e','Segoe UI',tags=tag)
    if enabled:
        c.tag_bind(tag,'<Button-1>',lambda e:cmd())
        c.tag_bind(tag,'<Enter>',lambda e:c.configure(cursor='hand2'))
        c.tag_bind(tag,'<Leave>',lambda e:c.configure(cursor=''))
class Panel:
 def __init__(self,root,watch=False,testing=False):
    self.root=root; self.testing=testing
    self.top=tk.Toplevel(root);self.top.withdraw();self.top.overrideredirect(True);self.top.attributes('-topmost',True)
    self.top.configure(bg=dk);self.short=False
    self.logo=tk.PhotoImage(file=str(ROOT/'AutoShift48.png'))
    self.small=tk.PhotoImage(file=str(ROOT/'AutoShift32.png'))
    root.title('Codex AutoShift   ·   控制中心');root.configure(bg=bg);root.resizable(False,False)
    root.iconbitmap(str(ROOT/'AutoShift.ico'));root.protocol('WM_DELETE_WINDOW',self.close)
    root.geometry('466x528')
    self.c=tk.Canvas(root,width=466,height=528,bg=bg,highlightthickness=0);self.c.pack()
    self.f=tk.Canvas(self.top,width=326,height=208,bg=dk,highlightthickness=0);self.f.pack()
    self.f.bind('<ButtonPress-1>',self.dragstart);self.f.bind('<B1-Motion>',self.drag)
    self.f.bind('<ButtonRelease-1>',self.release);self.f.bind('<Button-3>',lambda e:self.show())
    self.f.configure(cursor='fleur')
    self.x=max(0,root.winfo_screenwidth()-356);self.y=86
    try:
        x,y=json.loads((ROOT/'position.json').read_text());self.move(x,y)
    except Exception:pass
    self.login=link.login_enabled() if met.META.exists() else False
    self.mode=link.mode();self.retry_at=0;self.failures=0;self.hold=False;self.ready_since=None
    self.active=False;self.checked=False;self.data={};self.jobs={};self.status='正在检查本地路由…'
    self.waiting=False;self.events=queue.Queue();self.closing=False;self.last=None
    self.closed=threading.Event()
    if watch:root.withdraw()
    if not testing:
        threading.Thread(target=self.watch,daemon=True).start()
        root.after(200,self.tick)
    self.render()
 def move(self,x,y):
    self.x=max(0,min(int(x),self.root.winfo_screenwidth()-326))
    self.y=max(0,min(int(y),self.root.winfo_screenheight()-(48 if self.short else 208)))
    self.top.geometry(f'326x{48 if self.short else 208}+{self.x}+{self.y}')
 def dragstart(self,e):self.offset=e.x,e.y;self.dragged=False
 def drag(self,e):
    x=e.x_root-self.offset[0];y=e.y_root-self.offset[1]
    if abs(x-self.x)+abs(y-self.y)>3:self.dragged=True
    if self.dragged:self.move(x,y)
 def release(self,e):
    if getattr(self,'dragged',False):
        try:(ROOT/'position.json').write_text(json.dumps([self.x,self.y]))
        except OSError:pass
    elif e.x>=282 and e.y<48:self.short=not self.short;self.floatdraw()
    else:self.show()
 def show(self):
    self.root.deiconify();self.root.lift();self.root.focus_force()
 def close(self):
    if self.active or self.jobs or self.waiting:self.root.withdraw()
    else:self.quit()
 def quit(self):
    self.closed.set();self.root.destroy()
 def render(self):
    c=self.c;c.delete('all');c.configure(cursor='')
    c.create_image(24,20,image=self.logo,anchor='nw')
    text(c,84,35,'Codex AutoShift',22,ink,True);text(c,85,59,'本地控制中心    /    V7.1',12,grey)
    on=self.active
    need=met.META.exists() or (met.HOME/'local_effort_loopback.json').exists() or (met.HOME/'config.before_local_effort.toml').exists()
    tag=(('自动调档' if self.mode=='auto' else '直通模式') if on else '启动中' if self.waiting else '重连中' if 'enable' in self.jobs else '未连接' if need else '未开启') if self.checked else '检测中'
    rounded(c,341,27,101,32,16,'#D7F5E5' if on else '#E4ECE8')
    c.create_oval(354,40,362,48,fill='#0B9353' if on else '#879E96',outline='')
    text(c,395,43,tag,13,ink,True,'center')
    rounded(c,24,87,418,91,16,dk)
    text(c,42,110,'127.0.0.1  ·  14036     /     '+tag,12,mint,True)
    text(c,42,143,self.status,13,'#FFFFFF',False,width=382)
    busy=bool(set(self.jobs)-{"enable"}) or self.waiting or not self.checked
    ready=on and not busy
    card(c,24,194,202,73,'开启自动调档' if not need or on else '重新连接','按任务选择推理强度' if on or not need else '保留上次模式与地址',self.auto,True,not busy and (not on or self.mode!='auto'))
    card(c,240,194,202,73,'关闭调档 · 直通','保持旧对话连接',self.stop,False,ready and self.mode!='direct')
    card(c,24,281,202,73,'连接测试','2 次真实模型请求',lambda:self.run('test'),False,not busy)
    card(c,240,281,202,73,'用量对比','10 次真实模型请求',lambda:self.run('benchmark'),False,not busy)
    text(c,26,382,('☑  ' if self.login else '☐  ')+'启用后随 Windows 登录自动重连',14,ink,True,tags='login')
    if not busy:
        c.tag_bind('login','<Button-1>',lambda e:self.toggle_login())
        c.tag_bind('login','<Enter>',lambda e:c.configure(cursor='hand2'))
        c.tag_bind('login','<Leave>',lambda e:c.configure(cursor=''))
    text(c,26,412,'直通模式不改变请求档位，悬浮窗仍显示用量。',12,grey)
    text(c,26,435,'如需移除本地路由，请彻底停用。旧对话可能会断开。',12,grey)
    c.create_line(24,459,442,459,fill='#D8E6E0')
    for x,label,cmd in [(26,'使用说明',lambda:os.startfile(str(ROOT/'使用说明.md'))),(120,'文件夹',lambda:os.startfile(str(ROOT))),(207,'彻底停用并还原',self.uninstall),(359,'收起面板' if on else '关闭面板',self.close)]:
        warn=label.startswith('彻底')
        i=text(c,x,492,label,13,('#A24930' if need and not busy else grey) if warn else '#087657',True)
        if warn and (busy or not need):continue
        c.tag_bind(i,'<Button-1>',lambda e,fn=cmd:fn())
        c.tag_bind(i,'<Enter>',lambda e:c.configure(cursor='hand2'))
        c.tag_bind(i,'<Leave>',lambda e:c.configure(cursor=''))
    if on:self.floatdraw()
 def floatdraw(self):
    c=self.f;c.delete('all');d=self.data
    self.move(self.x,self.y)
    c.create_image(10,8,image=self.small,anchor='nw')
    phase=d.get('phase')
    actual=name(d.get('actual'));old=name(d.get('old'))
    r=met.rate(d); pct='—' if r is None else f'{r:.2f}%'
    if phase=='pending':actual='请求中'
    if phase=='error':actual='失败'
    text(c,50,24,old+' → '+actual if self.short else ('自动调档' if self.mode=='auto' else '直通模式'),14,'#F8FFF9',True)
    if self.short:
        text(c,277,24,number(d.get('total'))+' T   '+pct,12,mint,True,'e','Segoe UI')
    else:
        stamp=time.strftime('%H:%M:%S',time.localtime(d['stamp'])) if d else '等待请求'
        text(c,272,24,stamp,13,'#B3D9C9',False,'e')
        c.create_oval(198,20,205,27,fill='#FFBC79' if phase=='error' else mint,outline='')
    text(c,303,23,'＋' if self.short else '−',18,'#DEFAED',True,'center')
    if not self.short:
        c.create_line(16,47,310,47,fill='#27534A')
        for x,label,val in [(17,'界面档位',name(d.get('client'))),(120,'请求原档',old),(223,'实际档位',actual)]:
            text(c,x,66,label,12,'#AECDC4');text(c,x,89,val,18,mint if x==223 else '#FFFFFF',True)
        text(c,17,119,'Token 消耗',12,'#AECDC4');text(c,309,119,'缓存命中率',12,'#AECDC4',False,'e')
        text(c,16,143,number(d.get('total')),23,'#FFFFFF',True,'w','Segoe UI')
        text(c,309,143,pct,23,mint,True,'e','Segoe UI')
        c.create_rectangle(17,164,309,168,fill='#29544D',outline='')
        if r:c.create_rectangle(17,164,17+2.92*r,168,fill=mint,outline='')
        text(c,17,187,'路由目标  '+name(d.get('target')),12,'#C1E5D9')
        text(c,309,187,'推理 Token  '+number(d.get('reasoning')),12,'#C1E5D9',False,'e')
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
                if d.get("phase")=="done" and retry and now>=retry:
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
            self.status="本地路由已就绪。请在原对话重试，核对请求状态。"
        else:
            self.top.withdraw();self.status='路由未连接。请先恢复配置。' if met.META.exists() else '可直接开启自动调档，无需关闭 ChatGPT。'
    if active and data!=self.data and data and not (set(self.jobs)-{"enable"}):
        if data.get("phase")=="done":self.status="最近一次请求已完成，服务端档位为 "+name(data.get("actual"))+"。"
        elif data.get("phase")=="pending":self.status="已收到客户端请求，正在等待模型响应。"
        elif data.get("phase")=="error":self.status="本地路由已收到请求，但上游未正常完成。"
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
            if mode=='enable' and 'Port 14036 unavailable' in path.read_text(encoding='utf8',errors='replace'):
                self.status='端口 14036 已被占用，请检查 activation.log。'
            self.show()
        elif mode=='restore':self.status='已恢复，请重新启动 ChatGPT。'
        elif mode=='test':self.status='连接测试通过，详情见 live-test.txt。'
        elif mode=='benchmark':self.status='测试完成，结果见 benchmark-result.json。'
        if mode in ('test','benchmark'):self.show()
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

