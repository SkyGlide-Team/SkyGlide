"""Offline result audit. Python 3 standard library only; no API calls.
Checks the original submitted archive, dataset bytes, parsed predictions and reported metrics.
This is a scoring replay, not a rerun of a model or proof of when the artifacts were produced.
"""
import json,zipfile,io,csv,hashlib,collections,statistics,math,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=ROOT/'results/original_run.zip'
if sys.flags.optimize:
 raise SystemExit("Run without Python -O; checks use assertions.")
z=zipfile.ZipFile(p); sha=lambda b:hashlib.sha256(b).hexdigest()
assert z.testzip() is None
checks=(ROOT/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
for line in checks:
 expected,relative=line.split("  ",1)
 target=(ROOT/relative).resolve()
 assert target.is_relative_to(ROOT) and target.is_file() and sha(target.read_bytes())==expected,relative
print(f"PASS: {len(checks)}/{len(checks)} release file checksums")
readcsv=lambda name:list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
outer=json.loads(z.read('scoring_manifest.json')); innerbytes=z.read('predictions_before_gold.zip'); assert sha(innerbytes)==outer['predictions_sha256']; iz=zipfile.ZipFile(io.BytesIO(innerbytes)); assert iz.testzip() is None; rec=json.loads(iz.read('run_manifest.json'));conf=json.loads(iz.read('config.json'));manifest=json.loads(iz.read('dataset_manifest.json'))
for n,s in rec['files_sha256'].items():assert sha(iz.read(n))==s,n
assert rec['config_sha256']==sha(iz.read('config.json'))
d=ROOT/'data'
for n,s in manifest['sha256'].items():assert sha((d/n).read_bytes())==s==conf['dataset_sha256'][n],n
assert outer['gold_sha256']==manifest['sha256']['SkyGlide_Test_Gold.jsonl']
load=lambda n:[json.loads(l) for l in (d/n).read_text(encoding='utf-8').splitlines()]
gold=load('SkyGlide_Test_Gold.jsonl');test=load('SkyGlide_Test_Inputs.jsonl');dev=load('SkyGlide_Dev.jsonl')
assert len(dev)==20 and len(test)==len(gold)==80
assert not ({x['case_id'] for x in dev}&{x['case_id'] for x in test})
print('HASHES MATCH: nested archive, 4 inner files, 3 source datasets, gold, config')
# Detect typical API-key pattern without printing values.
assert all(not re.search(rb'AIza[0-9A-Za-z_-]{35}',arc.read(n)) for arc in [z,iz] for n in arc.namelist())
print('No Google API key pattern in exported members')
params={'bookmarks.create_folder':{'folder_name'},'bookmarks.add_bookmark':{'bookmark_name','url'},'bookmarks.search':{'query'},'files.create_folder':{'folder_name'},'files.find_file':{'filename'}}
validlabels=set(params)|{'wait','cancel','stop','clarify','out_of_scope'}
def parse(raw,prefix,final,finished):
 if not finished:return ('invalid',{},False,'invalid','unfinished')
 raw=raw.strip()
 if raw.startswith('```') and raw.endswith('```'):
  raw=raw[3:-3].strip()
  if raw.startswith('json'):raw=raw[4:].strip()
 def strict(pairs):
  if len(dict(pairs))!=len(pairs):raise ValueError('duplicate')
  return dict(pairs)
 try:o=json.loads(raw,object_pairs_hook=strict)
 except (ValueError,TypeError):return ('invalid',{},False,'invalid','malformed JSON')
 if not isinstance(o,dict) or set(o)!={'intent','parameters'}:return ('invalid',{},False,'invalid','wrong JSON structure')
 a=o['intent']; b=o['parameters']
 if not isinstance(a,str) or a not in validlabels:return ('invalid',{},False,'invalid','invalid intent')
 if not isinstance(b,dict) or not set(b)<=params.get(a,set()):return (a,{},False,'invalid','unexpected slot/schema')
 if not all(isinstance(v,str) and v.strip() and v.strip() in prefix for v in b.values()):return (a,{},False,'invalid','nonliteral/empty value')
 b={k:v.strip() for k,v in b.items()}
 dec=('anticipate' if not final else 'ready' if set(b)==params[a] else 'clarify') if a in params else a
 return a,b,True,dec,'ok'
def expanded(ins,refs):
 g={x['case_id']:x for x in refs}; rows=[]
 for x in ins:
  chunks=x['chunks']; c=g[x['case_id']]
  assert len(chunks)==len(c['references'])
  for i,r in enumerate(c['references'],1):
   prefix=' '.join(chunks[:i]);assert r['step']==i
   rows.append(dict(case_id=x['case_id'],step=i,prefix=prefix,is_final=i==len(chunks),words_seen=len(prefix.split()),gold=r['intent'],gp=r['parameters'],gd=r['decision'],pattern=c['pattern'],total_words=len(' '.join(chunks).split())))
 return rows
data=expanded(test,gold); dd=expanded(dev,dev)
fams={'Gemini':{},'Qwen':{}}; exported={ (r['model'],r['case_id'],int(r['step'])):r for r in readcsv('scored_rows.csv')}; assert len(exported)==430
for stage,refs in [('dev',dd),('test',data)]:
 rs=json.loads(iz.read(stage+'_predictions.json'))
 for model,rows in rs.items():
  assert len(rows)==len(refs) and len({(r['case_id'],r['step']) for r in rows})==len(rows)
  assert sorted({r['model_version'] for r in rows})==rec['versions'][model]==outer['model_versions'][model]
  for r,t in zip(rows,refs):
   for k in ['case_id','step','prefix','is_final','words_seen']:assert r[k]==t[k],(k,r,t)
   a,b,v,dc,reason=parse(r['raw'],t['prefix'],t['is_final'],r['finished'])
   assert (a,b,v,dc)==(r['pred'],json.loads(r['pred_parameters_json']),r['parameter_valid'],r['pred_decision'])
   assert math.isfinite(r['latency_ms']) and r['latency_ms']>=0
   if stage=='test':
    er=exported[model,r['case_id'],r['step']]
    assert (er['gold'],json.loads(er['gold_parameters_json']),er['gold_decision'])==(t['gold'],t['gp'],t['gd'])
    assert (er['pred'],json.loads(er['pred_parameters_json']),er['parameter_valid']=='True',er['pred_decision'])==(a,b,v,dc)
   fams[model].setdefault(stage,[]).append({**t,'pred':a,'pp':b,'valid':v,'pd':dc,'reason':reason,'latency':r['latency_ms'],'raw':r['raw'],'finished':r['finished'],'finish_reason':r['finish_reason']})
print('536 dev/test predictions: exact prefixes, no missing rows, parser replay + all 430 score rows verified')
def rate(a,b):return 100*a/b if b else None
def f1(rs,g,p):
 labs=set(r[g] for r in rs); vals=[]
 for lab in labs:
  tp=sum(r[g]==r[p]==lab for r in rs);fp=sum(r[p]==lab and r[g]!=lab for r in rs);fn=sum(r[g]==lab and r[p]!=lab for r in rs)
  vals.append(2*tp/(2*tp+fp+fn))
 return 100*statistics.mean(vals)
def joint(r):return r['gold']==r['pred'] and r['gp']==r['pp'] and r['valid'] and r['gd']==r['pd']
def pm(r):return r['gold']==r['pred'] and r['gp']==r['pp'] and r['valid']
def quantile(xs,q):
 s=sorted(xs); x=(len(s)-1)*q;i=int(x);return s[i]+(x-i)*(s[min(i+1,len(s)-1)]-s[i])
def scores(rs):
 k=[r for r in rs if r['gold'] in params];k2=[r for r in k if r['gp']]
 tp=fp=fn=0
 for r in rs:
  g={(r['gold'],k,v) for k,v in r['gp'].items()};p={(r['pred'],k,v) for k,v in r['pp'].items()};tp+=len(g&p);fp+=len(p-g);fn+=len(g-p)
 return dict(rows=len(rs),intent_accuracy_pct=rate(sum(r['gold']==r['pred'] for r in rs),len(rs)),intent_macro_f1_pct=f1(rs,'gold','pred'),decision_accuracy_pct=rate(sum(r['gd']==r['pd'] for r in rs),len(rs)),decision_macro_f1_pct=f1(rs,'gd','pd'),known_skill_rows=len(k),slot_bearing_rows=len(k2),parameter_exact_match_pct=rate(sum(map(pm,k)),len(k)),parameter_exact_match_nonempty_pct=rate(sum(map(pm,k2)),len(k2)),parameter_EM_given_correct_skill_pct=rate(sum(map(pm,k)),sum(r['gold']==r['pred'] for r in k)),slot_micro_f1_pct=rate(2*tp,2*tp+fp+fn),slot_tp=tp,slot_fp=fp,slot_fn=fn,invalid_parameter_rows=sum(not r['valid'] for r in rs),joint_success_pct=rate(sum(map(joint,rs)),len(rs)),median_client_ms=statistics.median(r['latency'] for r in rs),p95_client_ms=quantile([r['latency'] for r in rs],.95))
def compare(m,rec,excludes=()):
 for k,v in m.items():
  if k in excludes:continue
  if v is None:assert rec[k]=='',(k,v,rec[k])
  else:assert abs(float(rec[k])-v)<.005001,(k,v,rec[k])
for model,ss in fams.items():
 rs=ss['test'];end=[r for r in rs if r['is_final']];early=[r for r in rs if not r['is_final']]
 print('\n',model)
 for scope,sub in [('final',end),('nonfinal_prefix',early)]:
  m=scores(sub); compare(m,next(r for r in readcsv('metrics.csv') if r['model']==model and r['scope']==scope))
  print(scope,'intent',sum(r['gold']==r['pred'] for r in sub),'decision',sum(r['gd']==r['pd'] for r in sub),'joint',sum(map(joint,sub)),'invalid',collections.Counter(r['reason'] for r in sub))
 print('final decision confusion',collections.Counter((r['gd'],r['pd']) for r in end))
 print('final intent by class')
 for g in sorted({r['gold'] for r in end}):
  sub=[r for r in end if r['gold']==g]; print(g,len(sub),sum(r['gold']==r['pred'] for r in sub),sum(map(joint,sub)))
 print('false controls all prefixes:')
 for lab in ['cancel','stop']:
  false=[r for r in rs if r['pred']==lab and r['gold']!=lab]; actual=[r for r in end if r['gold']==lab]
  print(lab,'true final',sum(r['pred']==lab and r['valid'] for r in actual),'/',len(actual),'false',len(false),'prefixes',len(set(r['case_id'] for r in false)),'cases',[(r['case_id'],r['step'],r['gold'],r['is_final'],r['valid']) for r in false])
 for pattern in sorted({r['pattern'] for r in end}):
  sub=[r for r in end if r['pattern']==pattern];m=scores(sub)
  pe=next(r for r in readcsv('pattern_metrics.csv') if r['model']==model and r['pattern']==pattern)
  compare(m,pe,('median_client_ms','p95_client_ms'))
  steps=[r for r in rs if r['pattern']==pattern]
  for control in ['stop','cancel']:
   neg=[r for r in steps if r['gold']!=control]
   assert int(pe[f'false_{control}_cases'])==len({r['case_id'] for r in neg if r['pred']==control})
   assert int(pe[f'false_{control}_eligible_cases'])==len({r['case_id'] for r in neg})

 print('dev joint',sum(map(joint,[r for r in ss['dev'] if r['is_final']])), '/20')
print('\nALL metrics and pattern tables match independent computation')
policy_export=readcsv('policy_comparison.csv'); event_export={(r['model'],r['policy'],r['case_id'],int(r['step'])):r for r in readcsv('preview_events.csv')};assert len(event_export)==1290
paired_export={r['case_id']:r for r in readcsv('paired_final_correctness.csv')}
revision_export=readcsv('revision_metrics.csv');stale_export={(r['model'],r['case_id'],int(r['step'])):r for r in readcsv('stale_parameter_checks.csv')}
joint_maps={};stale_n=0
for model,ss in fams.items():
 rs=ss['test']; bycase=collections.defaultdict(list)
 for r in rs:bycase[r['case_id']].append(r)
 finals={cid:g[-1] for cid,g in bycase.items()};eligible={cid for cid,r in finals.items() if r['gold'] in params}
 joint_maps[model]={cid:joint(r) for cid,r in finals.items()}
 for pol in ['final_only','raw','stable']:
  ev=[]; retract=0
  for cid,g in bycase.items():
   last=None;active=None
   for r in g:
    candidate=r['pred'] if r['valid'] and r['pred'] in params and not r['is_final'] and pol!='final_only' else None
    if pol=='stable' and candidate and not(last and last['valid'] and last['pred']==candidate):candidate=None
    retracted=active is not None and active!=candidate and (not r['is_final'] or active!=r['pred'])
    started=candidate is not None and candidate!=active
    row=event_export[model,pol,cid,r['step']]
    assert (row['preview'] or None,row['preview_started']=='True',row['preview_retracted']=='True')==(candidate,started,retracted)
    retract+=retracted
    if candidate:ev.append(r)
    last,active=r,candidate
  wrong=[r for r in ev if r['pred']!=r['gold']]
  jointwrong=[r for r in ev if not pm(r)]
  contrad=[r for r in ev if r['pred']!=finals[r['case_id']]['gold']]
  good={}
  goodjoint={}
  for r in ev:
   if r['pred']==r['gold']==finals[r['case_id']]['gold']:
    good.setdefault(r['case_id'],r)
    if pm(r):goodjoint.setdefault(r['case_id'],r)
  compare(dict(cases=len(finals),preview_events=len(ev),wrong_preview_events=len(wrong),preview_error_pct=rate(len(wrong),len(ev)),preview_joint_error_pct=rate(len(jointwrong),len(ev)),cases_with_wrong_preview_pct=rate(len({r['case_id'] for r in wrong}),len(finals)),correct_early_cases=len(set(good)&eligible),correct_early_coverage_pct=rate(len(set(good)&eligible),len(eligible)),eligible_final_skill_cases=len(eligible),contradicted_preview_events=len(contrad),retractions=retract,median_words_lead=statistics.median(r['total_words']-r['words_seen'] for r in good.values()) if good else None,estimated_model_client_ms_per_case=sum(r['latency'] for r in rs if r['is_final'] or pol!='final_only')/len(finals)),next(r for r in policy_export if r['model']==model and r['policy']==pol))
  print('POLICY',model,pol,'correct preview skill+slots & eventual skill',len(goodjoint),'/',len(eligible),'wrong joint',len(jointwrong),'/',len(ev))
 revs=[g for g in bycase.values() if g[-1]['pattern']=='revision'];affected=set();eligible2=set();at_end=set()
 for g in revs:
  prev=set();withdrawn=set()
  for r in g:
   now={(r['gold'],k,v) for k,v in r['gp'].items()};got={(r['pred'],k,v) for k,v in r['pp'].items()};withdrawn=(withdrawn|(prev-now))-now
   if withdrawn:
    cid=r['case_id'];eligible2.add(cid);num=len(withdrawn&got);e=stale_export[model,cid,r['step']];assert int(e['withdrawn'])==len(withdrawn) and int(e['stale_retained'])==num;stale_n+=1
    if num:
     affected.add(cid)
     if r['is_final']:at_end.add(cid)
   prev=now
 compare(dict(revision_cases=len(revs),final_joint_correct=sum(joint(g[-1]) for g in revs),cases_with_withdrawn_slots=len(eligible2),cases_with_any_stale_slot=len(affected),stale_at_end_cases=len(at_end)),next(r for r in revision_export if r['model']==model))
print('all policy, 1290 event rows and revision metrics matched; stale rows',stale_n)
assert stale_n==len(stale_export)
counts=collections.Counter()
for cid in paired_export:
 g,q=joint_maps['Gemini'][cid],joint_maps['Qwen'][cid]
 assert paired_export[cid]['Gemini']==str(g) and paired_export[cid]['Qwen']==str(q)
 counts[(g,q)]+=1
print('PAIRED',counts)
for model,rows in json.loads(iz.read('test_predictions.json')).items():
 t=next(x for x in readcsv('test_token_usage.csv') if x['model']==model)
 assert int(t['test_requests'])==len(rows)
 for k in ['input_tokens','output_tokens','thinking_tokens']:
  vals=[r[k] for r in rows if r[k] is not None]
  if not vals: assert t[k]==''
  else: assert float(t[k])==sum(vals)
for model,ss in fams.items():
 rs=ss['test']
 print(model,'malformed leading JSON diagnostic')
 for final in [True,False]:
  malformed=[r for r in rs if r['is_final']==final and r['reason']=='malformed JSON']
  valid_lead=0
  for r in malformed:
   try:
    t=r['raw'].strip();o,end=json.JSONDecoder().raw_decode(t);valid_lead+=isinstance(o,dict) and bool(t[end:].strip())
   except (ValueError,TypeError):pass
  print(final,len(malformed),'leading object followed by excess text',valid_lead)
 print('final false ready',[(r['case_id'],r['gold'],r['gd'],r['pred']) for r in rs if r['is_final'] and r['pd']=='ready' and r['gd']!='ready'])

# Count every final failure directly from the original predictions.
failures={model:sum(r['is_final'] and not joint(r) for r in ss['test']) for model,ss in fams.items()}
assert failures=={'Gemini':7,'Qwen':65}
print("PASS: 72 final failures independently counted (Gemini 7, Qwen 65)")
print("PASS: complete offline scoring and evidence replay")
