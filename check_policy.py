import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import decide,cache,classify
from bench import cases
def pick(texts,sid=None,old='medium',supported=True):
    return decide({"input":[{"role":"user","content":[{"type":"input_text","text":s}]} for s in texts]},sid,old,supported)
class Tests(unittest.TestCase):
 def setUp(self):cache.clear()
 def test_bench(self):
    self.assertEqual([classify(t) for _,t,_ in cases],['low','medium','high','xhigh'])
 def test_history_and_reset(self):
    a=['排查并发死锁','继续']
    self.assertEqual(pick(a),'high')
    self.assertEqual(pick(a+['还是不行']),'xhigh')
    self.assertEqual(pick(a+['还是不行','继续']),'xhigh')
    self.assertEqual(pick(a+['还是不行','翻译架构一词']),'low')
 def test_no_leak(self):
    self.assertEqual(pick(['排查并发死锁'],'a'),'high')
    self.assertEqual(pick(['继续'],'b'),'medium')
    self.assertEqual(pick(['继续'],'a'),'high')
 def test_escalation(self):
    self.assertEqual(pick(['修复按钮颜色','仍然失败']),'high')
    self.assertEqual(pick(['修复按钮颜色','仍然失败','还是不行']),'xhigh')
 def test_large(self):
    self.assertEqual(pick(['设计分布式架构并分析跨服务事务、并发死锁和回滚']),'xhigh')
 def test_fallback(self):
    self.assertEqual(pick(['设计分布式架构并分析跨服务事务、并发死锁和回滚'],supported=False),'high')
 def test_manual(self):
    self.assertEqual(pick(['翻译英文'],old='max'),'max')
 def test_system(self):
    self.assertEqual(pick(['# AGENTS.md instructions 关于架构和调试','你好']),'low')
 def test_literal(self):
    for text in ('你回复ok','你回复 OK。','请你只回复“OK”即可','只回收到','直接输出123','请回复：ＯＫ！','回复「已收到」','reply with OK','只回复 OK，不要解释。'):
        with self.subTest(text=text):
            self.assertEqual(pick(['设计分布式事务架构，排查并发死锁',text],old='xhigh'),'low')
 def test_not_literal(self):
    for text in ('你回复ok之后继续排查死锁','排查并发问题，最后只回复 OK','你回复ok了吗','判断是否有错误，只回yes或no','请回复你对架构的分析'):
        with self.subTest(text=text):self.assertNotEqual(pick([text]),'low')
 def test_session_override(self):
    self.assertEqual(pick(['设计分布式架构并排查死锁'],'abc'),'xhigh')
    self.assertEqual(pick(['你回复ok'],'abc',old='xhigh'),'low')

if __name__=='__main__':unittest.main()

