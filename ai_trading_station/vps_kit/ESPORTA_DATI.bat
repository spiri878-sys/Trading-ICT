@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title XAI - Esportazione dati XAUUSD (nessun ordine)
set PYTHONIOENCODING=utf-8
echo ==============================================================================
echo  AI TRADING STATION XAUUSD - KIT FASE 2 - verifica tecnica MT5 Vantage DEMO
echo  Nessun ordine, nessuna modifica a posizioni, lotto o protezioni.
echo  Prima di continuare: MetaTrader 5 Vantage APERTO sul conto DEMO,
echo  pulsante "Algo Trading" SPENTO.
echo ==============================================================================
set "PYEXE="
for %%V in (3.12 3.11 3.13 3.10) do (
  if not defined PYEXE (
    py -%%V -c "import sys" >nul 2>nul && set "PYEXE=py -%%V"
  )
)
if not defined PYEXE (
  python -c "import sys,struct; sys.exit(0 if struct.calcsize('P')==8 and (3,10)<=sys.version_info[:2]<=(3,13) else 1)" >nul 2>nul && set "PYEXE=python"
)
if not defined PYEXE goto :nopython
echo Python trovato: %PYEXE%
set "VENV=%LOCALAPPDATA%\XAI_fase2_venv"
if not exist "%VENV%\Scripts\python.exe" (
  echo Creo l'ambiente Python separato in %VENV% ...
  %PYEXE% -m venv "%VENV%"
  if errorlevel 1 goto :fail
)
echo Installo o controllo i pacchetti: MetaTrader5, numpy, pandas, reportlab, tzdata ...
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements_fase2.txt
if errorlevel 1 goto :fail
"%VENV%\Scripts\python.exe" fase2_check.py --solo-dati %*
echo.
echo Fine. I risultati sono nella cartella "risultati" accanto a questo file.
echo Premi un tasto per chiudere.
pause >nul
exit /b 0

:nopython
echo.
echo Python 3.10-3.13 a 64 bit non trovato su questo VPS.
where winget >nul 2>nul
if errorlevel 1 (
  echo Scarica Python 3.12 a 64 bit da https://www.python.org/downloads/windows/
  echo durante l'installazione spunta "Add python.exe to PATH", poi rilancia questo file.
  pause
  exit /b 1
)
echo Premi un tasto per installare Python 3.12 con winget, oppure chiudi la finestra per annullare.
pause >nul
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
echo.
echo Installazione finita: CHIUDI questa finestra e fai di nuovo doppio clic su ESEGUI_FASE2.bat
pause
exit /b 0

:fail
echo.
echo ERRORE durante la preparazione dell'ambiente Python (vedi i messaggi sopra).
echo Fai una foto o copia il testo di questa finestra e mandamelo.
pause
exit /b 1
