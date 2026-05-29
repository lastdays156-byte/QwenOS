#!/bin/bash
set -e

echo "=========================================="
echo "  QwenOS Build Script"
echo "=========================================="

# Check prerequisites
command -v rustc >/dev/null 2>&1 || { echo "Rust is required but not installed. Please install Rust."; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "Node.js is required but not installed. Please install Node.js."; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "Python 3 is required but not installed."; exit 1; }

echo "[1/5] Setting up Python Environment..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo "[2/5] Building Rust Backend (Tauri)..."
cd src-tauri
cargo build --release
cd ..

echo "[3/5] Building Svelte Frontend..."
npm install
npm run build

echo "[4/5] Bundling Assets..."
# Tauri CLI usually handles this, but explicit step for clarity
if command -v cargo >/dev/null 2>&1; then
    cargo install tauri-cli
    cargo tauri build
fi

echo "[5/5] Finalizing..."
echo "Build complete! Executable located in: src-tauri/target/release/"
echo ""
echo "To run QwenOS:"
echo "  ./src-tauri/target/release/qwenos"
echo ""
echo "Or via Python (Dev Mode):"
echo "  source venv/bin/activate"
echo "  python main.py"
