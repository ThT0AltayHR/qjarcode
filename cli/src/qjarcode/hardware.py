"""Hardware detection for /train and /doctor."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from typing import Any, Dict


def is_termux() -> bool:
    return "com.termux" in os.environ.get("PREFIX", "") or os.path.isdir("/data/data/com.termux")


def total_ram_bytes() -> int:
    try:
        import psutil  # type: ignore

        return int(psutil.virtual_memory().total)
    except Exception:
        pass
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        pass
    if sys.platform == "darwin":
        try:
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]).strip())
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]

            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))  # type: ignore[attr-defined]
            return int(st.ullTotalPhys)
        except Exception:
            pass
    return 0


def detect() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "os": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": round(total_ram_bytes() / 1024 ** 3, 1),
        "termux": is_termux(),
        "torch": None,
        "cuda": False,
        "gpu": "",
        "vram_gb": 0.0,
        "mps": False,
        "rocm": False,
        "numpy": False,
        "disk_free_gb": round(shutil.disk_usage(os.path.expanduser("~")).free / 1024 ** 3, 1),
    }
    try:
        import numpy  # noqa: F401

        info["numpy"] = True
    except ImportError:
        pass
    try:
        import torch  # type: ignore

        info["torch"] = torch.__version__
        if torch.cuda.is_available():
            info["cuda"] = True
            info["gpu"] = torch.cuda.get_device_name(0)
            info["vram_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1024 ** 3, 1)
            info["rocm"] = bool(getattr(torch.version, "hip", None))
        elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
            info["mps"] = True
            info["gpu"] = "Apple Metal (MPS)"
    except Exception:
        pass
    return info


def device_label(info: Dict[str, Any]) -> str:
    if info.get("cuda"):
        return f"{'ROCm' if info.get('rocm') else 'CUDA'} · {info.get('gpu')} ({info.get('vram_gb')} GB)"
    if info.get("mps"):
        return "Apple MPS"
    return f"CPU · {info.get('cpu_cores')} çekirdek"
