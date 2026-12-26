"""Switch the basalt bin exe between the new v0.11.0-gu8-phys build and the old v0.10.0-gu8 build.
Usage: python switch_basalt.py v011 | rollback
"""
import shutil, sys

BIN = r"C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64\bin\basalt.exe"
NEW = r"C:\Qwen4-Basalt\builds\self-v0.11.0-gu8-phys.exe"
OLD = r"C:\Qwen4-Basalt\builds\self-v0.10.0-gu8.exe"

mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode == "v011":
    shutil.copyfile(NEW, BIN); print("installed v0.11.0-gu8-phys ->", BIN)
elif mode == "rollback":
    shutil.copyfile(OLD, BIN); print("restored v0.10.0-gu8 ->", BIN)
else:
    raise SystemExit("usage: switch_basalt.py v011|rollback")
