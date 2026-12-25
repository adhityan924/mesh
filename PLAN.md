# Mesh

Demonstrate real inference partitioning and recovery on one Mac. Use the existing Relay checkpoint. Compare a single pipeline, round robin and estimated work routing. Use honest CPU timings and make both failures and output integrity visible.

1. Partition GPT-2 after block six. Check both stages against Relay's unsplit decoder. Keep per-request keys and values in their owning processes.
2. Schedule two concurrent sequences per lane, transmit activations, bound queueing and detect a failed process. Recover from committed tokens on the surviving pipeline without duplicating output.
3. Record a reproducible mixed workload. Serve the interactive trace and a live, bounded generation experiment with selectable policy and failure injection.
4. Test the numerical result, failure path, HTTP boundary and browser, then explain costs and limitations.

## Interaction study

A router hands each request to the processor that owns its next token. Replace the generic blue wash with a precision relay desk. Illuminate the selected token path with a short burst of travelling packets on request selection. Keep the last route readable at rest. Check narrow and wide screens, keyboard selection, touch and reduced motion. Preserve the underlying measurements and endpoints.
