import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / ".claude/skills/json-array-alignment-provenance-audit/scripts/audit.py"
spec = importlib.util.spec_from_file_location("alignment_audit", CLI)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def C(key, index):
    return {"id": key, "new_index":index}


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"data.json"
        self.data = {"original":["a","b"],"new":["b","a"],"alignment":[C("a",1),C("b",0)]}

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, path, code):
        p = subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,code,(p.stdout,p.stderr))
        self.assertEqual(p.stderr,"")
        return json.loads(p.stdout)

    def check(self, data, code):
        self.path.write_text(json.dumps(data))
        orig = self.path.read_bytes()
        m = self.path.stat().st_mtime_ns
        r = self.run_cli(self.path,code)
        self.assertEqual(self.path.read_bytes(),orig)
        self.assertEqual(self.path.stat().st_mtime_ns,m)
        return r

    def raw(self, value):
        self.path.write_bytes(value)
        return self.run_cli(self.path,3)

    def test_examples(self):
        for n,c in [("pass",0),("review",2),("fail",1)]:
            self.run_cli(ROOT/"examples"/(n+".json"),c)

    def test_empty(self):
        self.check({"original":[],"new":[],"alignment":[]},0)

    def test_alignment_order_independent(self):
        self.data["alignment"].reverse()
        self.check(self.data,0)

    def test_wrong_index(self):
        self.data["alignment"]=[C("a",0)]
        r=self.check(self.data,1)
        self.assertEqual(r["contradictions"][0]["reason"],"wrong_index")
        self.assertIn({"id":"b","reason":"missing_claim"},r["review"])

    def test_false_missing(self):
        self.data["alignment"]=[C("a",None),C("b",0)]
        self.assertEqual(self.check(self.data,1)["contradictions"][0]["reason"],"false_missing")

    def test_missing_actual(self):
        self.data["new"]=["b"]
        self.data["alignment"]=[C("a",None),C("b",0)]
        self.assertEqual(self.check(self.data,2)["review"],[{"id":"a","reason":"missing_in_new"}])

    def test_missing_claim(self):
        self.data["alignment"].pop()
        self.assertEqual(self.check(self.data,2)["review"],[{"id":"b","reason":"missing_claim"}])

    def test_unknown_claim(self):
        self.data["alignment"].append(C("unknown",None))
        self.assertEqual(self.check(self.data,2)["review"],[{"id":"unknown","reason":"unknown_claim_id"}])

    def test_new_only(self):
        self.data["new"].append("inserted")
        self.assertEqual(self.check(self.data,2)["review"],[{"id":"inserted","reason":"new_only_id"}])

    def test_unknown_claim_concrete_index(self):
        self.data["new"].append("inserted")
        self.data["alignment"].append(C("inserted",2))
        self.assertEqual(self.check(self.data,2)["correct_present_count"],2)
        self.data["alignment"][-1]["new_index"]=1
        self.check(self.data,1)

    def test_index_out_of_range(self):
        for i in [-1,2,10000]:
            with self.subTest(i=i):
                self.data["alignment"]=[C("a",i)]
                self.assertEqual(self.check(self.data,1)["contradictions"][0]["reason"],"index_out_of_range")

    def test_duplicate_id(self):
        self.data["alignment"].append(C("a",1))
        reasons=[e["reason"] for e in self.check(self.data,1)["contradictions"]]
        self.assertEqual(reasons,["duplicate_claim_id","duplicate_claim_index"])

    def test_duplicate_null(self):
        self.data["new"]=["b"]; self.data["alignment"]=[C("a",None),C("a",None),C("b",0)]
        reasons=[e["reason"] for e in self.check(self.data,1)["contradictions"]]
        self.assertEqual(reasons,["duplicate_claim_id"])

    def test_duplicate_index_different_ids(self):
        self.data["alignment"]=[C("a",0),C("b",0)]
        reasons=[e["reason"] for e in self.check(self.data,1)["contradictions"]]
        self.assertEqual(reasons,["wrong_index","duplicate_claim_index"])

    def test_duplicate_source_id_invalid(self):
        for side in ["original","new"]:
            d={**self.data,side:["a","a"]}
            self.check(d,3)

    def test_type_guard(self):
        for v in [False,True,1.0,"1",{},[],float("nan"),float("inf"),10**10]:
            with self.subTest(v=v):
                self.data["alignment"][0]["new_index"]=v
                self.check(self.data,3)

    def test_id_guard(self):
        for v in ["", "a b","é", "x"*129, 1, True, {}, None]:
            with self.subTest(v=v):
                self.data["original"][0]=v
                self.check(self.data,3)

    def test_exact_fields(self):
        self.check({**self.data,"other":None},3)
        self.data["alignment"]=[{"id":"a"}]
        self.check(self.data,3)

    def test_root_types(self):
        for d in [None, [], 7, {"original":"a","new":[],"alignment":[]}, {"original":[],"new":{},"alignment":[]}]:
            self.check(d,3)

    def test_duplicate_json_keys(self):
        self.raw(b'{"original":[],"original":[],"new":[],"alignment":[]}')
        self.raw(b'{"original":["a"],"new":["a"],"alignment":[{"id":"a","id":"b","new_index":0}]}')

    def test_bad_json(self):
        for raw in [b'\xff',b'[] trailing',b'{',b'['*2000+b']'*2000,
                    b'{"original":[],"new":[],"alignment":[{"id":"a","new_index":1e0}]}',
                    b'{"original":[],"new":[],"alignment":[{"id":"a","new_index":Infinity}]}']:
            self.raw(raw)

    def test_bounds(self):
        self.raw(b" "*1_000_001)
        self.check({"original":[str(i) for i in range(10001)],"new":[],"alignment":[]},3)
        self.check({"original":[],"new":[],"alignment":[C("a",None)]*20001},3)

    def test_special_files(self):
        self.path.write_text(json.dumps(self.data))
        link=Path(self.tmp.name)/"link"
        link.symlink_to(self.path)
        self.run_cli(link,3)
        fifo=Path(self.tmp.name)/"fifo";os.mkfifo(fifo)
        self.run_cli(fifo,3)
        self.run_cli(self.tmp.name,3)
        self.run_cli(Path(self.tmp.name)/"nonexistent",3)

    def test_detect_observed_read_time_mutation(self):
        self.path.write_text(json.dumps(self.data))
        orig_read=os.read
        done=False
        def read_then_mutate(fd,n):
            nonlocal done
            block=orig_read(fd,n)
            if not done:
                done=True
                self.path.write_bytes(self.path.read_bytes()+b" ")
            return block
        with patch.object(audit.os,"read",side_effect=read_then_mutate):
            with self.assertRaises(audit.Invalid):
                audit.read_stable(str(self.path))

    def test_detect_path_switch_after_open(self):
        self.path.write_text(json.dumps(self.data))
        orig_read=os.read
        done=False
        def read_then_replace(fd,n):
            nonlocal done
            block=orig_read(fd,n)
            if not done:
                done=True
                replacement=Path(self.tmp.name)/"replacement"
                replacement.write_bytes(self.path.read_bytes())
                os.replace(replacement,self.path)
            return block
        with patch.object(audit.os,"read",side_effect=read_then_replace):
            with self.assertRaises(audit.Invalid):
                audit.read_stable(str(self.path))

    def test_seeded_position_oracle_and_mutations(self):
        rng=random.Random(44218)
        # Derive correct positions by list.index, independently of the tool's
        # dictionary-based implementation. Mutations alter one fact per trial.
        trials=48
        for t in range(trials):
            original=[f"r{t}:{j}" for j in range(rng.randint(2,24))]
            new=original[:];rng.shuffle(new)
            alignment=[C(key,new.index(key)) for key in original]
            rng.shuffle(alignment)
            d={"original":original,"new":new,"alignment":alignment}
            r=self.check(d,0)
            self.assertEqual(r["correct_present_count"],len(original))
            omitted=alignment.pop()
            r=self.check(d,2)
            self.assertIn({"id":omitted["id"],"reason":"missing_claim"},r["review"])
            wrong=(omitted["new_index"]+1)%len(new)
            alignment.append(C(omitted["id"],wrong))
            r=self.check(d,1)
            self.assertIn("wrong_index",[e["reason"] for e in r["contradictions"]])
            # Restore omitted identity then delete another original from new.
            new.remove(omitted["id"])
            d["alignment"]=[C(key,new.index(key) if key in new else None) for key in original]
            r=self.check(d,2)
            self.assertEqual(r["review"],[{"id":omitted["id"],"reason":"missing_in_new"}])


if __name__=="__main__":
    unittest.main()
