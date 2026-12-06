import unittest,tempfile
from pathlib import Path
import server as s
class Game(unittest.TestCase):
 def setUp(self):
  s.rooms.clear();s.history=[];s.HISTORY=Path(tempfile.mkdtemp())/'history.json';self.a=s.handle(dict(op='create',name='0',count=15,mafiaCount=4,roles=s.special));self.code=self.a['code'];self.r=s.rooms[self.code];self.tokens=[self.a['token']]+[s.handle(dict(op='join',code=self.code,name=str(i)))['token'] for i in range(1,15)];self.call(0,'start');self.roles=['زعيم المافيا','عضو المافيا','حامي المافيا','شرطي','دكتور','القناص','المنقذ','المستعلم','الكتوم','عضو المافيا']+['مواطن صالح']*5
  for k,role in zip(self.tokens,self.roles):self.r['players'][k]['role']=role
 def call(self,i,op,j=None,**kw):return s.handle(dict(code=self.code,token=self.tokens[i],op=op,target=self.r['players'][self.tokens[j]]['id'] if j is not None else None,**kw))
 def p(self,i):return self.r['players'][self.tokens[i]]
 def test_night(self):
  self.call(0,'attack',4);self.call(1,'attack',4);self.call(4,'heal',4);self.call(2,'guard',1);self.call(5,'shoot',1);self.call(3,'inspect',0);self.call(8,'mute',10);self.call(0,'next');self.assertTrue(self.p(4)['alive']);self.assertTrue(self.p(1)['alive']);self.assertIn('مواطن صالح',self.p(3)['info']);self.assertTrue(self.p(10)['muted']);self.assertEqual(self.p(5)['used'],1);self.assertEqual(self.p(8)['used'],1);self.assertIsNone(self.call(10,'voice')['group']);self.call(0,'next');self.assertRaises(ValueError,self.call,10,'vote',1)
 def test_rescue_query_vote(self):
  self.call(0,'next');self.call(7,'query',7);self.call(7,'query',7);self.assertRaises(ValueError,self.call,7,'query',7);self.call(0,'next');self.call(10,'vote',1);self.call(11,'vote',1);self.call(0,'next');self.call(6,'rescue',1);self.call(0,'next');self.assertTrue(self.p(1)['alive']);self.assertEqual(self.p(6)['used'],1)
 def test_voice_privacy(self):
  self.assertEqual(self.call(0,'voice')['group'],'mafia');self.assertIsNone(self.call(3,'voice')['group']);self.assertRaises(ValueError,self.call,0,'signal',3,payload={});self.call(0,'signal',1,payload={'candidate':{}});self.assertEqual(len(self.call(1,'voice')['signals']),1);self.call(0,'next');self.assertEqual(self.call(3,'voice')['group'],'public');self.assertTrue(all(x['role'] is None for x in self.call(3,'state')['players']))
 def test_limits_win(self):
  self.p(5)['used']=2;self.p(8)['used']=2;self.assertRaises(ValueError,self.call,5,'shoot',1);self.assertRaises(ValueError,self.call,8,'mute',1);self.call(0,'attack',10);self.call(0,'next');self.assertFalse(self.p(10)['alive']);
  for i in [0,1,2,9]:self.p(i)['alive']=False
  self.call(0,'next');self.assertEqual(self.r['phase'],'انتهت');self.assertEqual(self.r['notice'],'فاز المواطنون')
if __name__=='__main__':unittest.main()
