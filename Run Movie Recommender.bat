@echo off
cd /d "%~dp0"
python movie_recommender.py
if errorlevel 1 pause
