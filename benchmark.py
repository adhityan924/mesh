"""Check every trace against Relay, including after a real process exit."""
from pathlib import Path
import json
from cluster import prepare, run


def record():
    import torch
    from decoder import Decoder
    from variants import generate
    torch.set_num_threads(2)
    model = Decoder()
    reference = [generate(model, j["ids"], j["limit"]) for j in prepare("single", False, "")]
    groups = {("single", False): [], ("round", False): [], ("work", False): [], ("work", True): []}
    order = list(groups)
    for trial in range(5):
        for policy, fail in order:
            trace = run(policy, fail, prepare(policy, fail, ""))
            if reference != [j["tokens"] for j in trace["jobs"]] or bool(trace["fault"]) != fail:
                raise RuntimeError("Unexpected output or recovery state")
            trace["verified"] = True
            groups[policy, fail].append(trace)
            print(trial+1, policy, fail, trace["tps"], trace["ms"], flush=True)
        order = order[1:] + order[:1]
    traces = []
    for samples in groups.values():
        median = sorted(samples, key=lambda t: t["ms"])[2]
        median["trials"] = [{k: s[k] for k in ("ms", "startupMs", "tps", "p95", "bytes")} for s in samples]
        traces.append(median)
    dest = Path(__file__).with_name("web") / "runs.json"
    dest.with_suffix(".tmp").write_text(json.dumps(traces, separators=(",", ":")))
    dest.with_suffix(".tmp").replace(dest)


if __name__ == "__main__":
    record()
