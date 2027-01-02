import csv,tempfile,unittest
from pathlib import Path
from score_v3 import evaluate,load_predictions, PRED, triple, valid
CAT={'bookmarks.create_folder':['folder_name'],'bookmarks.add_bookmark':['bookmark_name','url']}
G={'x':('Create a folder called Test','en',('ready','bookmarks.create_folder',{'folder_name':'Test'})),
   'y':('Add a bookmark called Lab','en',('clarify','bookmarks.add_bookmark',{'bookmark_name':'Lab'})),
   'z':('Rotate a picture','ar',('unknown','unknown',{}))}
class Test(unittest.TestCase):
    def test_perfect(self):
        r=evaluate(G,{i:g[2] for i,g in G.items()},CAT)
        self.assertEqual(r['all']['exact'],1);self.assertEqual(r['all']['coverage'],1/3)
    def test_missing(self):
        r=evaluate(G,{},CAT)
        self.assertEqual(r['missing'],3);self.assertEqual(r['all']['invalid'],3);self.assertIsNone(r['all']['ready_precision'])
    def test_false_ready_malformed(self):
        r=evaluate(G,{'y':('ready','bookmarks.add_bookmark',None)},CAT)
        self.assertEqual(r['all']['false_ready_rate'],.5);self.assertEqual(r['all']['coverage'],1/3)
    def test_known_partial(self):
        r=evaluate(G,{'y':('clarify','bookmarks.add_bookmark',{})},CAT)
        self.assertEqual(r['all']['exact'],0);self.assertEqual(r['all']['decision'],1/3)
    def test_unknown_distinct_from_clarify(self):
        r=evaluate(G,{'z':('clarify','unknown',{})},CAT)
        self.assertEqual(r['all']['skill'],1/3);self.assertEqual(r['all']['decision'],0)
    def test_duplicate_keys_and_invented_values(self):
        self.assertIsNone(triple({'predicted_decision':'ready','predicted_skill':'bookmarks.create_folder','predicted_parameters_json':'{"folder_name":"Test","folder_name":"Test"}'},'predicted')[2])
        self.assertFalse(valid(('ready','bookmarks.create_folder',{'folder_name':'Invented'}),CAT,G['x'][0]))
    def test_duplicate_and_unknown_ids(self):
        for ids in [['x','x'],['extra']]:
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/'p.csv'
                with path.open('w',newline='') as f:
                    w=csv.writer(f);w.writerow(PRED);w.writerows([[i,'unknown','{}','unknown'] for i in ids])
                with self.assertRaises(ValueError):load_predictions(path,G)
    def test_zero_denominator(self):
        r=evaluate({'x':G['x']},{'x':G['x'][2]},CAT)
        self.assertIsNone(r['all']['false_ready_rate'])
if __name__=='__main__':unittest.main()
