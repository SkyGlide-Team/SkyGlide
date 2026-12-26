"""Release and provenance checks, no browser or registry persisted outside test."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from learned_rename import ALIAS, RELEASE, SKILL, compile_nb20, load_lab, require


def main(research):
    source=research/"SkyGlide_NB20_Learn_by_Watching.zip"
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        changed=root/"altered.zip"
        changed.write_bytes(source.read_bytes()+b"x")
        for fn,error in [
            (lambda:compile_nb20(changed),"changed NB20 source"),
            (lambda:load_lab(source,root/"bad.db",ALIAS,release="0"*64),"no matching disposable lab review"),
            (lambda:load_lab(source,root/"query.db","unknown",release=RELEASE),"ambiguous or unknown skill")]:
            try:
                fn()
            except ValueError as exc:
                require(str(exc)==error,"unexpected rejection")
            else:
                raise AssertionError(error)
        reg,caps,rec,_=load_lab(source,root/"good.db",SKILL,release=RELEASE)
        reg.decide(scope_id=caps.scope_id,application=caps.application,skill_id=SKILL,
            version=rec.template.version,digest=RELEASE,reviewer="test",decision="retired",
            evidence_refs=("local-retirement-test",),review_authority=lambda t,d,r,s,e:
                d==RELEASE and s=="retired" and r=="test")
        def forbidden():
            raise AssertionError("retired release started")
        require(not reg.start_if_current(rec,capability_authority=caps.supports,start=forbidden),"revoked")


if __name__=="__main__":
    main(Path(sys.argv[1]))
