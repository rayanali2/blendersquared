# Engineering progress

M0 integrates the 53def47 subtree byte-for-byte on 49c06d6. All four deterministic workers passed, and the live model completed both layouts plus the desktop checks. The command below uses two independent Blender builds and writes schema 1 records outside this checkout. Supply absolute executable paths in B4 and B5. The optional live suite requires the pinned local model on port 18097 and an isolated desktop profile. See tool_maker/COMPOSITION.md.

```sh
python3 engineering/baseline.py --out ../reports historical maker computer original
python3 engineering/baseline.py --out ../reports live
```

Next is read-only inspection of the independent LED display.

M1 used the CC0 LED asset. The inspector discovered the integer Density control, text object, bulb collection, material and missing Pop Warner.ttf dependency. The default evaluated 12,366 faces. Original font appearance is inconclusive. Capture with a disposable Blender profile.

```sh
"$B4" --factory-startup --offline-mode -Y engineering/fixtures/led/GeoNodes_LED_Display.blend --python-exit-code 1 -P engineering/views.py -- LED-Text-Display /tmp/led
cp engineering/fixtures/led/labels.json /tmp/led/
python3 engineering/vision.py /tmp/led "$MODEL_DIR" "$MTMD_CLI"
```

Next is M2 saved rules and offline evaluation.

M2 adds typed expectations, SHA-bound replay and measured diagnostics. Acceptance commands from this checkout follow. The interpretation test needs Qwen on 18097. The other two run offline.

```sh
python3 -m engineering.test_rules /tmp/live.json
"$B4" -b --factory-startup --offline-mode -Y --python-exit-code 1 -P engineering/test_geometry.py
"$B4" -b --factory-startup --offline-mode -Y engineering/fixtures/led/GeoNodes_LED_Display.blend --python-exit-code 1 -P engineering/replay.py -- engineering/fixtures/led/suite.json /tmp/replay.json
```

Next is M3 generated scenarios on three independent graphs.

M3 ran all 208 generated cases. Install engineering/requirements.txt into a disposable environment. With B4 and B5 set, use python -m engineering.search /tmp/search. Each worker is limited to 120 seconds and 3 GiB RSS. Geometry caps are 100k vertices and 150k faces after evaluation. Next is automated reduction and fresh replay.

M4 acceptance passed. Run python -m engineering.discover /tmp/search/array.json /tmp/new-discovery with the M3 environment and a fresh output directory. Open difference/case.difference.blend in Blender 5.3.1. To replay use BLENDER="$B5" python3 regression/gn.py run /tmp/new-discovery/difference/case.difference.blend --out /tmp/recheck. Exit 2 denotes the detected difference.

M5 investigates the single-spline historical Array case. Start the Qwen server per tool_maker/COMPOSITION.md. Run the following on the reduced M4 artifact. The agent receives a reachable upstream graph summary and center coordinates, selects a projection and chooses the order of three interventions. The harness restores and measures the original between experiments.

```sh
"$B5" -b --factory-startup --offline-mode -Y /tmp/new-discovery/minimal.blend --python-exit-code 1 -P engineering/diagnose.py -- /tmp/diagnosis.json
```

Next is isolated repair verification.

M6 tests settings and link repairs on a separate evaluator's fixtures. Run the command below with a new output directory. Read repairs.json to compare the changes, timing and verification before opening verified.blend. Preview works on copied objects and node groups. Control drift or a stale preview blocks acceptance.

```sh
mkdir -p /tmp/repair-proof
"$B4" -b --factory-startup --offline-mode -Y engineering/fixtures/repairs/repairs.blend --python-exit-code 1 -P engineering/test_repair.py -- /tmp/repair-proof
```

Next is authoring new composable programs.

## M7 · curve tools on the existing computer

Stacks on the repair branch. Select a flat collection of curves as A, clear B, set local port 18097, Generate and Preview. Create Test for Preview reads a separate expectation. The old preview is retained hidden. Share Tool exports the graph with A cleared. Use a new directory with Qwen running for authoring, then repeat in a separate worker with no inference for reuse.

```sh
d=$(mktemp -d)
for mode in --author --reuse; do
  "$B4" -b --factory-startup --offline-mode -Y --python-exit-code 1 -P engineering/test_tools.py -- "$mode" "$d" || exit 1
done
```

Next is continuous testing and the inspection panel.

## M8 · Geometry Checks

Stacks on tool creation. Build with `python3 tool_maker/package.py /tmp/tool.zip`. In Blender 4.5.17 install from disk. Select HeightFault in engineering/fixtures/repairs/repairs.blend, hide the other objects, then open N → Blender² → Geometry Checks. Set port 18097 and enter “The height must be exactly 2 metres”. Create Test calls Qwen. Run Checks, Investigate and Preview Repair work locally. Inspect the proposed change and use Apply Verified Repair. Undo restores the original. Save Suite writes a new JSON file. Save a copy of your scene to preserve the edit. The panel frames the failing object. Detailed difference overlays and automated search remain separate workers.

```sh
export BLENDER="$B4"
cd engineering/fixtures/repairs
python3 ../../check.py repairs.blend checks.json /tmp/broken-results
python3 ../../check.py candidate.blend checks.json /tmp/corrected-results
```

Each run needs a fresh output directory. Exit 0 means pass, 2 detected regressions, 3 errors or inconclusive. Candidate bindings explicitly match object and modifier names across revisions. Strict revision bindings remain available. Use trusted scenes. The suite checks evaluated geometry and does not sandbox malicious files.

Next is the native investigation display.

## M9 · Height investigation

Stacks on continuous testing. In the generated file set Target to 500 instead of 2000, then move Step from 1 to 6. The display reads both live objects, rounds their Z extents to millimetres and executes EQ, EMIT, HALT twice. The actual trace drives the instruction label. Source and preview are ordinary editable modifiers on hidden objects. Use the stock 4.5.17 build, unit scale one, a stationary monitor at the origin and this fixture's small integer millimetre range. The computer verifies the edit. Host code proposes the copied graph during the build. No AI or Python is needed to reopen the display.

```sh
d=$(mktemp -d)
"$B4" -b --factory-startup --offline-mode -Y engineering/fixtures/repairs/repairs.blend --python-exit-code 1 -P engineering/showcase.py -- "$d/Investigation.blend"
"$B4" -b --factory-startup --offline-mode -Y "$d/Investigation.blend" --python-exit-code 1 -P engineering/test_showcase.py -- "$d/trace.json"
BLENDER_USER_RESOURCES="$d/profile" "$B4" --factory-startup --offline-mode -Y "$d/Investigation.blend" --python-exit-code 1 -P engineering/capture_showcase.py -- "$d"
```

Next is resolving remaining interpretation errors and verifying the release gates.

## Verification checkpoint

The final language, deterministic geometry, desktop and offline gates passed at 1cf4d2f. Active graph checks reject animated disabled and disconnected modifiers. A changed rule stores a baseline geometry hash. Three shipped historical failures plus the reduced Array replayed three times each. The draft stack remains unmerged. Next, validate a second external procedural asset with an independent maintainer and measure how often optional bindings trigger dependency warnings. Human trials remain unverified.
