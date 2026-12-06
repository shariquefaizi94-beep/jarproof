#!/usr/bin/env sh
# Builds jarproof/examples/legacy-bank.jar the way old code often ships: Java 8 bytecode, no debug info.
set -eu
cd "$(dirname "$0")"
rm -rf build && mkdir -p build
javac --release 8 -g:none -nowarn -d build $(find src -name '*.java')
jar --create --file ../jarproof/examples/legacy-bank.jar --date=2026-01-01T00:00:00Z -C build .
rm -rf build
echo "Built jarproof/examples/legacy-bank.jar"
