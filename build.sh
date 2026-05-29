#!/bin/bash
set -e

echo "=== QwenOS Build Script ==="

# 1. Build Python environment
echo "[1/4] Setting up Python environment..."
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Build TOM llama.cpp inference engine
echo "[2/4] Building inference engine..."
cd inference
chmod +x build_engine.sh
./build_engine.sh
cd ..

# 3. Build Rust/Tauri backend
echo "[3/4] Building Rust backend..."
cd src-tauri
cargo build --release
cd ..

# 4. Build Svelte frontend
echo "[4/4] Building Svelte frontend..."
cd src
npm install
npm run build
cd ..

echo ""
echo "=== Build Complete ==="
echo "Run the application with: ./src-tauri/target/release/qwenos"
echo "Or in development mode: cd src && npm run dev"
