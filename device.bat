@echo off
setlocal

where adb >nul 2>&1
if errorlevel 1 (
    echo ADB executable not found in PATH. Skipping Android device setup.
    exit /b 0
)

if not defined ADB_PORT set ADB_PORT=5555

echo Disconnecting old connections...
adb disconnect

if defined DEVICE_IP (
    echo Connecting to configured device %DEVICE_IP%:%ADB_PORT%...
    adb connect %DEVICE_IP%:%ADB_PORT%
    exit /b 0
)

echo Setting up USB-connected device for ADB over Wi-Fi...
adb tcpip %ADB_PORT%
timeout /t 3 /nobreak >nul

set ip=
for /f "tokens=2" %%G in ('adb shell ip addr show wlan0 2^>nul ^| find "inet "') do set ipfull=%%G
if defined ipfull (
    for /f "tokens=1 delims=/" %%G in ("%ipfull%") do set ip=%%G
)

if defined ip (
    echo Connecting to device with IP %ip%:%ADB_PORT%...
    adb connect %ip%:%ADB_PORT%
) else (
    echo No ADB device IP detected. Set DEVICE_IP env var or connect via USB.
)
