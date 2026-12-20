from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
sys.path.extend([str(root.parent/'studio'),str(root.parent)])
import kitchen73 as k
from fastapi import FastAPI
app=FastAPI()
k.mount(app)
assert any(r.path=='/new' for r in app.routes)
r=dict(title='Egg',ingredients=[dict(name='egg',amount='1')],steps=[dict(instruction='Add 2 teaspoons of chili powder.',start=2)],questions=[])
echo=lambda x:x.split('amounts. ')[1]
for code,food in [('hi','अंडा'),('te','గుడ్డు')]:
 t=k.translate(r,code,echo)
 assert t['ingredients'][0]['name']==food
 assert '2' in t['steps'][0]['instruction'] and t['steps'][0]['start']==2
 assert t['ingredients'][0]['amount']=='1'
 assert k.translate(r,code,lambda x:'{"2":"ముడ్డ 22"}')['steps']==r['steps']
assert r['title']=='Egg'
print('UI routes and glossary checks passed')
for code,word in [('te','మంట'),('hi','आँच')]:
    src=dict(title='Frying vadas',ingredients=[],steps=[dict(instruction=t) for t in ['Reduce the flame a little.','Increase the flame a little.','Remove the vades one by one.']],questions=[])
    u=k.translate(src,code,None)
    assert word in u['steps'][0]['instruction'] and word in u['steps'][1]['instruction']
    assert ('తీయండి' if code=='te' else 'निकालें') in u['steps'][2]['instruction']
    print(code,[s['instruction'] for s in u['steps']])
assert not k.safe('Reduce the flame a little.','మంట పెంచండి.','te')
assert not k.safe('Remove the vadas.','కొన్ని కూరగాయలను కత్తిరించండి.','te')
assert not k.safe('Add 2 teaspoons of salt.','2 టేబుల్ స్పూన్ల ఉప్పు వేయండి.','te')
assert not k.safe('Adjust the flame.','జ్వాలను ఉంచండి.','te')
assert not k.safe('Raise the flame.','ज्वाला बढ़ाएँ।','hi')
print('Hindi and Telugu local checks passed')

from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    for lang in ('hi','te'):
        x,hit=k.base.cached_translation(tmp,src,lang,lambda _: '{}')
        assert not hit and x['recipe_language']==lang and 'flame' not in x['steps'][0]['instruction']
        assert k.base.cached_translation(tmp,src,lang,lambda _: '{}')[1]
calls=iter(['{"0":"జ్వాల తగ్గించండి."}','{"0":"మంట తగ్గించండి."}'])
assert k.translate(dict(title='Lower the flame',ingredients=[],steps=[],questions=[]),'te',lambda _:next(calls))['title']=='మంట తగ్గించండి.'
print('Classic cache and simulated editor checks passed')
import intake73 as m,uuid
from unittest.mock import patch
from tempfile import TemporaryDirectory
import time
with TemporaryDirectory() as d,patch.object(m,'STORE',Path(d)),patch.object(m,'CHUNK',5):
 def accept(file,lang):
    assert file.read_bytes()==b'abcdefghijkl' and lang=='te'
    return {'state':'ACCEPTED','jobId':'sample'}
 uid=uuid.uuid4()
 with patch.object(m,'submit',side_effect=accept) as sub:
    for idx,part in enumerate((b'abcde',b'fghij',b'kl')):
        m.receive(uid,'te',12,idx,part);m.receive(uid,'te',12,idx,part)
    for _ in range(100):
        if not m.ACTIVE:break
        time.sleep(.02)
    assert m.read(m.STORE/(str(uid)+'.json'))['state']=='ACCEPTED' and sub.call_count==1
    assert not list(m.STORE.glob('*.mp4'))
assert 'Classic studio' not in (root/'index.html').read_text()
print('Upload retries, single submission and cleanup passed.')
