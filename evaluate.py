"""Fresh balanced benchmark; exact normalized field checks, not semantic accuracy."""
import os,json,time,argparse,getpass
from pathlib import Path
from extractor import extract_structured_data
CASES=[
('task','Send Priya the report by Friday, high priority.',{'due_date':'Friday','priority':'high'}),
('task','Finish the slides tomorrow.',{'due_date':'tomorrow'}),
('task','Call the supplier today, urgent priority.',{'due_date':'today','priority':'urgent'}),
('task','Update the website by Monday.',{'due_date':'Monday'}),
('event','Dentist appointment next Tuesday at 4 PM.',{'date':'next Tuesday','time':'4 PM'}),
('event','Meeting on Friday at 10 AM in Hyderabad.',{'date':'Friday','time':'10 AM','location':'Hyderabad'}),
('event','Coffee with Neha tomorrow.',{'date':'tomorrow','attendees':['Neha']}),
('event','Wedding on December 14 at Taj Krishna.',{'date':'December 14','location':'Taj Krishna'}),
('contact','Rahul has email rahul@example.com.',{'name':'Rahul','email':'rahul@example.com'}),
('contact','Meera works at Infosys.',{'name':'Meera','company':'Infosys'}),
('contact','Vikram is a marketing manager.',{'name':'Vikram','role':'marketing manager'}),
('contact','Ananya has email ananya@example.com.',{'name':'Ananya','email':'ananya@example.com'}),
('expense','Spent INR 850 on clothes today using UPI.',{'amount':850,'currency':'INR','category':'shopping','payment_method':'UPI','date':'today'}),
('expense','Paid INR 2400 for electricity yesterday.',{'amount':2400,'currency':'INR','category':'utilities','date':'yesterday'}),
('expense','Spent INR 1200 on cake in cash.',{'amount':1200,'currency':'INR','category':'food','payment_method':'cash'}),
('expense','Paid USD 20 for software.',{'amount':20,'currency':'USD','category':'software'}),
('note','Note: The office Wi-Fi is unreliable.',{}),
('note','Idea: a digital garden for memories.',{}),
('note','Observation: mornings are quieter than evenings.',{}),
('note','Journal note: I enjoyed reading today.',{}),
]
def norm(v):
    if isinstance(v,str): return ' '.join(v.lower().split())
    if isinstance(v,list): return sorted(norm(x) for x in v)
    return v

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--limit',type=int,default=20)
    p.add_argument('--batch-size',type=int,default=5)
    p.add_argument('--delay',type=float,default=20)
    p.add_argument('--output',default='results.json')
    p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    key=os.getenv('GEMINI_API_KEY') or getpass.getpass('Gemini key: ')
    model=os.getenv('GEMINI_MODEL','gemini-3.6-flash')
    path=Path(a.output)
    rows={}
    if a.resume and path.exists():
        old=json.loads(path.read_text(encoding='utf-8'))
        if old['model'] != model: raise ValueError('Model mismatch')
        for row in old['rows']:
            i=row['id']
            kind,prompt,expected=CASES[i-1]
            if (row['prompt'],row['expected_schema'],row['expected_fields']) != (prompt,'save_'+kind,expected):
                raise ValueError('Benchmark mismatch')
            rows[i]=row
    pending=[i for i in range(1,min(a.limit,len(CASES))+1) if 'schema_correct' not in rows.get(i,{})]
    for j,i in enumerate(pending[:a.batch_size]):
        if j: time.sleep(a.delay)
        kind,prompt,expected=CASES[i-1]
        row={'id':i,'prompt':prompt,'expected_schema':'save_'+kind,'expected_fields':expected}
        start=time.monotonic()
        for attempt in range(2):
            try:
                r=extract_structured_data(prompt,key)
                row.update(actual_schema=r.data_type,actual_fields=r.data,schema_correct=r.data_type=='save_'+kind,field_checks={k:norm(r.data.get(k))==norm(v) for k,v in expected.items()})
                row.pop('error',None)
                break
            except Exception as e:
                row['error']=type(e).__name__
                if row['error']!='APITimeoutError' or attempt: break
                time.sleep(30)
        row['seconds']=round(time.monotonic()-start,3)
        rows[i]=row
        path.write_text(json.dumps({'model':model,'rows':[rows[k] for k in sorted(rows)]},indent=2),encoding='utf-8')
        print(i,row.get('schema_correct',row.get('error')),flush=True)
        if row.get('error')=='RateLimitError':
            print('Rate limited; stopping batch to preserve quota.')
            break
    ok=[r for r in rows.values() if 'schema_correct' in r]
    checks=[v for r in ok for v in r['field_checks'].values()]
    print(f'Completed {len(ok)}/{len(CASES)}; schema correct {sum(r["schema_correct"] for r in ok)}/{len(ok)}; exact selected fields {sum(checks)}/{len(checks)}. Review semantic fields manually.')
if __name__=='__main__': main()
