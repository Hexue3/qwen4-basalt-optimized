import json, os, sys

p = os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "redistrib_13.0.2.json")
j = json.load(open(p, encoding="utf-8"))
ks = [k for k, v in j.items() if isinstance(v, dict) and "windows-x86_64" in v]
print(len(ks), "windows components")
want = ["cuda_nvcc", "cuda_cudart", "cuda_cccl", "cuda_crt", "libcublas", "cuda_nvrtc", "cuda_nvtx",
        "cuda_driver", "cuda_opencl", "cuda_profiler_api", "cuda_cupti", "libcufft", "libcurand",
        "libcusolver", "libcusparse", "cuda_nvml", "libnvjitlink", "cuda_culi", "cuda_libnvptxcompiler"]
for k in ks:
    v = j[k]
    w = v["windows-x86_64"]
    if k in want or k.startswith("cuda") or k.startswith("lib"):
        print("%-24s %-12s %10s %s" % (k, v.get("version"), w.get("size"), w.get("relative_path")))
