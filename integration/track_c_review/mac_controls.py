"""Read and press one unambiguous named AX button in the test process."""
from dataclasses import replace
from localdive.safety.policy import SafetyPolicy
from skyglide.macos import ScopedAxSource


class NamedButtons(ScopedAxSource):
    policy=SafetyPolicy()

    def _element(self,node,element_id,box,area):
        e=super()._element(node,element_id,box,area)
        if not e or not e.visible:
            return e
        identity=(int(self._hash(node)),)
        if identity in self._nodes and not self._equal(node,self._nodes[identity]):
            raise ValueError("ambiguous AX identity")
        self._nodes[identity]=node
        return replace(e,runtime_id=identity)

    def read(self,window):
        if not any(w.id==window.id and w.box==window.box and w.focused and w.pid==window.pid
                   for w in self._windows.windows()):
            raise PermissionError("focus or geometry changed")
        snapshot=self.snapshot(window=window,max_elements=256)
        if snapshot.note:
            raise ValueError("incomplete accessibility read")
        return [e for e in snapshot.elements if e.visible]

    def press(self,window,label,allowed):
        if label not in allowed:
            raise PermissionError("outside authorized operation set")
        target,=[e for e in self.read(window) if e.name==label and e.role=="button" and
                 not e.closes_window and e.enabled]
        def before():
            decision=self.policy.judge("press",name=label,role=target.role,text="",window=window)
            if decision.forbidden or decision.confirmation_required or not any(
                    w.id==window.id and w.box==window.box and w.focused and w.pid==window.pid
                    for w in self._windows.windows()):
                raise PermissionError("scope or policy changed")
        if not self.act_on_control(window,target,None,before):
            raise ValueError("AX action failed")
