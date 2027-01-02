# Native D STOP acceptance

A commit: 6062472
C commit: 9933de9
D: Recovery 01

Both scenarios passed on native Windows using the same EventHost.

| Scenario | Old folders | New folders | Save starts |
|---|---:|---:|---:|
| STOP before Save | 0 | 0 | 0 |
| STOP after Save | 0 | 1 | 1 |

Both reports confirm gate closure, stale approval rejection,
clean host closure, and no unreconciled effects.

The STOP request came from D's authenticated local UI.
Save approval remained in the supervised acceptance runner.
These results do not establish full voice integration.
