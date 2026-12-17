@echo off
setlocal enabledelayedexpansion
title LFI 2027 - Intelligence multi-agents universelle
cd /d "%~dp0"

echo.
echo  ============================================
echo   L F I   2 0 2 7  -  Laurent Voanh
echo   Intelligence multi-agents universelle
echo   Article - Animation SVG - Emission audio
echo  ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [LFI] Python introuvable. Installe Python depuis python.org
    echo       en cochant "Add Python to PATH", puis relance ce fichier.
    pause
    exit /b 1
)

if exist "app\main.py" goto :deps

echo [LFI] Fichiers absents : installation automatique depuis GitHub...
set "REPO=LaurentVoanhcool/lsocioV2"
set "ZIP=lfi-repo.zip"

set "GOT="
echo [LFI] Essai de la branche main...
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/!REPO!/archive/refs/heads/main.zip' -OutFile '!ZIP!' } catch { exit 1 }" >nul 2>nul
if exist "!ZIP!" (
    if exist "_tmp" rmdir /s /q "_tmp"
    powershell -NoProfile -Command "Expand-Archive -Force -Path '!ZIP!' -DestinationPath '_tmp'" >nul 2>nul
    set "SRC="
    for /d %%D in ("_tmp\*") do set "SRC=%%D"
    if exist "!SRC!\LFI\app\main.py" set "GOT=1"
)
if not defined GOT (
    echo [LFI] Echec du telechargement. Verifie ta connexion internet
    echo       puis relance, ou telecharge le dossier LFI manuellement.
    if exist "_tmp" rmdir /s /q "_tmp"
    if exist "!ZIP!" del "!ZIP!"
    pause
    exit /b 1
)

echo [LFI] Installation des fichiers LFI a cote du lanceur...
robocopy "!SRC!\LFI" . /E /NFL /NDL /NJH /NJS /NP /XF lfi.bat >nul
if errorlevel 8 (
    echo [LFI] Erreur pendant la copie des fichiers.
    pause
    exit /b 1
)
if exist "_tmp" rmdir /s /q "_tmp"
if exist "!ZIP!" del "!ZIP!"
echo [LFI] Installation terminee.

:deps
if not exist ".venv" (
    echo [LFI] Creation de l'environnement virtuel...
    python -m venv .venv
    if errorlevel 1 (
        echo [LFI] Impossible de creer le venv.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo [LFI] Verification des dependances...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
if errorlevel 1 (
    echo [LFI] Echec de l'installation des dependances. Verifie ta connexion.
    pause
    exit /b 1
)

echo.
echo [LFI] Demarrage du serveur sur http://127.0.0.1:8602
echo       (laisse cette fenetre ouverte ; Ctrl+C pour arreter)
echo.
start "" http://127.0.0.1:8602
python -m app.main

pause
