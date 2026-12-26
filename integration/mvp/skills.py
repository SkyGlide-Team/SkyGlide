"""Per-user storage and explicit decisions for the single reviewed lab release."""
import json
from pathlib import Path
import re
from intelligence.dynamic_registry import DynamicSkillRegistry
from intelligence.dynamic_skill_adapter import matching_skills, alias_key
from learned_rename import ALIAS, SKILL, SCOPE, CANDIDATE, RELEASE, compile_nb20, require

KEY = dict(scope_id=SCOPE, application="browser", skill_id=SKILL, version=1)
REVIEWER = "track-c.disposable-method-review"
DEFAULT = "إعادة تسمية مجلدي"


def select(query, available, alias):
    hits = list(matching_skills(query, available))
    if alias_key(query) == alias_key(alias):
        hits.extend(r for r in available if r.digest == RELEASE and r not in hits)
    require(len(hits) == 1 and hits[0].digest == RELEASE, "unknown or ambiguous method")
    return hits[0]


class Library:
    def __init__(self, root, home):
        self.evidence = json.loads((root/"app/review.json").read_bytes())
        self.archive = root/"b/research/SkyGlide_NB20_Learn_by_Watching.zip"
        self.registry = DynamicSkillRegistry(home/"library.sqlite")
        self.template, self.caps, self.info = compile_nb20(self.archive)
        proof = self.evidence["human"]["NB20"]
        require(self.template.digest() == RELEASE and self.caps.supports(self.template)
                and all(self.info[k] == proof[k] for k in ("video","manifest")), "source mismatch")

    def record(self):
        try:
            return self.registry.get(**KEY)
        except KeyError:
            return None

    def alias(self, text):
        require(isinstance(text,str) and re.fullmatch(r"[ء-ي٠-٩0-9 ]{2,60}", text)
                and alias_key(text) and alias_key(text) not in
                {alias_key(s) for s in (ALIAS,"إلغاء المهمة","ألغ المهمة","توقف","إنشاء مجلد","حفظ")},
                "invalid or reserved alias")
        return text.strip()

    def refs(self, alias):
        return ("candidate:"+CANDIDATE, "capability:"+self.caps.digest(), "offline-Chrome-only",
                "alias:"+self.alias(alias))

    def change(self, action, digest, alias=""):
        require(digest == RELEASE, "wrong release")
        if action == "import":
            template, caps, proof = compile_nb20(self.archive)
            require(proof == self.info and caps == self.caps and self.record() is None, "not importable")
            return self.registry.register(template, storage_authority=lambda t,d:
                t == self.template and d == RELEASE)
        require(action in ("review","revoke"), "invalid decision")
        status = "reviewed" if action == "review" else "retired"
        refs = self.refs(alias) if action == "review" else ("user-revocation",)
        return self.registry.decide(**KEY, digest=RELEASE, reviewer=REVIEWER, decision=status,
            evidence_refs=refs, capability_authority=self.caps.supports,
            review_authority=lambda t,d,r,s,e: (t,d,r,s,e)==(self.template,RELEASE,REVIEWER,status,refs))

    def lookup(self, query):
        current = self.record()
        require(current and current.status == "reviewed" and current.reviewer == REVIEWER
                and current.digest == RELEASE and len(current.review_refs)==4, "inactive release")
        alias = current.review_refs[-1].removeprefix("alias:")
        require(current.review_refs == self.refs(alias), "wrong review")
        records = self.registry.available(scope_id=SCOPE,application="browser",
                                          capability_authority=self.caps.supports)
        hit = select(query, records, alias)
        require(hit == current and hit.template == self.template, "stale release")
        return hit

    def view(self):
        rec = self.record()
        reviewed = rec and rec.status == "reviewed"
        if reviewed:
            self.lookup(ALIAS)
        return dict(status=rec.status if rec else "available", digest=RELEASE,
                    alias=rec.review_refs[-1][6:] if reviewed else DEFAULT,
                    steps=[op.action.target for op in self.template.operators],
                    pending=list(self.evidence["pending"]), human=self.evidence["human"])
