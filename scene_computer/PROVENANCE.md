# Source and scope

This directory imports the Blender² scene computer from local revision `2529b84ed80c548ab49afd4fbbbf003eea926907`. It has separate ancestry from the native Blender² project at the repository root. This optional extension has its own runtime and tests. It changes no part of that original file or build.

The extension declares GPL-3.0-or-later in [its manifest](extension/blender_manifest.toml). See [COPYING](extension/COPYING). The node compiler and tests come from the same Blender² work. Only the necessary helpers were extracted from the broader compiler. The package generates its own geometry and monitor using Blender nodes. No model weights, pretrained graph, downloaded add-on, third-party Python package, upstream node assets or screen recordings are redistributed.

The numerical regression fixture in fixtures.json contains evaluated vertices and faces from our Curve to Tube input. The original comparison used Blender assets [fd26937c](https://projects.blender.org/blender/blender-assets/commit/fd26937c79842726b843953d8293d34c148dc653) and [d14ab62a](https://projects.blender.org/blender/blender-assets/commit/d14ab62af57d0901f3fc80ed95b48e27bdcecde8), recorded as CC0 by the original fixture project. See [the fix](https://projects.blender.org/blender/blender-assets/pulls/84). [Two Figma](https://devpost.com/software/2-figma) inspired the visible computer.

The optional launcher downloads [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) (MIT) and [Qwen3-4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b) (Apache 2.0) separately. Both downloads are pinned by SHA-256. Neither component is part of the source tree or extension archive.
