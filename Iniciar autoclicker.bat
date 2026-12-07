@echo off
rem Lanza el autoclicker sin ventana de consola.
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw "autoclicker.pyw" & exit /b)
start "" python "autoclicker.pyw"
