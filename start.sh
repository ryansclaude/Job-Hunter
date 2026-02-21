#!/bin/bash
set -e

cd "$(dirname "$0")"

# Create virtualenv if it doesn't exist
if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

source .venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Install Playwright browsers (only needed once)
if [ ! -f ".playwright_installed" ]; then
  echo "Installing Playwright browsers..."
  playwright install chromium
  touch .playwright_installed
fi

# Create data directory
mkdir -p data

echo ""
echo "Starting ClaudeMoney Job Hunter..."
echo "Open your browser at: http://localhost:8000"
echo ""

uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
