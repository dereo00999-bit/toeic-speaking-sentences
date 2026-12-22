@echo off
cd /d "%~dp0"
echo Updating video list and sentence index...
python update.py
