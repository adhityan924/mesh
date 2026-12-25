# What changed when a worker failed?

All eight GPT-2 outputs survived a process termination. Recovery cost time. Matching token IDs says the computation was faithful. It does not establish that the generated text is accurate.

## Local measurements

The same prompts and output caps were submitted together. Each configuration ran five times in rotating order. The [recordings](web/runs.json) include the measured median-duration trace per configuration and all 20 timing summaries. Every run produced 184 tokens and matched Relay's unsplit greedy decoder, token for token.

| Configuration | Median output tokens/s | Range | Median duration after startup | State transferred in median run |
| --- | ---: | ---: | ---: | ---: |
| One two-stage pipeline | 245.86 | 244.68 to 247.20 | 748.4 ms | 684 KiB |
| Two, round robin | 285.80 | 278.31 to 287.99 | 643.8 ms | 684 KiB |
| Two, least work | 350.54 | 337.15 to 357.66 | 524.9 ms | 684 KiB |
| Least work with worker loss | 245.56 | 240.73 to 246.28 | 749.3 ms | 726 KiB |

Round robin assigned 144 output tokens to one lane and 40 to the other. Least work assigned 92 to each. The 22.7% increase in median throughput over round robin reflects this deliberately uneven workload. A different prompt order, early stop, prompt length or background load can change the result. The prompts are short and the routing estimate uses output limits only.

In the replay, the coordinator detected the loss of A2 after three tokens from A had been committed. Two interrupted requests resumed on B. Rebuilding their state and accounting for unfinished transfers added 42 KiB to the recorded payload. A single pipeline has no failover. Worker startup and warmup took 838.8 ms in the median-duration least-work run before the 524.9 ms of generation. With eight requests the nearest-rank p95 is the maximum.

These runs used PyTorch 2.10 on one Mac with two compute threads per worker. The second pipeline doubles the number of processes and can access more CPU threads. Timings exclude process startup from throughput and include routing, IPC and token decoding. The byte measure counts each returned stage-one tensor once, including discarded work. It excludes the second pipe copy, envelopes, weights and cache storage. A server run also performs streaming writes. No network fabric, GPUs, cross-host recovery or production load was tested.

## Evidence

Five automated tests cover request limits, routing, trace accounting, prompt replay at the input limit and process cleanup when streaming fails. The HTTP check verified streamed counts and final text, rejection of simultaneous runs, malformed or untrusted requests, and a fresh request after recovery.

In the in-app browser, all four recorded modes were inspected. Jumping to failure and advancing a token changed the selected request from two to three committed predictions. A new run with worker loss returned all 184 expected token IDs in the downloaded JSON. An overlong prompt was rejected with the prior results intact. The page fit widths of 320, 390, 768, 1024 and 1440 pixels.

[Cluster](docs/cluster.jpg) · [Failure cursor](docs/recovery.jpg) · [Mobile](docs/mobile.jpg)
