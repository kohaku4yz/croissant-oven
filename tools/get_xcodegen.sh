#!/bin/bash
# XcodeGen at a fixed version, checked against its checksum (Homebrew sometimes fails on the hosted machines).
#   usage: tools/get_xcodegen.sh DIR      the program is then DIR/xcodegen/bin/xcodegen
set -euo pipefail
VERSION=2.49.1
SHA=85a9fc411a8d0c1679093b9cd56f6cc4d6b360758eb8a0819cc730e10730f63b
mkdir -p "$1"
curl -fsSL --retry 5 --retry-all-errors --max-time 120 -o "$1/xcodegen.zip" \
  "https://github.com/yonaskolb/XcodeGen/releases/download/$VERSION/xcodegen.zip"
echo "$SHA  $1/xcodegen.zip" | shasum -a 256 -c -
unzip -qo "$1/xcodegen.zip" -d "$1"
test -x "$1/xcodegen/bin/xcodegen"
