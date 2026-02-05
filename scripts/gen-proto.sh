#!/usr/bin/env bash
# Generate Python code from protobuf definitions using buf

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
OUTPUT_DIR="$PROJECT_ROOT/src/open_sre/proto"

cd "$PROJECT_ROOT"

# Check if buf is installed
if ! command -v buf &> /dev/null; then
    echo "Error: buf is not installed. Install it from https://buf.build/docs/installation"
    echo "  brew install bufbuild/buf/buf"
    exit 1
fi

# Clean previous generated files
rm -rf "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR"

# Generate code using buf
buf generate

# Create __init__.py files for Python package structure
find "$OUTPUT_DIR" -type d -exec touch {}/__init__.py \;

echo "Proto generation complete. Output: $OUTPUT_DIR"
echo "Generated files:"
find "$OUTPUT_DIR" -name "*.py" | head -20
