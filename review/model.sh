#!/usr/bin/env bash
# Download only immutable dependencies. Recheck cache hits before execution.
set -euo pipefail
mkdir -p "$RUNNER_TEMP/ai"
cd "$RUNNER_TEMP/ai"

fetch() {
    local filename="$1" sum="$2" url="$3"
    if ! test -f "$filename"; then
        curl --disable --fail --silent --show-error --location --retry 3 \
            --max-time 360 --proto '=https' --proto-redir '=https' --output "$filename" "$url"
    fi
    printf '%s  %s\n' "$sum" "$filename" | sha256sum --check --strict -
}

fetch llama.tgz 874d9e3b0623f0c88e96040bc31dc0dcb0dc6d5e76c7013f40fa06150090ccf2 \
    'https://github.com/ggml-org/llama.cpp/releases/download/b13556/llama-b13556-bin-ubuntu-x64.tar.gz'
fetch review.gguf 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597 \
    'https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf?download=true'
