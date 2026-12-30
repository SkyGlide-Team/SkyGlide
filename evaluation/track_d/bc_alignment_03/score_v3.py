"""D's offline adapter to C's e4023a6 single-turn scoring policy."""
import argparse,csv,hashlib,json,subprocess,unicodedata
from collections import Counter
from pathlib import Path
from c_decision_policy import valid,score

HERE=Path(__file__).resolve().parent
GOLD=['case_id','text','language','intent_type','expected_skill','expected_parameters_json','expected_decision']
PRED=['case_id','predicted_skill','predicted_parameters_json','predicted_decision']
def sha(data):return hashlib.sha256(data).hexdigest()
def norm(t):return ' '.join(unicodedata.normalize('NFKC',t).casefold().split())
def read_rows(path, fields):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f)
        if rd.fieldnames!=fields:raise ValueError('CSV header mismatch')
        return list(rd)
def unique_keys(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate JSON key')
        out[k]=v
    return out
def triple(r,prefix):
    dec=r.get(prefix+'_decision')
    sid=r.get(prefix+'_skill')
    try:
        params=json.loads(r.get(prefix+'_parameters_json'),object_pairs_hook=unique_keys)
    except (TypeError,ValueError):
        params=None
    # Preserve a claimed ready decision in malformed outputs for C's false-ready metrics.
    if None in r or any(v is None for v in r.values()):params=None
    return (dec,sid,params)
def load_gold(path,m):
    if sha(Path(path).read_bytes())!=m['gold_sha256']:raise ValueError('private gold hash mismatch')
    result={};seen=set()
    rows=read_rows(path,GOLD)
    for r in rows:
        if None in r or any(v is None for v in r.values()):raise ValueError('malformed gold')
        cid=r['case_id'];key=norm(r['text']);t=triple(r,'expected')
        if not cid or cid in result or not key or key in seen:raise ValueError('duplicate or empty gold')
        if not valid(t,m['catalog'],r['text']):raise ValueError('invalid gold according to C')
        if r['intent_type']!=('unknown' if t[1]=='unknown' else 'known'):raise ValueError('gold intent label mismatch')
        result[cid]=(r['text'],r['language'],t);seen.add(key)
    if len(result)!=m['rows']:raise ValueError('gold row count mismatch')
    for field,key in [('language','language_counts'),('expected_skill','skill_counts'),('expected_decision','decision_counts')]:
        if dict(Counter(r[field] for r in rows))!=m[key]:raise ValueError('gold distribution mismatch')
    return result
def load_predictions(path,gold):
    p={}
    for r in read_rows(path,PRED):
        cid=r.get('case_id')
        if cid not in gold or cid in p:raise ValueError('unknown or duplicate prediction ID')
        p[cid]=triple(r,'predicted')
    return p
def evaluate(gold,pred,catalog):
    if set(pred)-set(gold):raise ValueError('unknown prediction IDs')
    def subset(ids):
        return score([(gold[i][0],gold[i][2],pred.get(i)) for i in ids],catalog)
    return {'all':subset(list(gold)),
            'by_language':{l:subset([i for i,g in gold.items() if g[1]==l]) for l in sorted({g[1] for g in gold.values()})},
            'missing':sum(i not in pred for i in gold)}
def verify_pinned_policy(repo,m):
    data=subprocess.check_output(['git','-C',str(repo),'show',m['c_commit']+':integration/track_c_review/decision_policy.py'])
    data=data.replace(b'\r\n',b'\n').rstrip()+b'\n'
    expected=(HERE/'c_decision_policy.py').read_bytes().replace(b'\r\n',b'\n').rstrip()+b'\n'
    if data!=expected or sha(data)!=m['c_policy_lf_sha256']:raise ValueError('C policy differs from reviewed Git object')
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--gold',type=Path,required=True)
    ap.add_argument('--verify-c',type=Path)
    ap.add_argument('--predictions',type=Path)
    ap.add_argument('--report',type=Path)
    a=ap.parse_args();m=json.loads((HERE/'manifest_v3.json').read_text(encoding='utf8'))
    if a.verify_c:verify_pinned_policy(a.verify_c,m)
    g=load_gold(a.gold,m)
    if not a.predictions:
        print(json.dumps({'status':'gold_valid','rows':len(g),'decisions':m['decision_counts'],'policy_verified_against_git':bool(a.verify_c),'inference_evaluated':False}))
        return
    if not a.report:ap.error('--report required when scoring predictions')
    report=evaluate(g,load_predictions(a.predictions,g),m['catalog'])
    report.update(gold_sha256=m['gold_sha256'],predictions_sha256=sha(a.predictions.read_bytes()),c_commit=m['c_commit'],freeze='not certified by scorer; retain approved freeze manifest separately',scope='text recognition only; no native execution')
    with a.report.open('x',encoding='utf8') as f:json.dump(report,f,indent=2)
    print(json.dumps(report['all']))
if __name__=='__main__':main()
