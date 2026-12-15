# Decisions

* Accept the independent evaluator's blinded corpus. Store its digest before development. Only the evaluator needs the expected answers.
* Accept the [CC0 LED display](https://github.com/velnias75/Geometry-Nodes-LED-Display/tree/c5fe1d07ef49930f7d73c9f40d3c9f45966baac7) as an external test of dependency detection. Use its original modifier with the native worker. Compare densities 36, 48 and 55 against 15,000 faces and check missing fonts independently. Low cost, no extension dependency.
* Keep Blender builds isolated. The 5.3 runner reads modifier properties.inputs, while the 4.5 compiler accesses modifier ID properties. An exact build preflight prevents silently changing the API under either worker.

Accept [SmolVLM 500M](https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF/tree/72e986006ef53e37cdd3f6d4241c90b0f01df376) for exploratory image questions only. Apache 2.0, Q8_0 model and projector verified against pinned LFS digests. llama.cpp b13171 supplies llama-mtmd-cli. Blender world bounds predict panel orientation in 3/3 orthographic views. Vision gets 2/3, calling the front vertical. It correctly reports unreadable lettering on 3/3 solid views where structured dimensions abstain. All three lettering labels are negative, so add positive controls before trusting legibility. Keep numerical verdicts deterministic.

Accept the independent evaluator's warning that an exact plan alone cannot verify the verdict. Probe all executable plans against both measured cases and synthetic boundaries. Fail the command on source drift, inconsistent replays, missed seeds, wrong passes or inadequate interpretation. Treat synthetic combinations as numerical tests only.

Accept the reviewer's three witnessed false passes. Validate graph state after setting the test frame, require a connected active output and count linked unbound ID ports. Preserve the initial ordered mesh hash on change rules. Reject substituting vertex centroids for box centers. This conservative dependency policy may flag an optional linked socket.
