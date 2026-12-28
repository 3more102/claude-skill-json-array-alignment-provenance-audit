import json,random,subprocess,sys,pathlib,tempfile
audit=pathlib.Path(sys.argv[1]).resolve()
rng=random.Random(320042)
rows=[]
with tempfile.TemporaryDirectory() as d:
 f=pathlib.Path(d)/'case.json'
 for i in range(40):
    ids=[f'item-{i}-{j}' for j in range(rng.randint(3,20))]
    new=ids[:];rng.shuffle(new)
    claims=[{'id':x,'new_index':new.index(x)} for x in ids];rng.shuffle(claims)
    exact={'original':ids,'new':new,'alignment':claims}
    a0=ids[0]; k=new.index(a0)
    missing={'original':ids,'new':[x for x in new if x!=a0],'alignment':[{'id':x,'new_index':None if x==a0 else [y for y in new if y!=a0].index(x)} for x in ids]}
    wrong=[dict(x) for x in claims];wrong[0]['new_index']=None
    cases=[('exact',exact,0),('missing_original',missing,2),('missing_claim',exact|{'alignment':claims[:-1]},2),('wrong_null',exact|{'alignment':wrong},1),('duplicate_claim',exact|{'alignment':claims+[claims[0]]},1),('malformed',exact|{'alignment':[{'id':a0,'new_index':True}]},3)]
    for mode,data,code in cases:
        f.write_text(json.dumps(data))
        a=subprocess.run([sys.executable,str(audit),str(f)],capture_output=True)
        b=subprocess.run([sys.executable,str(audit),str(f)],capture_output=True)
        assert a.returncode==b.returncode==code,(i,mode,a.returncode,a.stdout,a.stderr)
        assert a.stdout==b.stdout,(i,mode,'non deterministic')
        j=json.loads(a.stdout)
        if mode!='malformed':
            assert j['original_count']==len(ids) and j['new_count']==len(data['new']) and j['alignment_count']==len(data['alignment'])
            expected_correct=sum(any(c['id']==x and c['new_index'] is not None and 0<=c['new_index']<len(data['new']) and data['new'][c['new_index']]==x for c in data['alignment']) for x in ids)
            assert j['correct_present_count']==expected_correct,(i,mode,j)
            reasonset={x['reason'] for x in j['contradictions']+j['review']}
            wanted={'exact':set(),'missing_original':{'missing_in_new'},'missing_claim':{'missing_claim'},'wrong_null':{'false_missing'},'duplicate_claim':{'duplicate_claim_id','duplicate_claim_index'}}[mode]
            assert reasonset==wanted,(i,mode,j)
        else: assert j['status']=='INVALID' and 'correct_present_count' not in j
        rows.append({'case':i,'mode':mode,'expected':code,'original_count':len(ids),'new_count':len(data['new']),'observed_matched':len(set(ids)&set(data['new'])),'report':j})
print(json.dumps(rows,sort_keys=True,separators=(',',':')))
