@echo off
REM ---------------------------------------------------------------------------
REM  Auto Piano Player - gerador do executavel (Windows)
REM
REM  Basta dar dois cliques neste arquivo. Ele cria um ambiente virtual proprio,
REM  instala o que falta e cospe o AutoPianoPlayer.exe dentro da pasta dist\.
REM ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"

echo.
echo === Auto Piano Player - build do executavel ===
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [ERRO] Python nao encontrado. Instale em https://python.org
        echo        e marque a opcao "Add Python to PATH".
        pause
        exit /b 1
    )
    set "PY=python"
)

if not exist ".venv-build\Scripts\python.exe" (
    echo [1/4] Criando ambiente virtual de build...
    %PY% -m venv .venv-build || goto :erro
) else (
    echo [1/4] Ambiente virtual ja existe.
)

set "VPY=.venv-build\Scripts\python.exe"

echo [2/4] Instalando dependencias...
"%VPY%" -m pip install --upgrade pip --quiet || goto :erro
"%VPY%" -m pip install -r requirements-build.txt --quiet || goto :erro

echo [3/4] Empacotando com PyInstaller (pode demorar alguns minutos)...
"%VPY%" -m PyInstaller AutoPianoPlayer.spec --noconfirm --clean || goto :erro

echo [4/4] Pronto!
echo.
echo Executavel gerado em: %cd%\dist\AutoPianoPlayer.exe
echo.
if exist "dist\AutoPianoPlayer.exe" start "" explorer "%cd%\dist"
pause
exit /b 0

:erro
echo.
echo [ERRO] O build falhou. Veja as mensagens acima.
pause
exit /b 1
