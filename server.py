from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import json,secrets,random,threading,os,time,io,base64
from pathlib import Path
HISTORY=Path(__file__).resolve().parent / "history.json"
try: history=json.loads(HISTORY.read_text())
except Exception: history=[]
from collections import Counter
os.chdir(os.path.join(os.path.dirname(__file__),'public'))
rooms={}; lock=threading.RLock(); mafia={'زعيم المافيا','عضو المافيا','حامي المافيا'}
class Handler(SimpleHTTPRequestHandler):
 def do_POST(self):
  try:
   d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
   with lock: out=handle(d)
   status=200
  except Exception as e: out={'error':str(e)};status=400
  b=json.dumps(out,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.end_headers();self.wfile.write(b)
def require(v,msg):
 if not v: raise ValueError(msg)
special=['زعيم المافيا','حامي المافيا','شرطي','دكتور','القناص','المنقذ','المستعلم','الكتوم']
def config(d):
 n=d.get('count');m=d.get('mafiaCount');roles=d.get('roles')
 require(type(n)==int and 4<=n<=15 and type(m)==int and 1<=m<n-m,'عدد اللاعبين أو المافيا غير صالح')
 require(isinstance(roles,list) and all(x in special for x in roles) and len(set(roles))==len(roles),'الشخصيات غير صالحة')
 a=sum(x in mafia for x in roles);b=len(roles)-a
 require(a<=m and b<=n-m,'عدد الشخصيات يتجاوز الفريق')
 require('حامي المافيا' not in roles or m>1,'يلزم عضو أو زعيم مع حامي المافيا')
 return {'count':n,'mafiaCount':m,'roles':roles}
def handle(d):
 op=d.get('op');code=d.get('code');
 if op in ('create','join'):
  name=d.get('name','').strip()[:24];require(name,'أدخل اسمك')
  if op=='create':
   cfg=config(d);code=secrets.token_hex(3).upper();rooms[code]={'players':{},'phase':'انتظار','round':0,'moves':{},'notice':'','pending':None,'config':cfg,'locked':False,'paused':False,'host':None,'deadline':0,'remaining':0,'durations':{'ليل':60,'نهار':120,'تصويت':30,'إنقاذ':15},'chat':[],'recorded':False,'signals':[]}
  r=rooms.get(code);require(r and r['phase']=='انتظار','الغرفة غير متاحة');require(not r['locked'],'الغرفة مقفلة');require(len(r['players'])<r['config']['count'],'الغرفة ممتلئة');pid=secrets.token_urlsafe(24);r['players'][pid]={'id':secrets.token_hex(8),'name':name,'alive':True,'muted':False,'role':None,'used':0,'info':''};
  if r['host'] is None:r['host']=pid
  return {'code':code,'token':pid}
 r=rooms.get(code);pid=d.get('token');require(r and pid in r['players'],'جلسة غير صالحة');ps=r['players'];p=ps[pid];host=pid==r['host'];phase=r['phase'];role=p['role'];actions=[]
 def add(op,label,targets): actions.append({'op':op,'label':label,'targets':[{'id':ps[k]['id'],'name':ps[k]['name']} for k in targets]})
 alive=[k for k,v in ps.items() if v['alive']];others=[k for k in alive if k!=pid]
 if p['alive'] and not r['paused']:
  if phase=='ليل':
   if role in mafia-{'حامي المافيا'}:add('attack','اختيار المافيا',[k for k in alive if ps[k]['role'] not in mafia])
   if role=='حامي المافيا':add('guard','حماية المافيا',[k for k in alive if ps[k]['role'] in mafia])
   if role=='دكتور':add('heal','حماية لاعب',alive)
   if role=='شرطي':add('inspect','تحقيق',others)
   if role=='القناص' and p['used']<2:add('shoot','قدرة القناص',others)
   if role=='الكتوم' and p['used']<2:add('mute','إسكات لاعب',others)
  if phase=='تصويت' and not p['muted']:add('vote','التصويت',others)
  if phase=='إنقاذ' and role=='المنقذ' and p['used']<1 and r['pending']:add('rescue','إنقاذ اللاعب',[r['pending']])
  if phase in ('نهار','تصويت') and role=='المستعلم' and p['used']<2:add('query','استعلام',[pid])
 def voice_group(k):
  v=ps[k]
  if r['paused'] or not v['alive'] or v['muted']:return None
  if phase in ('انتظار','نهار'):return 'public'
  if phase=='ليل' and v['role'] in mafia:return 'mafia'
  return None
 group=voice_group(pid)
 if op=='voice':
  peers=[{'id':v['id'],'name':v['name']} for k,v in ps.items() if k!=pid and group and voice_group(k)==group]
  signals=r.setdefault('signals',[]); now=time.time(); signals[:]=[x for x in signals if now-x['time']<30]
  incoming=[x for x in signals if x['to']==p['id'] and any(y['id']==x['from'] for y in peers)]
  signals[:]=[x for x in signals if x['to']!=p['id']]
  return {'id':p['id'],'group':group,'peers':peers,'signals':incoming}
 if op=='signal':
  target=next((k for k,v in ps.items() if v['id']==d.get('target')),None)
  require(group and target and target!=pid and voice_group(target)==group,'الصوت غير متاح')
  payload=d.get('payload');require(isinstance(payload,dict) and len(json.dumps(payload))<24000,'إشارة غير صالحة')
  r.setdefault('signals',[]).append({'from':p['id'],'to':ps[target]['id'],'payload':payload,'time':time.time()});r['signals']=r['signals'][-1000:];return {}
 if op=='state':return {'deadline':r['deadline'],'remaining':r['remaining'],'durations':r['durations'],'history':history[-30:],'chat':[x for x in r['chat'] if x['round']==r['round'] and role in mafia and phase=='ليل' and p['alive']],'locked':r['locked'],'paused':r['paused'],'config':r['config'],'phase':phase,'round':r['round'],'host':host,'role':role,'notice':r['notice']+' '+p['info'],'actions':actions,'players':[{'slot':i,'self':k==pid,'name':v['name'],'alive':v['alive'],'muted':v['muted'],'role':v['role'] if phase=='انتهت' else None} for i,(k,v) in enumerate(ps.items())]}
 if op=='chat':
  require(phase=='ليل' and role in mafia and p['alive'] and not r['paused'],'غير مسموح');msg=str(d.get('message','')).strip()[:250];require(msg,'رسالة فارغة');r['chat'].append({'name':p['name'],'message':msg,'round':r['round']});r['chat']=r['chat'][-100:];return {}
 if op=='qr':
  import qrcode
  url=str(d.get('url',''))[:1000];b=io.BytesIO();qrcode.make(url).save(b,format='PNG');return {'image':'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()}
 if op=='timers':
  require(host and phase=='انتظار','قبل البداية فقط');v=d.get('durations',{});require(all(type(v.get(k))==int and 10<=v[k]<=600 for k in r['durations']),'المدة 10 إلى 600 ثانية');r['durations']=v;return {}
 if op in ('lock','pause','remove','reset','end','configure'):
  require(host,'للمضيف فقط')
  if op=='lock':require(phase=='انتظار','قبل البداية فقط');r['locked']=not r['locked']
  if op=='pause':require(phase not in ('انتظار','انتهت'),'مرحلة غير صالحة');r['paused']=not r['paused'];r['remaining']=max(0,r['deadline']-time.time()) if r['paused'] else r['remaining'];r['deadline']=r['deadline'] if r['paused'] else time.time()+r['remaining']
  if op=='remove':
   require(phase=='انتظار','قبل البداية فقط');i=d.get('target');require(type(i)==int and 0<=i<len(ps),'لاعب غير صالح');k=list(ps)[i];require(k!=pid,'لا يمكن حذف المضيف');del ps[k]
  if op=='configure':
   require(phase=='انتظار','قبل البداية فقط');cfg=config(d);require(cfg['count']>=len(ps),'العدد أقل من المنضمين');r['config']=cfg
  if op=='reset':
   for v in ps.values():v.update(alive=True,muted=False,role=None,used=0,info='')
   r.update(phase='انتظار',round=0,moves={},pending=None,notice='',paused=False,locked=False,recorded=False,chat=[],signals=[],deadline=0)
  if op=='end':require(phase not in ('انتظار','انتهت'),'مرحلة غير صالحة');r.update(phase='انتهت',notice='أنهى المضيف المباراة',paused=False,moves={})
  return {}
 require(not r['paused'],'المباراة متوقفة مؤقتاً')
 if op=='start':
  cfg=r['config'];require(host and phase=='انتظار' and len(ps)==cfg['count'],'انتظر اكتمال عدد اللاعبين');deck=list(cfg['roles']);a=sum(x in mafia for x in deck);b=len(deck)-a;deck+=['عضو المافيا']*(cfg['mafiaCount']-a)+['مواطن صالح']*(cfg['count']-cfg['mafiaCount']-b);random.SystemRandom().shuffle(deck)
  for v,rr in zip(ps.values(),deck):v['role']=rr
  r.update(phase='ليل',round=1,deadline=time.time()+r['durations']['ليل']);return {}
 if op=='next':
  require(host,'للمضيف فقط');moves=r['moves'];
  def targets(kind):return [t for (k,o),t in moves.items() if o==kind]
  def top(kind):
   c=Counter(targets(kind));a=c.most_common();return a[0][0] if a and (len(a)==1 or a[0][1]>a[1][1]) else None
  if phase=='ليل':
   for v in ps.values():v['muted']=False
   dead=set();t=top('attack');
   if t and t not in targets('heal'):dead.add(t)
   for t in targets('shoot'):
    if t not in targets('guard') and t not in targets('heal'):dead.add(t)
   for k,t in moves.items():
    if k[1] in ('shoot','mute'):ps[k[0]]['used']+=1
    if k[1]=='mute':ps[t]['muted']=True
    if k[1]=='inspect':ps[k[0]]['info']='نتيجة التحقيق: '+ps[t]['name']+' — '+('مواطن صالح' if ps[t]['role']=='زعيم المافيا' else ps[t]['role'])
   for t in dead:ps[t]['alive']=False
   r['notice']='خرج: '+ '، '.join(ps[t]['name'] for t in dead) if dead else 'لم يخرج أحد الليلة';r['phase']='نهار'
  elif phase=='نهار':r['phase']='تصويت'
  elif phase=='تصويت':r['pending']=top('vote');r['phase']='إنقاذ';r['notice']='نتيجة التصويت: '+(ps[r['pending']]['name'] if r['pending'] else 'لا استبعاد')
  elif phase=='إنقاذ':
   t=r['pending'];resc=targets('rescue');
   if t and t not in resc:ps[t]['alive']=False
   for k in moves:
    if k[1]=='rescue':ps[k[0]]['used']+=1
   r.update(phase='ليل',round=r['round']+1,pending=None,notice='بدأ الليل')
  else:raise ValueError('مرحلة غير صالحة')
  r['moves']={};r['signals']=[];m=sum(v['alive'] and v['role'] in mafia for v in ps.values());c=sum(v['alive'] and v['role'] not in mafia for v in ps.values())
  if m==0 or m>=c:r.update(phase='انتهت',notice='فاز المواطنون' if m==0 else 'فازت المافيا')
  r['deadline']=time.time()+r['durations'].get(r['phase'],0)
  if r['phase']=='انتهت' and not r['recorded']:
   r['recorded']=True;history.append({'winner':r['notice'],'players':[{'name':v['name'],'won':(v['role'] in mafia)==(m>=c and m>0)} for v in ps.values()]});HISTORY.write_text(json.dumps(history,ensure_ascii=False))
  return {}
 t=d.get('target');require(any(a['op']==op and any(x['id']==t for x in a['targets']) for a in actions),'الإجراء غير مسموح')
 if op=='query':
  p['used']+=1;p['info']='الخارجون: المافيا '+str(sum(not v['alive'] and v['role'] in mafia for v in ps.values()))+'، المواطنون '+str(sum(not v['alive'] and v['role'] not in mafia for v in ps.values()))
 else:r['moves'][(pid,op)]=next(k for k,v in ps.items() if v['id']==t)
 return {}
def tick():
 while True:
  time.sleep(0.5)
  with lock:
   for code,r in list(rooms.items()):
    if r['phase'] in r['durations'] and not r['paused'] and time.time()>=r['deadline']:
     try:handle({'op':'next','code':code,'token':r['host']})
     except Exception as e:print(e)
if __name__=='__main__':
 threading.Thread(target=tick,daemon=True).start()
 ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
