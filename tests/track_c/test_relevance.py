import unittest
from intelligence import Effect
from intelligence.planner import plan,relevant_operations
from intelligence.decision_router import DecisionRouter
from test_core import state
from test_adaptive import operator,goal


class RelevantOperationsTests(unittest.TestCase):
    def test_isolated_fields_and_alternative_paths(self):
        initial=state(1,dict.fromkeys("abcdefghijk",False))
        ops=tuple(operator(k,k,{k:False},{k:True}) for k in "abcdefghijk")
        ops+=(operator("finish","finish",dict.fromkeys("efghi",True),{"done":True}),)
        wanted=goal(done=True)
        self.assertEqual(plan(initial,wanted,ops).status,"budget_exhausted")
        small=relevant_operations(initial,wanted,ops)
        self.assertEqual([x.transition_id for x in small],list("efghi")+["finish"])
        result=DecisionRouter(focus="search")(initial,wanted,ops)
        self.assertEqual(len(result.transitions),6)
        other=operator("quick","quick",{},{"done":True})
        untrusted=other.model_copy(update={"status":"candidate"})
        self.assertEqual(relevant_operations(initial,wanted,ops+(untrusted,other)),small+(other,))

    def test_keep_invalidation_and_prediction_dependencies(self):
        a=operator("a","a",{},{"changed":True}).model_copy(update={"invalidates":("panel",)})
        b=operator("b","b",{},{"panel":True}).model_copy(update={"predicted_effects":(Effect(fact="shown",value=True),)})
        c=operator("c","c",{"shown":True},{"goal":True})
        s=state(1,{"panel":True})
        self.assertEqual(relevant_operations(s,goal(goal=True),(a,b,c)),(a,b,c))
        self.assertEqual(plan(s,goal(goal=True),(a,b,c)).status,"planned")

    def test_remove_permanent_no_ops_only(self):
        s=state(1,{"selected":True})
        enable=operator("on","on",{},{"selected":True})
        reset=operator("off","off",{},{"selected":False})
        finish=operator("done","done",{"selected":True},{"saved":True})
        self.assertEqual(relevant_operations(s,goal(saved=True),(enable,finish)),(finish,))
        self.assertEqual(relevant_operations(s,goal(saved=True),(enable,reset,finish)),(enable,reset,finish))

    def test_focused_cost_matches_unbounded_small_graphs(self):
        """Exercise shared effects, destructive steps and alternative costs."""
        from random import Random
        rng = Random(6725)
        keys = "abcd"
        for i in range(512):
            fields = lambda n: {k:rng.choice((False, True)) for k in rng.sample(keys,n)}
            initial = state(i+1, fields(rng.randrange(5)))
            wanted = goal(**fields(rng.randint(1,2)))
            ops = tuple(operator("op"+str(j), "target", fields(rng.randrange(3)),
                                 fields(rng.randint(1,2))).model_copy(
                                     update={"planning_cost":rng.randint(1,4)}) for j in range(6))
            whole = plan(initial, wanted, ops, max_states=1000)
            subset = plan(initial, wanted, relevant_operations(initial,wanted,ops), max_states=1000)
            def cost(result):
                if result.status not in {"planned","goal_satisfied"}:
                    return None
                return sum(x.planning_cost for x in result.transitions)
            self.assertEqual(cost(whole), cost(subset), i)
