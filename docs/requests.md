# English requests in Geometry Nodes

Type one command in **Request**. Connect the intended objects through the modifier sockets. “Selection”, “these meshes”, and similar phrases always refer to those inputs. Changing Blender's active selection alone has no effect. Use the separate **Clearance** control for dimensions.

| Try this | Intent |
| --- | --- |
| Build a shelf under the selection | 2 · shelf |
| Could you fit a tray around these objects? | 3 · tray |
| Clean up these meshes | 4 · cleanup |
| Prepare assets for handoff | 4 · cleanup |
| Make a channel | 5 · channel |

**AG Request** parses a restricted English grammar. It supplies an integer goal to the downstream system. Parsing alone never establishes that an object exists, measures the scene, chooses a sequence of edits, or authorizes a commit. Object validation belongs to the scene input layer. This release does not resolve object names, infer which object a pronoun refers to, or accept multiple instructions.

## Supported forms

Use up to **96 characters** before normalization and **12 words** after normalization. Letter case is ignored for ASCII letters. Spaces, tabs, carriage returns and newlines separate words. A single final period, exclamation mark or question mark is optional. Other punctuation, numbers and words outside the vocabulary below are rejected.

Read brackets as optional and the vertical bar as a choice. A command may have both an introductory and a final “please”.

```text
request   = [ (can | could | would) you ] [ please ] command [ please ]

command   = build [ a | the | my ] [ fitted ] shape
          | (clean | tidy) [ up ] scope [ for handoff ]
          | cleanup scope [ for handoff ]
          | (prepare | prep) scope for handoff

build     = make | build | create | add | fit | generate | model | construct
shape     = shelf [ (under | below | beneath | for) scope ]
          | (tray | channel) [ (around | for) scope ]
scope     = [ the | my ] selection
          | [ the | my | these ] [ selected ] items
items     = objects | meshes | assets | items | models
```

“Build a tray below the selection” has a conflicting relationship. “Clean up Cube.001” introduces an object name. “Do not make a channel” contains negation. All three return intent zero.

## Native interface

The builder in [requests_gn.py](../requests_gn.py) generates four groups. **AG Normalize** folds case and whitespace. **AG Read Word** splits off one whole word and assigns a vocabulary class. **AG Grammar** advances a finite-state machine. A missing transition enters an absorbing reject state. **AG Request** runs exactly twelve iterations in a Repeat Zone, carrying unconsumed text, state, intent and the number of unknown words. Extra words or excess raw length invalidate the entire command, including any acceptable prefix. The saved graphs need no script, tokenizer service or regex engine.

The group takes one string, `Request`, and outputs integers `Intent` and `Reason`. Invalid commands always produce `Intent = 0`.

| Reason | Meaning |
| --- | --- |
| 0 | Accepted |
| 1 | Empty after normalization |
| 2 | More than 96 characters or 12 words |
| 3 | Unknown word or punctuation |
| 4 | Invalid word order, missing argument or conflicting commands |

## Reproduce

Run `BLENDER=/path/to/blender ./run.sh tests/requests_gn.py` from the project directory. [The test](../tests/requests_gn.py) edits the actual native modifier, checks two integer point attributes, saves a temporary file, reopens it with auto-execution disabled and repeats the corpus in reverse. [Blender 4.5.17 results](../reports/requests.log) show all 61 accepted and 125 rejected requests matched on each pass. These are synthetic grammar checks. Timing includes dependency graph updates and attribute readback on a one-point test host and excludes model and geometry execution.
