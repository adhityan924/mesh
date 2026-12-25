import json
from multiprocessing import active_children
from pathlib import Path
import unittest

from cluster import Lane, assign, prepare, run


class ClusterTests(unittest.TestCase):
    def test_invalid_arguments(self):
        for args in (("round", 1, ""), ("single", True, ""), ("other", False, ""),
                     ("work", False, " "), ("work", False, None), ("work", False, " abc"*129)):
            with self.assertRaises(ValueError):
                prepare(*args)

    def test_routing(self):
        for policy, expected in (("round", [144,40]), ("work", [92,92])):
            jobs = prepare(policy, False, "")
            lanes = [Lane("A"), Lane("B")]
            assign(jobs, lanes, policy)
            self.assertEqual([sum(j["limit"] for j in l.queue) for l in lanes], expected)
            self.assertCountEqual([j["id"] for l in lanes for j in l.queue], range(1,9))

    def test_recordings(self):
        traces = json.loads(Path("web/runs.json").read_text())
        self.assertEqual(len(traces), 4)
        for trace in traces:
            events = trace["events"]
            self.assertEqual(len(set(w["pid"] for w in trace["workers"])),len(trace["workers"]))
            self.assertEqual(trace["bytes"],sum(e["bytes"] for e in events))
            self.assertEqual(trace["p95"],max(j["end"] for j in trace["jobs"]))
            self.assertEqual(trace["ms"],sorted(t["ms"] for t in trace["trials"])[2])
            for w in trace["workers"]:
                steps = [e for e in events if e["worker"] == w["name"]]
                self.assertTrue(all(e["end"]>=e["start"]>=0 for e in steps))
                self.assertTrue(all(a["end"]<=b["start"] for a,b in zip(steps,steps[1:])))
            for job in trace["jobs"]:
                tokens = [e["token"] for e in events if e["id"] == job["id"] and e["worker"][1]=="2"]
                self.assertEqual(tokens,list(range(1,len(job["tokens"])+1)))

    def test_recovery_matches_unsplit(self):
        import torch
        from decoder import Decoder
        from variants import generate
        torch.set_num_threads(2)
        model = Decoder()
        jobs = prepare("work", True, " The"*128)
        reference = [generate(model,j["ids"],j["limit"]) for j in jobs]
        events = []
        trace = run("work", True, jobs, events.append)
        self.assertEqual(trace["fault"]["worker"],"A2")
        self.assertEqual([j["tokens"] for j in jobs],reference)
        retried = [j for j in jobs if len(j["routes"])==2]
        self.assertEqual(sum(j["routes"][1]["committed"] for j in retried),3)
        for job in retried:
            self.assertEqual([r["lane"] for r in job["routes"]],["A","B"])
        self.assertFalse(active_children())

    def test_disconnect_cleans_up(self):
        def disconnect(event):
            if event["type"] == "token":
                raise BrokenPipeError
        with self.assertRaises(BrokenPipeError):
            run("single",False,prepare("single",False,""),disconnect)
        self.assertFalse(active_children())
