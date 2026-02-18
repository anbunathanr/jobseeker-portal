#!/bin/bash
# Build script for Lambda layer

# Create python directory structure
mkdir -p python/lib/python3.11/site-packages

# Install dependencies
pip install -r requirements.txt -t python/lib/python3.11/site-packages/

# Create layer zip
zip -r shared-layer.zip python/