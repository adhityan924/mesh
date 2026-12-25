"""Route a bounded burst through two independent two-stage CPU pipelines."""
from collections import deque
from math import ceil
from multiprocessing import get_context
from multiprocessing.connection import wait
from pathlib import Path
import signal
import sys
from time import monotonic

from tokenizers import Tokenizer

RELAY = Path(__file__).resolve().parent.parent / "relay"
sys.path.insert(0, str(RELAY))
TOKENIZER = Tokenizer.from_file(str(RELAY / "weights/tokenizer.json"))
WORKLOAD = (
    ("An observatory on the surface of Mars would", 48),
    ("A drop of water", 8),
    ("To measure the temperature of a star, astronomers", 40),
    ("The fastest train", 12),
    ("The reason some clouds appear darker than others is", 32),
    ("After sunset the sky", 8),
    ("If the speed of light were much slower, we would", 24),
    ("The Voyager spacecraft", 12),
)


def serve(pipe, part):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    import torch
    from stage import Stage
    torch.set_num_threads(2)
    model = Stage(part)
    warm = model.forward(0, bytes(3072) if part else [42], 0)
    del warm
    with pipe:
        try:
            pipe.send("ready")
            while True:
                task = pipe.recv()
                if task is None:
                    return
                start = monotonic()
                result = model.forward(*task)
                pipe.send((start, monotonic(), result))
        except (EOFError, OSError):
            return


class Worker:
    def __init__(self, name):
        self.name = name
        self.task = None
        ctx = get_context("spawn")
        self.pipe, child = ctx.Pipe()
        with child:
            self.process = ctx.Process(target=serve, args=(child, int(name[1])-1), daemon=True)
            self.process.start()

    def dispatch(self, task):
        self.task = task
        slot, _, data, offset = task
        try:
            self.pipe.send((slot, data, offset))
        except (EOFError, OSError) as exc:
            raise WorkerLost(self.name) from exc

    def close(self):
        if self.pipe.closed:
            return
        self.pipe.close()
        if self.process.is_alive():
            self.process.terminate()
        self.process.join(2)
        if self.process.is_alive():
            self.process.kill()
            self.process.join()
        self.process.close()


class WorkerLost(Exception):
    pass


def prepare(policy, fail, prompt):
    if policy not in ("single", "round", "work") or type(fail) is not bool or fail and policy == "single":
        raise ValueError("Choose a two-lane policy for a failure test and a valid routing policy.")
    if not isinstance(prompt, str) or len(prompt) > 1024 or (prompt and not prompt.strip()):
        raise ValueError("Enter a nonblank prompt or clear it for the standard run.")
    jobs = []
    for i, (original, limit) in enumerate(WORKLOAD, 1):
        text = prompt if i == 1 and prompt else original
        ids = TOKENIZER.encode(text, add_special_tokens=False).ids
        if len(ids) > 128:
            raise ValueError("Use at most 128 GPT-2 tokens.")
        jobs.append(dict(id=i, prompt=text, ids=ids, input=len(ids), limit=limit,
                         tokens=[], text="", routes=[]))
    return jobs


class Lane:
    def __init__(self, name):
        self.name = name
        self.queue = deque()
        self.active = {}
        self.pending = [deque(), deque()]
        self.workers = []

    def start(self):
        for number in ("1", "2"):
            self.workers.append(Worker(self.name + number))

    def close(self):
        for worker in self.workers:
            worker.close()

    def pump(self, now):
        for slot in range(2):
            if slot not in self.active and self.queue:
                job = self.active[slot] = self.queue.popleft()
                job["routes"].append(dict(lane=self.name, at=now(), committed=len(job["tokens"])))
                self.pending[0].append((slot, job, job["ids"] + job["tokens"], 0))
        for w, queue in zip(self.workers, self.pending):
            if w.task is None and queue:
                w.dispatch(queue.popleft())

    def receive(self, w, origin, events, emit):
        slot, job, data, offset = w.task
        try:
            start, end, value = w.pipe.recv()
        except (EOFError, OSError) as exc:
            raise WorkerLost(w.name) from exc
        w.task = None
        first = w is self.workers[0]
        tokens = job["tokens"]
        events.append(dict(id=job["id"], worker=w.name, token=len(tokens)+1,
                           start=round((start-origin)*1000, 4), end=round((end-origin)*1000, 4),
                           bytes=len(value) if first else 0))
        if first:
            self.pending[1].append((slot, job, value, offset))
            return False
        at = round((monotonic()-origin)*1000, 4)
        job.setdefault("first", at)
        tokens.append(value)
        job["text"] = TOKENIZER.decode(tokens)
        emit(dict(type="token", id=job["id"], count=len(tokens), text=job["text"], lane=self.name))
        if value == 50256 or len(tokens) == job["limit"]:
            job["end"] = at
            del self.active[slot]
        else:
            self.pending[0].append((slot, job, [value], job["input"]+len(tokens)-1))
        return True


