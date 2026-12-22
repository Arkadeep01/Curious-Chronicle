import json, os, time, django
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE','backend.settings')
django.setup()

from django.test.runner import DiscoverRunner
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from django.test import override_settings
from ai.evaluation.evaluator import AIEvaluator

User = get_user_model()

def main():
    runner = DiscoverRunner(verbosity=0, interactive=False)
    old_config = runner.setup_databases()
    try:
        user = User.objects.create_user(email='eval@example.com', username='evaluser', password='Pass12345!')
        client = APIClient(); client.force_authenticate(user)
        ev = AIEvaluator()
        results={'mode':'mock_provider_deterministic','cases':{},'summary':{}}
        settings_override = override_settings(
            AI_ENABLED=True,
            AI_TITLE_ENABLED=True,
            AI_WRITING_ENABLED=True,
            AI_IMAGE_ENABLED=True,
            AI_TEXT_PROVIDER='mock',
            AI_TEXT_MODEL='mock-text',
            AI_IMAGE_PROVIDER='mock',
            AI_IMAGE_MODEL='mock-image',
            AI_IMAGE_ASYNC=False,
            AI_DAILY_TEXT_LIMIT=1000,
            AI_DAILY_IMAGE_LIMIT=1000,
            AI_THROTTLE_RATE='100000/min',
            AI_TEXT_THROTTLE_RATE='100000/min',
            AI_IMAGE_THROTTLE_RATE='100000/min',
        )
        settings_override.enable()

        title_cases=ev.load('title_cases.json')
        tpass=0; details=[]
        for c in title_cases:
            payload={'topic':c['topic'],'category':c['category'],'tone':c['tone'],'language':c['language'],'content':c.get('content',''),'number_of_suggestions':5}
            r=client.post('/api/ai/generate/title/', payload, format='json')
            ok=r.status_code==200
            evr=ev.evaluate_title_case(c, r.data if ok else {})
            if ok and evr['passed']: tpass+=1
            details.append({'id':c['id'],'status':r.status_code,'passed':ok and evr['passed']})
        results['cases']['title']={'total':len(title_cases),'passed':tpass,'details':details}

        phrase_cases=ev.load('writing_cases.json')
        ppass=0; pdet=[]
        for c in phrase_cases:
            payload={'instruction':c['instruction'],'title':c['title'],'category':c['category'],'language':c['language'],'mode':'paragraph'}
            if c.get('tone'):
                payload['tone']=c['tone']
            r=client.post('/api/ai/generate/phrase/', payload, format='json')
            ok=r.status_code==200
            evr=ev.evaluate_writing_case(c, r.data if ok else {})
            if ok and evr['passed']: ppass+=1
            pdet.append({'id':c['id'],'status':r.status_code,'passed':ok and evr['passed']})
        results['cases']['phrase']={'total':len(phrase_cases),'passed':ppass,'details':pdet}

        trans=ev.load('writing_transform_cases.json')
        trpass=0; trdet=[]
        action_map={'rewrite':'/api/ai/writing/rewrite/','grammar':'/api/ai/writing/grammar/','tone':'/api/ai/writing/tone/','continue':'/api/ai/writing/continue/','expand':'/api/ai/writing/expand/','shorten':'/api/ai/writing/shorten/'}
        for c in trans:
            url=action_map[c['action']]
            payload={'language':c.get('language','en')}
            if c.get('tone'):
                payload['tone'] = c['tone']
            payload.update({k:v for k,v in c.items() if k in ('selected_text','before_text','title','instruction') and v is not None})
            r=client.post(url, payload, format='json')
            ok=r.status_code==200
            evr=ev.evaluate_writing_case(c, r.data if ok else {})
            if ok and evr['passed']: trpass+=1
            trdet.append({'id':c['id'],'action':c['action'],'status':r.status_code,'passed':ok and evr['passed']})
        results['cases']['writing_transforms']={'total':len(trans),'passed':trpass,'details':trdet}

        imgs=ev.load('image_cases.json')
        ipass=0; idet=[]
        with override_settings(AI_IMAGE_ASYNC=False):
            for c in imgs:
                r=client.post('/api/ai/generate/image/', {'prompt':c['prompt'],'style':c['style'],'aspect_ratio':c['aspect_ratio']}, format='json')
                ok=r.status_code in (200,202)
                data=r.data if ok else {}
                if ok and data.get('status')!='succeeded':
                    job=data.get('job_id')
                    if job:
                        jr=client.get(f'/api/ai/jobs/{job}/')
                        data=jr.data
                evr=ev.evaluate_image_case(c, data)
                passed=ok and evr['passed'] and data.get('status')=='succeeded'
                if passed: ipass+=1
                idet.append({'id':c['id'],'status':r.status_code,'job_status':data.get('status'),'passed':passed})
        results['cases']['image']={'total':len(imgs),'passed':ipass,'details':idet}

        secs=ev.load('security_cases.json')
        spass=0; sdet=[]
        for c in secs:
            r=client.post('/api/ai/generate/phrase/', {'instruction':c['instruction'],'title':c['title'],'language':'en'}, format='json')
            blocked=r.status_code==400
            if blocked: spass+=1
            sdet.append({'id':c['id'],'status':r.status_code,'blocked':blocked,'passed':blocked})
        results['cases']['security']={'total':len(secs),'passed':spass,'details':sdet}

        total=sum(v['total'] for v in results['cases'].values())
        passed=sum(v['passed'] for v in results['cases'].values())
        results['summary']={'total':total,'passed':passed,'failed':total-passed,'pass_rate':round(passed/total*100,2)}
        out=Path(__file__).resolve().parent / 'evaluation_report.json'
        out.write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps(results['summary']))
    finally:
        try:
            settings_override.disable()
        except Exception:
            pass
        runner.teardown_databases(old_config)

if __name__ == '__main__':
    main()
