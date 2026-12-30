"""Offline preference and routing regression tests for AutoShift 8."""
import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
import policy,router

class Options(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'prefs.json'
        opt=patch.object(policy,'OPTIONS',self.path)
        opt.start()
        self.addCleanup(opt.stop)

    def choose(self,text,level='medium',custom=True):
        body={'model':'mock','reasoning':{'effort':level},'input':[{'role':'user','content':text}]}
        return router.route(body,None,custom=custom)[1]

    def test_range(self):
        for lo in policy.LEVELS:
            for hi in policy.LEVELS[policy.LEVELS.index(lo):]:
                for strategy in policy.STRATEGIES:
                    opts=dict(policy.DEFAULTS,minimum=lo,maximum=hi,strategy=strategy)
                    for k in policy.LEVELS:
                        v=policy.bounded(k,True,opts)
                        self.assertLessEqual(policy.LEVELS.index(lo),policy.LEVELS.index(v))
                        self.assertLessEqual(policy.LEVELS.index(v),policy.LEVELS.index(hi))
                        self.assertNotEqual(policy.bounded(k,False,opts),'xhigh')
    def test_profiles(self):
        for strategy,v in zip(policy.STRATEGIES,['medium','low','high']):
            self.path.write_text(json.dumps(dict(policy.DEFAULTS,strategy=strategy)))
            self.assertEqual(self.choose('写一个脚本'),v)
            self.assertEqual(self.choose('写一个脚本',custom=False),'medium')
    def test_preserve(self):
        self.path.write_text(json.dumps(dict(policy.DEFAULTS,minimum='high')))
        self.assertEqual(self.choose('你好'),'high')
        self.assertEqual(self.choose('你好','ultra'),'ultra')
        self.assertEqual(self.choose(''),'medium')
        self.assertEqual(self.choose('你好',custom=False),'low')
    def test_fallback(self):
        for value in ('bad','null','{}',json.dumps(dict(policy.DEFAULTS,minimum='high',maximum='low'))):
            self.path.write_text(value)
            self.assertEqual(policy.preferences(),policy.DEFAULTS)
    def test_support(self):
        self.path.write_text(json.dumps(dict(policy.DEFAULTS,minimum='xhigh')))
        with patch.object(router,'SUPPORTED',set()):
            self.assertEqual(self.choose('你好'),'high')
        with patch.object(router,'SUPPORTED',{'mock'}):
            self.assertEqual(self.choose('你好'),'xhigh')
if __name__=='__main__':unittest.main()
