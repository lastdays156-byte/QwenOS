#!/bin/bash
# QwenOS - TOM llama.cpp Build Script
# Reads configuration from build_config.json and compiles with selected options

set -e

REPO_URL="https://github.com/ggerganov/llama.cpp.git"
BUILD_DIR="inference/build"
LIB_DIR="inference/lib"
CONFIG_FILE="inference/build_config.json"

echo "🚀 QwenOS Inference Engine Builder (TOM llama.cpp)"
echo "------------------------------------------------"

# Check for jq or use python fallback
if command -v jq &> /dev/null; then
    USE_JQ=true
else
    echo "⚠️  jq not found, using Python for JSON parsing..."
    USE_JQ=false
fi

# Read configuration
if [ "$USE_JQ" = true ]; then
    ENABLE_MTP=$(jq -r '.enable_mtp' "$CONFIG_FILE")
    ENABLE_TURBOQUANT=$(jq -r '.enable_turboquant' "$CONFIG_FILE")
    CUDA_SUPPORT=$(jq -r '.cuda_support' "$CONFIG_FILE")
    METAL_SUPPORT=$(jq -r '.metal_support' "$CONFIG_FILE")
    BUILD_TYPE=$(jq -r '.build_type' "$CONFIG_FILE")
else
    ENABLE_MTP=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['enable_mtp'])")
    ENABLE_TURBOQUANT=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['enable_turboquant'])")
    CUDA_SUPPORT=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['cuda_support'])")
    METAL_SUPPORT=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['metal_support'])")
    BUILD_TYPE=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['build_type'])")
fi

echo "📋 Configuration:"
echo "   MTP: $ENABLE_MTP"
echo "   TurboQuant: $ENABLE_TURBOQUANT"
echo "   CUDA: $CUDA_SUPPORT"
echo "   Metal: $METAL_SUPPORT"
echo "   Build Type: $BUILD_TYPE"
echo ""

# Create directories
mkdir -p "$BUILD_DIR"
mkdir -p "$LIB_DIR"

# Clone repository if not exists
if [ ! -d "$BUILD_DIR/llama.cpp" ]; then
    echo "📥 Cloning llama.cpp repository..."
    git clone "$REPO_URL" "$BUILD_DIR/llama.cpp"
else
    echo "🔄 Updating existing repository..."
    cd "$BUILD_DIR/llama.cpp" && git pull
    cd ../../..
fi

# Build with dynamic flags
echo "🔨 Compiling inference engine..."
cd "$BUILD_DIR/llama.cpp"

CMAKE_FLAGS="-B build -DCMAKE_BUILD_TYPE=$BUILD_TYPE -DBUILD_SHARED_LIBS=ON"

# Add MTP flag if enabled
if [ "$ENABLE_MTP" = "true" ]; then
    CMAKE_FLAGS="$CMAKE_FLAGS -DLLAMA_MTP=ON"
fi

# Add TurboQuant flag if enabled
if [ "$ENABLE_TURBOQUANT" = "true" ]; then
    CMAKE_FLAGS="$CMAKE_FLAGS -DLLAMA_TURBOQUANT=ON"
fi

# Add CUDA flag if enabled
if [ "$CUDA_SUPPORT" = "true" ]; then
    CMAKE_FLAGS="$CMAKE_FLAGS -DGGML_CUDA=ON"
fi

# Add Metal flag if enabled
if [ "$METAL_SUPPORT" = "true" ]; then
    CMAKE_FLAGS="$CMAKE_FLAGS -DGGML_METAL=ON"
fi

echo "Running: cmake $CMAKE_FLAGS"
cmake $CMAKE_FLAGS

echo "Building targets..."
cmake --build build --config $BUILD_TYPE --target llama --target ggml

# Copy libraries
echo "📦 Installing libraries to $LIB_DIR..."
cp build/bin/libllama.so "$LIB_DIR/" 2>/dev/null || cp build/libllama.so "$LIB_DIR/" 2>/dev/null || echo "Warning: libllama.so not found"
cp build/bin/libggml.so "$LIB_DIR/" 2>/dev/null || cp build/libggml.so "$LIB_DIR/" 2>/dev/null || echo "Warning: libggml.so not found"

echo ""
echo "✅ Build complete! Libraries installed to $LIB_DIR"
echo "   Next steps:"
echo "   1. Run: sudo ldconfig"
echo "   2. Or export LD_LIBRARY_PATH=\$LD_LIBRARY_PATH:$(pwd)/$LIB_DIR"
