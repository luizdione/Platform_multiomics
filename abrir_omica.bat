@echo off
:: omica - auto-start e abertura do browser (herdado de abrir_genomics.bat).
:: Atalho opcional em:
::   C:\Users\luizd\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup

title omica

echo ============================================
echo   omica - iniciando...
echo ============================================

:: Aguarda Docker Desktop inicializar (60 tentativas x 2s)
set TIMEOUT=60
set COUNT=0
:waitdocker
docker info >nul 2>&1
if %errorlevel% == 0 goto dockerok
set /a COUNT+=1
if %COUNT% geq %TIMEOUT% goto dockerfail
echo Aguardando Docker... (%COUNT%/%TIMEOUT%)
timeout /t 2 /nobreak >nul
goto waitdocker

:dockerfail
echo ERRO: Docker nao respondeu. Inicie o Docker Desktop e rode novamente.
pause
exit /b 1

:dockerok
echo Docker OK. Subindo containers...
cd /d "%~dp0"

:: Recursos declarados como external no compose: sem eles o `up` aborta com
:: "network omica_api declared as external, but could not be found". A rede existe assim na
:: maquina do autor (bridge interna) e e compartilhada com o n8n, por isso nao e criada aqui
:: por este compose: um `docker compose down` nao pode apaga-la.
if not exist ".env" (
  echo .env ausente - copiando de .env.example
  copy /y ".env.example" ".env" >nul
)
docker network inspect omica_api >nul 2>&1 || docker network create --internal omica_api
docker volume inspect epigenoma_r_lib >nul 2>&1 || docker volume create epigenoma_r_lib

docker compose up -d
if errorlevel 1 (
  echo.
  echo ERRO: 'docker compose up -d' falhou - veja a mensagem acima.
  pause
  exit /b 1
)

echo Aguardando a UI ficar disponivel na porta 8710...
set COUNT=0
:waitui
powershell -command "try { (New-Object Net.Sockets.TcpClient('localhost',8710)).Close(); exit 0 } catch { exit 1 }" >nul 2>&1
if %errorlevel% == 0 goto uiok
set /a COUNT+=1
if %COUNT% geq 30 goto uifail
timeout /t 2 /nobreak >nul
goto waitui

:uifail
echo UI nao respondeu - abrindo mesmo assim...

:uiok
echo Abrindo a omica no navegador...
start "" "http://localhost:8710"
echo.
echo omica disponivel em: http://localhost:8710
echo API docs em:         http://localhost:8710/api/docs
