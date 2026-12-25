"""Exercise the real streaming path and a rejected concurrent visitor."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

URL = "http://127.0.0.1:3025"
body = dict(policy="work", fail=True, prompt="")


def post(payload, origin=URL):
    req = Request(URL+"/api/run", json.dumps(payload).encode(),
                  {"Content-Type":"application/json", "Origin":origin})
    return urlopen(req, timeout=45)


def rejects(status, payload, origin=URL):
    try:
        with post(payload, origin):
            raise AssertionError(f"Expected HTTP {status}")
    except HTTPError as exc:
        assert exc.code == status and json.load(exc)["error"]


def check():
    rejects(403, body, "https://example.invalid")
    rejects(400, dict(body, fail=1))
    rejects(400, dict(body, prompt=" too"*129))
    rejects(400, dict(body, policy="single"))
    rejects(400, dict(body, file="other"))
    with urlopen(URL+"/runs.json", timeout=10) as response:
        reference = json.load(response)[0]
    with post(body) as stream:
        assert json.loads(stream.readline())["type"] == "status"
        rejects(429, body)
        events = [json.loads(line) for line in stream]
    trace = events[-1]["run"]
    assert trace["fault"]["worker"] == "A2"
    for a, b in zip(reference["jobs"], trace["jobs"], strict=True):
        assert a["tokens"] == b["tokens"] and a["text"] == b["text"]
        updates = [r for r in events if r.get("id") == a["id"]]
        assert [r["count"] for r in updates] == list(range(1, len(a["tokens"])+1))
        assert updates[-1]["text"] == a["text"]
    with post(dict(body, fail=False, prompt="A telescope in orbit can")) as stream:
        retry = json.loads(stream.readlines()[-1])["run"]
        assert not retry["fault"] and retry["jobs"][0]["prompt"] == "A telescope in orbit can"
    print("Streaming, failure, replay, retry and six HTTP rejections passed.")


if __name__ == "__main__":
    check()
