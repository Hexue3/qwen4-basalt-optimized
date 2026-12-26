@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "CUDA_PATH=C:\Qwen4-Basalt\cuda13\v13.0.2"
set "PATH=C:\Qwen4-Basalt\cuda13\v13.0.2\bin;%PATH%"
cmake -S C:\UpstreamWork\basalt\basalt-0.11.0-gu8 -B C:\UpstreamWork\basalt\build-v011-gu8 -G Ninja -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=qwen4exp -DBASALT_PYTHON_ENV=OFF -DCMAKE_CUDA_COMPILER=C:/Qwen4-Basalt/cuda13/v13.0.2/bin/nvcc.exe -DCMAKE_CUDA_ARCHITECTURES=120 > "C:\UpstreamWork\basalt\build-v011-gu8.log" 2>&1
echo CONFIGURE_EXIT=%errorlevel% >> "C:\UpstreamWork\basalt\build-v011-gu8.log"
cmake --build C:\UpstreamWork\basalt\build-v011-gu8 --target basalt -j 12 >> "C:\UpstreamWork\basalt\build-v011-gu8.log" 2>&1
echo BUILD_EXIT=%errorlevel% >> "C:\UpstreamWork\basalt\build-v011-gu8.log"