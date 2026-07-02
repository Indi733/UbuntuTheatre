#!/bin/bash
cd "$(dirname "$0")"
pip3 install flask google-genai requests beautifulsoup4 -q
python3 app.py
