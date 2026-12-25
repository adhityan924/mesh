# Mesh design

Show a cluster operator where the next token came from. Pair a schematic of two CPU pipelines with a linked timeline, request detail and policy comparisons. Use a pale instrument panel, cobalt and orange routes, visible labels and a dark plotting surface. Reuse the trace inspection idea from Relay and the playback controls from Downrange. Separate stored measures from runs requested by the visitor.

```mermaid
flowchart LR
  U[Browser] --> G[Local coordinator]
  G --> Q[Bounded admission and routing]
  Q --> A[Worker A1 blocks 1 to 6]
  Q --> B[Worker B1 blocks 1 to 6]
  A -->|Float32 hidden states via coordinator| C[Worker A2 blocks 7 to 12]
  B -->|Float32 hidden states via coordinator| D[Worker B2 blocks 7 to 12]
  C --> J[Committed tokens]
  D --> J
  J -->|Decode or replay prefix| Q
  J --> U
```

The message boundary is a private local process pipe. No exposed worker ports. One coordinator owns all assignments. Each stage holds only its part of each active request's cache. The second stage returns a greedy prediction. On a lost worker, drain neither half of the damaged lane. Discard uncommitted work, retain returned token IDs and recompute the prefix on the surviving lane. Close the cluster after each experiment. This trades startup time for isolation.

## Ownership and failure boundary

The coordinator owns request order, per-lane assignment and committed IDs. A worker holds one in-flight operation. A lane overlaps two sequences by letting its first stage start another sequence while the second finishes the previous prediction. Each process has two cache slots. The first message for a slot replaces the prior cache. Both stages verify the next position. A stage owns six transformer blocks, with a tied embedding table used at both ends.

The live workload uses a single HTTP writer and a bounded set of eight requests. Workers have no public address. A lost pipe during generation retires its entire lane. The remaining lane finishes its active slots before admitting recovered work. Its first forward pass includes the original input and every committed token for that request. No old prediction is streamed twice. Losing the only remaining lane aborts generation. A stalled worker times out, with no promise of migration for a hang. A coordinator or machine failure loses the run.

## Dashboard interaction

Set the topology in #0b172b with #73a6ff and #ffad6d lanes against #ebf3ff paper. Color each committed token by the pipeline that returned it. On failover, the strip keeps the original prefix color and reveals the recovered output as replay advances. Set event summaries in tabular Geist. Honor reduced motion and retain direct keyboard access.

## Interaction study

Replace the generic blue wash with a precision relay desk. Illuminate the selected token path with a short burst of travelling packets on request selection. Keep the last route readable at rest. Use native controls and existing local artwork. Restart from the latest selection when interrupted. Reduced motion goes directly to the final state. Stack the desktop instruments on narrow screens and keep native scrolling.
