@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title XAUUSD PREDICT AI
set PYTHONIOENCODING=utf-8
echo ==============================================================================
echo  XAUUSD PREDICT AI - trader AI H24 sull'oro
echo  Prima di continuare: MetaTrader 5 APERTO e collegato al conto (qualsiasi broker, demo o reale).
echo  Lotto e modalita' (OSSERVAZIONE / TRADING) li scegli tu nell'EA sul grafico.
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
set "VENV=%LOCALAPPDATA%\PREDICT_AI_venv"
if not exist "%VENV%\Scripts\python.exe" (
  echo Creo l'ambiente Python separato in %VENV% ...
  %PYEXE% -m venv "%VENV%"
  if errorlevel 1 goto :fail
)
echo Installo o controllo i pacchetti: MetaTrader5, numpy, pandas, tzdata, pillow ...
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements_predict_ai.txt
if errorlevel 1 (
  "%VENV%\Scripts\python.exe" -c "import MetaTrader5, numpy, pandas" >nul 2>nul
  if errorlevel 1 goto :fail
  echo Internet assente o lento: uso i pacchetti gia' installati.
)
if not exist CHIAVI.txt if exist CHIAVI_esempio.txt copy CHIAVI_esempio.txt CHIAVI.txt >nul && echo Creato CHIAVI.txt: incolla le chiavi AI (vedi LEGGIMI) && start notepad CHIAVI.txt
:loop
"%VENV%\Scripts\python.exe" ai_trading_station\scripts\predict_ai.py %*
if errorlevel 3 if not errorlevel 4 exit /b 0
echo.
echo Il trader AI si e' fermato. Riparto da solo tra 30 secondi (chiudi la finestra per fermarlo davvero).
ping -n 31 127.0.0.1 >nul
goto :loop
echo.
echo Il servizio si e' fermato. Premi un tasto per chiudere.
pause >nul
exit /b 0

:nopython
echo.
echo Python 3.10-3.13 a 64 bit non trovato su questo PC.
where winget >nul 2>nul
if errorlevel 1 (
  echo Scarica Python 3.12 a 64 bit da https://www.python.org/downloads/windows/
  echo durante l'installazione spunta "Add python.exe to PATH", poi rilancia AVVIA_PREDICT_AI.bat.
  pause
  exit /b 1
)
echo Premi un tasto per installare Python 3.12 con winget, oppure chiudi la finestra per annullare.
pause >nul
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
echo.
echo Installazione finita: CHIUDI questa finestra e fai di nuovo doppio clic su AVVIA_PREDICT_AI.bat
pause
exit /b 0

:fail
echo.
echo ERRORE durante la preparazione dell'ambiente Python (vedi i messaggi sopra).
echo Fai una foto o copia il testo di questa finestra e mandamelo.
pause
exit /b 1