def assign(jobs, lanes, policy):
    budget = [0] * len(lanes)
    for i, job in enumerate(jobs):
        index = budget.index(min(budget)) if policy == "work" else i % len(lanes)
        lanes[index].queue.append(job)
        budget[index] += job["limit"]


def run(policy, fail, jobs, emit=lambda event: None):
    started = monotonic()
    lanes = [Lane(name) for name in ("A" if policy == "single" else "AB")]
    try:
        emit(dict(type="status", message="Loading GPT-2 partitions and warming CPU workers"))
        for lane in lanes:
            lane.start()
        workers = [w for lane in lanes for w in lane.workers]
        for w in workers:
            if not w.pipe.poll(45) or w.pipe.recv() != "ready":
                raise TimeoutError("Worker did not start")
        identity = [dict(name=w.name, pid=w.process.pid) for w in workers]
        assign(jobs, lanes, policy)
        emit(dict(type="status", message="Workers ready. Generating eight completions"))
        origin = monotonic()
        events, fault, committed = [], None, 0

        def now():
            return round((monotonic()-origin)*1000, 4)

        def recover(lane, name):
            nonlocal fault
            if len(lanes) == 1:
                raise RuntimeError("No remaining pipeline")
            fault = dict(at=now(), worker=name)
            lanes.remove(lane)
            lane.close()
            survivor = lanes[0]
            survivor.queue.extendleft(reversed([*lane.active.values(), *lane.queue]))
            emit(dict(type="status", message=f"{name} offline. Moving unfinished requests to {survivor.name}"))

        while any("end" not in j for j in jobs):
            if now() > 60000:
                raise TimeoutError("Generation deadline exceeded")
            pending = {}
            for lane in lanes.copy():
                try:
                    lane.pump(now)
                except WorkerLost as exc:
                    recover(lane, str(exc))
                    pending.clear()
                    break
                for w in lane.workers:
                    if w.task:
                        pending[w.pipe] = (lane, w)
            if not pending:
                continue
            ready = wait(pending, timeout=10)
            if not ready:
                raise TimeoutError("Worker became unresponsive")
            for pipe in ready:
                lane, w = pending[pipe]
                if lane not in lanes:
                    continue
                try:
                    if lane.receive(w, origin, events, emit) and lane.name == "A":
                        committed += 1
                        if fail and committed == 3:
                            # The next dispatch observes the actual closed pipe.
                            w.process.terminate()
                            w.process.join(2)
                            if w.process.is_alive():
                                raise TimeoutError("Failed to stop worker")
                except WorkerLost as exc:
                    recover(lane, str(exc))
        elapsed = now()
        for job in jobs:
            del job["ids"]
        return dict(policy=policy, fail=fail, workers=identity, fault=fault, events=events, jobs=jobs,
                    ms=elapsed, startupMs=round(1000*(origin-started), 2),
                    bytes=sum(e["bytes"] for e in events),
                    tps=round(1000*sum(len(j["tokens"]) for j in jobs)/elapsed, 2),
                    p95=sorted(j["end"] for j in jobs)[ceil(.95*len(jobs))-1])
    finally:
        for lane in lanes:
            lane.close()
