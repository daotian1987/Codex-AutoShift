"""Small paired live test. No conversation text or answers are persisted."""
import json,os,re
from pathlib import Path
from policy import classify
cases=[
 ("translate","翻译英文单词 apple 为最常见的简体中文水果名。","苹果"),
 ("code","阅读 Python 代码，给出最后的十进制整数：a=[1,2,3,4]; b=a; a[1:3]=a[::-1]; b.pop(2); print(sum((i+1)*v for i,v in enumerate(a)))","39"),
 ("locks","分析并发死锁。线程 A 依次获得锁 1、2、3，B 依次获得 3、4，C 依次获得 4、1。各线程均持有已得的锁直至拿全。有无可能所有线程都阻塞？有则答YES，否则答NO。","YES"),
 ("schedule","求一个调度问题的最优解。两台相同的机器上有 7 个不可中断任务，耗时依次为 2,3,5,7,11,13,17。每台机器同时至多执行一个任务，必须完成全部任务，不能拆分。求最小完工时间，只给十进制整数。","29")]
def benchmark(server,send,wait,model,supported):
    if model not in supported:raise RuntimeError("No XHigh for selected model")
    target=Path(__file__).with_name("benchmark-result.json")
    data={"model":model,"results":[],"complete":False}
    def save():
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2),encoding="utf8");tmp.replace(target)
    previous=target.with_name("benchmark-last.json")
    if target.exists():
        try:
            prior=target.read_bytes()
            if json.loads(prior).get("complete") is True:
                tmp=previous.with_suffix(".tmp");tmp.write_bytes(prior);tmp.replace(previous)
        except (ValueError,AttributeError):pass
    save()
    totals={m:[0,0,0,0] for m in ("low","high","auto")}
    for j,(label,prompt,answer) in enumerate(cases):
        selected=classify(prompt,'medium')
        seen={}
        order=[("auto",selected)]+[(v,v) for v in ("low","high") if v!=selected]
        if j%2:order.reverse()
        for mode,eff in order:
            print("measurement",label,mode,eff,flush=True)
            reply=[]
            server.capture=reply.append
            server.fixed=None if mode=="auto" else eff
            server.sent.clear()
            ident=100+j*10+len(seen)*2
            send(ident,"thread/start",dict(model=model,modelProvider="local_effort",ephemeral=True,sandbox="read-only",approvalPolicy="never",cwd=os.getcwd()))
            t=wait(ident)
            if t["modelProvider"]!="local_effort":raise RuntimeError("Provider mismatch")
            send(ident+1,"turn/start",dict(threadId=t["thread"]["id"],input=[dict(type="text",text=prompt+" 不调用工具。仅输出最终答案，不要解释或标点。")],effort="medium"))
            wait(ident+1);wait(None)
            if len(reply)!=1 or server.sent!=[eff]:raise RuntimeError("Route mismatch or multi-step sample")
            r=reply[0];u=r.get("usage") or {}
            if (r.get("reasoning") or {}).get("effort")!=eff:raise RuntimeError("Missing or mismatched server effort")
            text="".join(c.get("text","") for x in r.get("output",[]) if x.get("type")=="message" for c in x.get("content",[]))
            if not text:text=getattr(server,"answer","")
            values=[u.get("total_tokens"),(u.get("output_tokens_details") or {}).get("reasoning_tokens"),u.get("input_tokens"),u.get("output_tokens")]
            if not all(isinstance(v,int) for v in values):raise RuntimeError("Incomplete usage")
            ok=text.strip().strip("`。.! ").upper()==answer if text else None
            row=dict(task=label,effort=eff,automatic=mode=="auto",total=values[0],reasoning=values[1],input=values[2],output=values[3],correct=ok)
            data["results"].append(row);save();seen[eff]=values
            print("sample",row,flush=True)
        for mode,counts in totals.items():
            for k,v in enumerate(seen[selected if mode=="auto" else mode]):counts[k]+=v
    data["totals"]={m:dict(zip(["total","reasoning","input","output"],vs)) for m,vs in totals.items()}
    data["complete"]=True;save()
    print("TOTALS",data["totals"])
    for m in ("low","high"):
        print("Total token saving vs",m,round((1-totals['auto'][0]/totals[m][0])*100,2),"%")
    return 0
