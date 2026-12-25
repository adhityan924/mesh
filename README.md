# Mesh

Compare scheduling strategies and recover a GPT-2 token stream after a worker fails.

## Before you start

The commands use a sibling [Relay](https://github.com/adhityan924/relay) checkout named `relay`. Follow its Python environment setup first. Download the GPT-2 files using its setup guide.

![Mesh interface](docs/overview.jpg)

A local distributed inference cluster. Four independent CPU processes form two parallel copies of GPT-2, each split over two stages. Runs on one host with local IPC. No GPU or remote workers. Read [plan](PLAN.md) and [design](DESIGN.md).

Use the existing sibling Relay installation and weights. From this folder run:

- `../relay/.venv/bin/python -B -m unittest discover -v` for the numerical, scheduling and boundary tests.
- `../relay/.venv/bin/python -B benchmark.py` to replace the public prompt traces.
- `../relay/.venv/bin/python -B server.py` for [Mesh](http://127.0.0.1:3025/). Stop with Control-C.
- `../relay/.venv/bin/python -B verify.py` to check live requests and errors while running.

## Try it

1. Open [Cluster replay](docs/overview.jpg). Compare round robin with least work, then select R08. Look at the idle portion of each worker timeline.
2. Choose **Worker loss**, then **Jump to failure** and **Next token**. The active request moves to pipeline B. The inspector holds the full generated text while the cursor displays progress.
3. Choose **Run workload**. Change the prompt or opt into a failure run on a two-pipeline policy. Only one live burst can run at once. This starts fresh workers. **Export trace JSON** includes the prompt and generated text. Keep private text out of shared exports.
4. Read the [benchmark and verification](RESULTS.md). The interactive view uses recorded traces until a live workload completes. Prompts from live runs are not saved by the server.

## Interface

The loopback server accepts `POST /api/run` with JSON such as `{"policy":"work","fail":true,"prompt":""}`. Policies are single, round or work. An empty prompt keeps the example. A custom prompt replaces the first request only and may contain at most 128 GPT-2 tokens. The seven other prompts keep their original budgets. A nonempty prompt must contain non-whitespace characters. Invalid, foreign-origin and concurrent requests receive 400, 403 and 429 respectively. A successful stream uses newline-delimited JSON with status, token and final result or error events. Each token event contains cumulative generated text for its request. A disconnected client can leave a run active until the next failed write.

Use the existing Relay decoder, page table, variants and pinned checkpoint in the sibling relay folder. The linked Relay repository provides those sources and a checksum-verifying fetch script. Provide the same Python 3.13 environment with PyTorch 2.10.0, Transformers 4.57.6, tokenizers, NumPy and safetensors. Recreate the checkpoint under relay/weights using Relay's fetch.py if absent. For a different interpreter, replace the interpreter path only. Keep the [font notice](web/geist.LICENSE.txt).
