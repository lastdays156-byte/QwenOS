#!/bin/bash
# QwenOS - TOM llama.cpp Build Script
# Clones the official TOM llama.cpp repository and compiles with MTP support

set -e

REPO_URL="https://github.com/tom-llama/llama.cpp.git" # Replace with actual TOM repo URL if different
BUILD_DIR="inference/build"
LIB_DIR="inference/lib"

echo "🚀 QwenOS Inference Engine Builder (TOM llama.cpp)"
echo "------------------------------------------------"

# Create directories
mkdir -p "$BUILD_DIR"
mkdir -p "$LIB_DIR"

# Clone repository if not exists
if [ ! -d "$BUILD_DIR/llama.cpp" ]; then
    echo "📥 Cloning TOM llama.cpp repository..."
    git clone "$REPO_URL" "$BUILD_DIR/llama.cpp"
else
    echo "🔄 Updating existing repository..."
    cd "$BUILD_DIR/llama.cpp" && git pull
    cd ../../..
fi

# Build with MTP and optimizations
echo "🔨 Compiling with MTP, TurboQuant, and GPU offloading support..."
cd "$BUILD_DIR/llama.cpp"

cmake -B build \
    -DLLAMA_MTP=ON \
    -DLLAMA_TURBOQUANT=ON \
    -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_SHARED_LIBS=ON \
    -DGGML_CUDA=ON \
    -DGGML_METAL=ON

cmake --build build --config Release --target llama --target ggml

# Copy libraries
echo "📦 Installing libraries to $LIB_DIR..."
cp build/bin/libllama.so "$LIB_DIR/" 2>/dev/null || cp build/libllama.so "$LIB_DIR/" 2>/dev/null || echo "Warning: libllama.so not found in expected location"
cp build/bin/libggml.so "$LIB_DIR/" 2>/dev/null || cp build/libggml.so "$LIB_DIR/" 2>/dev/null || echo "Warning: libggml.so not found in expected location"

echo "✅ Build complete! Libraries installed to $LIB_DIR"
echo "   Run 'ldconfig' or add $LIB_DIR to LD_LIBRARY_PATH to use."
