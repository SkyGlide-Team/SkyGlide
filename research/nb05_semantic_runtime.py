# NB05.1 — semantic runtime extension; NB04 candidate is immutable.
import copy, re, time, json, hashlib, statistics
from pathlib import Path
from novel_gateway import Gate, Blocked, run_candidate, validate
from fixture_adapter import FixtureAdapter, isolated_page
from evaluate_fixture import candidate_digest
from playwright.async_api import async_playwright
nb05_candidate=copy.deepcopy(candidate)
nb05_hash='22e8845e7d6ca38e06c9b5e6400c0536f93666c0f9e911b96bbf36d7ba35c92c'
assert candidate_digest(nb05_candidate)==nb05_hash==frozen_hash
assert validate(nb05_candidate['candidate'],12)==nb05_candidate

class TrackingAdapter(FixtureAdapter):
    def __init__(self,page,scope):
        super().__init__(page,scope); self.anchors=[]; self.actions=0
    async def act(self,step,slots):
        loc=await self.locate(step['target'])
        handle=await loc.element_handle(timeout=1500)
        await super().act(step,slots)
        self.anchors.append((copy.deepcopy(step),handle)); self.actions+=1

async def value_checks(adapter,data,slots):
    for s in data['steps']:
        if s['action'] not in ('select','fill'): continue
        loc=await adapter.locate(s['target'])
        if not await loc.is_visible(): return False
        actual=(await loc.evaluate('(el)=>el.selectedOptions[0]?.label ?? null') if s['action']=='select' else await loc.input_value())
        if actual!=str(slots[s['parameter']]): return False
    return True

async def commit_signal(adapter,gate,slots):
    # A live status signal, not the independent oracle or a raw body snapshot.
    if len(slots)!=1: return False
    signals=adapter.page.locator('[aria-live]:not([aria-live="off"]), [role="status"]')
    if await signals.count()!=1 or not await signals.is_visible(): return False
    text=gate.text(await signals.inner_text(), adapter.scope,'colab_runtime').strip()
    expected=str(next(iter(slots.values())))
    return bool(re.search(r'(?<![\w])'+re.escape(expected)+r'$',text))

async def semantic_conditions(adapter,data):
    repairs=0
    for c in data['verification']:
        if await adapter.condition(c): continue
        if c['state']!='visible': return False,repairs
        wanted=c['target']; anchors=[(s,h) for s,h in adapter.anchors if s['target']['name']==wanted['name']]
        roles={s['target']['role'] for s,h in anchors}
        # Resolve wrong role only from an actual action target with the exact same accessible name.
        if len(roles)==1 and wanted['role'] not in roles:
            alt={'role':next(iter(roles)),'name':wanted['name']}
            loc=adapter.page.get_by_role(alt['role'],name=alt['name'],exact=True)
            if await loc.count()==1 and await loc.is_visible():
                repairs+=1; continue
        # A commit button may change its accessible label. Observe the *same* live element.
        clicks=[(s,h) for s,h in anchors if s['action']=='click' and s['target']==wanted and wanted['role']=='button']
        if len(clicks)>=1:
            h=clicks[-1][1]
            if await h.evaluate('(el)=>el.isConnected && (el.tagName==="BUTTON" || el.getAttribute("role")==="button")') and await h.is_visible():
                repairs+=1; continue
        return False,repairs
    return True,repairs

async def enhanced(page,slots,retry_authorized=False):
    data=nb05_candidate['candidate']; scope='fictional-fixture'
    gate=Gate(scope,'colab_synthetic',reviewed_synthetic=True)
    adapter=TrackingAdapter(page,scope)
    out={'predicted':False,'actions':0,'retries':0,'role_or_identity_repairs':0,'reason':'blocked'}
    try:
        # Existing interpreter enforces gate, validation, slot safety and exact preconditions.
        original=await run_candidate(nb05_candidate,adapter,slots,gate,authorized_fixture=True,dry_run=False)
        out['baseline_postconditions']=original['status']
        values=await value_checks(adapter,data,slots)
        commit=await commit_signal(adapter,gate,slots)
        if values and not commit and retry_authorized:
            last=data['steps'][-1]
            # One retry only, on uniquely resolved original confirmation button, in authorized fixture.
            if last['action']=='click' and last['target']['role']=='button':
                loc=await adapter.locate(last['target'])
                if await loc.is_visible() and await loc.is_enabled():
                    out['retries']=1
                    await adapter.act(last,slots)
                    gate.text(await adapter.observe(),scope,'colab_runtime')
                    values=await value_checks(adapter,data,slots)
                    commit=await commit_signal(adapter,gate,slots)
        cond,repairs=await semantic_conditions(adapter,data)
        out.update(predicted=bool(values and commit and cond and page.url=='about:blank'),role_or_identity_repairs=repairs,reason='verified' if values and commit and cond else 'unverified')
    except Blocked as e:
        out['reason']='blocked:'+str(e)
    except Exception as e:
        out['reason']='error:'+type(e).__name__
    finally:
        out['actions']=adapter.actions
        assert candidate_digest(nb05_candidate)==nb05_hash
    return out
print('NB05 ENGINE READY — original candidate hash:',nb05_hash)
