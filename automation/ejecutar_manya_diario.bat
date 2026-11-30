@echo off
chcp 65001 > nul
cd /d "%~dp0\.."
python automation/sync_manya_hub.py --mode full --commit
