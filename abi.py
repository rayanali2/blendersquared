"""Observation ABI 2. A call is an opcode with one implicit scoped object handle."""

import machine

FIELDS = "Valid Branch Delta Unique Hits X Y Z V E F Islands Boundary Handle Phase Intent".split()
# Signed millimeters are retained in R5 to R7. Low bytes in the diagnostic stream.
DIAGNOSTIC = "".join(f"LI 15 {i}\nREAD {i} 15\n" for i in range(15)) + """
LI 15 255
AND 1 1 15
EMIT 1
AND 4 4 15
EMIT 4
AND 5 5 15
EMIT 5
AND 6 6 15
EMIT 6
AND 7 7 15
EMIT 7
HALT
"""
# Bucket observations using comparisons in the scalar ISA. Predictions never see object ID.
ENCODE = """
LI 15 14
READ 1 15
CTX 1 0
LI 15 0
READ 2 15
LI 14 5
ADD 2 2 14
CTX 2 1
LI 15 1
READ 3 15
GT 3 3 0
LI 14 7
ADD 3 3 14
CTX 3 2
LI 15 2
READ 4 15
LI 14 250
GT 5 4 14
GT 4 4 0
ADD 4 4 5
LI 14 9
ADD 4 4 14
CTX 4 3
LI 15 3
READ 5 15
LI 14 12
ADD 5 5 14
CTX 5 4
LI 15 15
READ 6 15
LI 14 13
ADD 6 6 14
CTX 6 5
"""
POLICY = ENCODE + machine.FORWARD + "HALT\n"
NAMES = [
    "stop",
    "inspect",
    "split",
    "snap",
    "weld",
    "accept",
    "refuse",
    "base",
    "sides",
    "ends",
    "prune",
]


def encode(words):
    v, b, d, u = words[:4]
    return [words[14], 5 + v, 7 + int(b > 0), 9 + int(d > 0) + int(d > 250), 12 + u, 13 + words[15]]
