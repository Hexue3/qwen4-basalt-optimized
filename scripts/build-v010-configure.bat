@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "CUDA_PATH=C:\Qwen4-Basalt\cuda13\v13.0.2"
set "PATH=C:\Qwen4-Basalt\cuda13\v13.0.2\bin;%PATH%"
cmake -S C:\Qwen4-Basalt\src\basalt-0.10.0 -B C:\Qwen4-Basalt\build\v010-base -G Ninja -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=qwen4exp -DBASALT_PYTHON_ENV=OFF -DCMAKE_CUDA_COMPILER=C:/Qwen4-Basalt/cuda13/v13.0.2/bin/nvcc.exe -DCMAKE_CUDA_ARCHITECTURES=120
echo CONFIGURE_EXIT=%errorlevel%
