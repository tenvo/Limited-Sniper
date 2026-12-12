@echo off
rem Builds the two launchers in the sniper folder, with icon.ico as their icon:
rem   "Limited-Sniper GUI.exe"  opens the window (app\gui.py), no console
rem   "Limited-Sniper.exe"      runs the terminal version (app\sniper.py) in a console
cd /d "%~dp0"
set CSC="%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
%CSC% /nologo /target:winexe /optimize+ /win32icon:..\assets\icon.ico /reference:System.Windows.Forms.dll ^
  /out:"..\Limited-Sniper GUI.exe" LimitedSniperGUI.cs
if %errorlevel% neq 0 (echo Build failed: Limited-Sniper GUI.exe & exit /b 1)
%CSC% /nologo /target:exe /optimize+ /win32icon:..\assets\icon.ico ^
  /out:"..\Limited-Sniper.exe" LimitedSniper.cs
if %errorlevel% neq 0 (echo Build failed: Limited-Sniper.exe & exit /b 1)
echo Built "Limited-Sniper GUI.exe" and "Limited-Sniper.exe"
