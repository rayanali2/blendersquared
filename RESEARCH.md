# Decisions

* Accept the independent evaluator's blinded corpus. Store its digest before development. Only the evaluator needs the expected answers.
* Accept the [CC0 LED display](https://github.com/velnias75/Geometry-Nodes-LED-Display/tree/c5fe1d07ef49930f7d73c9f40d3c9f45966baac7) as an external test of dependency detection. Use its original modifier with the native worker. Compare densities 36, 48 and 55 against 15,000 faces and check missing fonts independently. Low cost, no extension dependency.
* Keep Blender builds isolated. The 5.3 runner reads modifier properties.inputs, while the 4.5 compiler accesses modifier ID properties. An exact build preflight prevents silently changing the API under either worker.
