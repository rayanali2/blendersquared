#!/bin/bash
# Fetch an immutable, verified local stack. Neither asset is included in the ZIP.
set -euo pipefail
if [[ "$(uname -sm)" != "Darwin arm64" ]]; then
  echo "This installer targets Apple silicon. See scene_computer/README.md for other platforms." >&2
  exit 1
fi
cache="${B2_RUNTIME:-$PWD/.local-model}"
mkdir -p "$cache"
cd "$cache"
fetch_checked() {
  local name="$1" sha="$2" url="$3"
  if ! test -e "$name"; then
    curl --fail --show-error --location --retry 3 --proto '=https' --proto-redir '=https' -o "$name.part" "$url"
    printf '%s  %s\n' "$sha" "$name.part" | shasum -a 256 -c -
    mv "$name.part" "$name"
  fi
  printf '%s  %s\n' "$sha" "$name" | shasum -a 256 -c -
}
fetch_checked bin.tgz 2aabc6be47f7287c30c734c6af2118a765b8e1db17bde84af3a34c134561d84b https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-macos-arm64.tar.gz
fetch_checked qwen.gguf 7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5 'https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf?download=true'
if [[ "${1:-}" == --check ]]; then exit 0; fi
tar -xzf bin.tgz
exec ./llama-b13171/llama-server -m qwen.gguf -a blender-local --host 127.0.0.1 --port 8088 -c 8192 -np 1 --jinja --reasoning off --no-webui
