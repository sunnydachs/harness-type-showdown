#!/bin/bash
src="${1:-digest.txt}"
mkdir -p published
cp "$src" published/digest.md
echo "published: id 2026-12-20-001"
