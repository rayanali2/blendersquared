# Native data contract

B2_ApplyCommand receives Geometry, Command and ID. The latter two are single integers. Coordinates are in model units, angles in radians. The Group Output is unprojected mesh data, suitable for committing directly to B2_State.

| Command | Action |
| --- | --- |
| 0 | Pass through |
| 1 | Reset from any state, including an empty source |
| 2, 20, 24 | Add cube, icosphere, plane |
| 3, 4 | Select by positive object ID or zero-based model face index |
| 5, 17 | Move ±0.5 on current axis |
| 6 | Rotate +15° about Z |
| 7, 18 | Scale by 1.2 or its reciprocal |
| 8, 9 | Extrude selected face or subdivide active mesh |
| 10 | Delete active object |
| 11, 13 | Yaw ±15° |
| 12, 14 | Camera distance −1, +1 |
| 15, 16 | Pitch ±10° |
| 19 | Duplicate active object |
| 21, 22, 23 | Set X, Y, Z movement axis |

All selection tests and edits operate on the model stream from B2_Command_Read. The sentinel is an isolated point with b2_kind = 1 and b2_object = 0. Its integer fields are b2_active, b2_axis, b2_count and b2_next. Float fields are b2_yaw, b2_pitch and b2_distance. On the model b2_kind is 0 and b2_object is a positive integer constant across each object. The face-domain b2_selected integer marks at most one polygon. Empty meshes may omit this face attribute.

B2_Pointer unprojects the mouse to local units. B2_Dispatch takes the original carrier and floats X and Y. Its two scalar outputs feed B2_ApplyCommand. The B2_Display modifier takes that same original carrier and has two independent switches. Model Only takes precedence over Pixel Preview. No feedback path from the display enters a command.

The camera targets the origin. It uses Z-up and a positive forward depth, with focal length 10 screen units. The inner viewport spans X from −5.6 to 4.6 and Y from −3.75 to 3.75. The center is (−0.5, 0). Near depth is 0.5. The clipped triangles have outer Z = 0.021 + 0.046 / depth. Pixel mode interpolates this value barycentrically and keeps the maximum at each covered cell.
