@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "CUDA_PATH=C:\Qwen4-Basalt\cuda13\v13.0.2"
set "PATH=C:\Qwen4-Basalt\cuda13\v13.0.2\bin;%PATH%"
cmake --build C:\Qwen4-Basalt\build\v010-base --target basalt -j 12 > C:\Qwen4-Basalt\logs\build-v010-base.log 2>&1
echo BUILD_EXIT=%errorlevel% >> C:\Qwen4-Basalt\logs\build-v010-base.log
