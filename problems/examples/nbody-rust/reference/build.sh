#!/usr/bin/env bash
# nbody-rust reference build: offline, zero dependencies.
set -euo pipefail
cargo build --release --offline
