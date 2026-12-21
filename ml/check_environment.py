from __future__ import annotations

import argparse
import importlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def inspect_environment(data_dir: Path | None = None) -> dict[str, Any]:
    """Collect local Python, NVIDIA, PyTorch and optional storage diagnostics."""
    version = sys.version_info
    report: dict[str, Any] = {
        "python": {
            "version": platform.python_version(),
            "executable": sys.executable,
            "supported_for_ml_workspace": (3, 11) <= (version.major, version.minor) < (3, 13),
        },
        "platform": platform.platform(),
        "nvidia_smi": {"available": False, "details": None, "error": None},
        "pytorch": {
            "installed": False,
            "version": None,
            "cuda_available": False,
            "cuda_version": None,
            "gpu_name": None,
            "gpu_vram_gib": None,
            "error": None,
        },
        "storage": None,
        "recommendations": [],
    }

    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            result = subprocess.run(
                [
                    nvidia_smi,
                    "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader",
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            report["nvidia_smi"] = {
                "available": True,
                "details": [line.strip() for line in result.stdout.splitlines() if line.strip()],
                "error": None,
            }
        except (OSError, subprocess.SubprocessError) as exc:
            report["nvidia_smi"]["error"] = str(exc)
    else:
        report["nvidia_smi"]["error"] = "nvidia-smi was not found on PATH."

    try:
        torch = importlib.import_module("torch")
        torch_info = report["pytorch"]
        torch_info["installed"] = True
        torch_info["version"] = str(torch.__version__)
        torch_info["cuda_version"] = getattr(torch.version, "cuda", None)
        torch_info["cuda_available"] = bool(torch.cuda.is_available())
        if torch_info["cuda_available"]:
            properties = torch.cuda.get_device_properties(0)
            torch_info["gpu_name"] = torch.cuda.get_device_name(0)
            torch_info["gpu_vram_gib"] = round(properties.total_memory / (1024 ** 3), 2)
    except ImportError:
        report["pytorch"]["error"] = "PyTorch is not installed in this Python environment."
    except Exception as exc:  # diagnostic command must report broken installs, not crash
        report["pytorch"]["error"] = f"{type(exc).__name__}: {exc}"

    if data_dir is not None:
        requested = data_dir.expanduser()
        probe = requested
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        if probe.exists():
            usage = shutil.disk_usage(probe)
            report["storage"] = {
                "requested_path": str(requested),
                "checked_path": str(probe.resolve()),
                "requested_path_exists": requested.exists(),
                "free_gib": round(usage.free / (1024 ** 3), 2),
                "total_gib": round(usage.total / (1024 ** 3), 2),
            }
        else:
            report["storage"] = {
                "requested_path": str(requested),
                "requested_path_exists": False,
                "error": "No existing parent directory was found for the requested path.",
            }

    if not report["python"]["supported_for_ml_workspace"]:
        report["recommendations"].append("Use Python 3.11 or 3.12 for the ML workspace.")
    if not report["pytorch"]["installed"]:
        report["recommendations"].append(
            "Install the project-pinned PyTorch build after confirming the NVIDIA driver and GPU."
        )
    elif not report["pytorch"]["cuda_available"]:
        report["recommendations"].append(
            "PyTorch cannot access CUDA. Check the NVIDIA driver and install a compatible PyTorch build."
        )
    if not report["nvidia_smi"]["available"]:
        report["recommendations"].append(
            "Check that the NVIDIA driver is installed and nvidia-smi is available."
        )
    if data_dir is None:
        report["recommendations"].append(
            "Pass --data-dir D:\\SmartAgriculture_Data to check the target drive's free space."
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check Python, NVIDIA GPU, PyTorch/CUDA and optional dataset-drive capacity."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Existing or planned dataset directory, for example D:\\SmartAgriculture_Data.",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    args = parser.parse_args()
    report = inspect_environment(args.data_dir)

    if args.json:
        print(json.dumps(report, indent=2))
        return

    print("Smart Agriculture ML environment check")
    print(f"Python: {report['python']['version']} ({report['python']['executable']})")
    print(f"Python version supported: {report['python']['supported_for_ml_workspace']}")
    print(f"NVIDIA utility available: {report['nvidia_smi']['available']}")
    for detail in report["nvidia_smi"]["details"] or []:
        print(f"NVIDIA GPU: {detail}")
    print(f"PyTorch installed: {report['pytorch']['installed']}")
    print(f"PyTorch version: {report['pytorch']['version'] or 'not available'}")
    print(f"CUDA available to PyTorch: {report['pytorch']['cuda_available']}")
    if report["pytorch"]["gpu_name"]:
        print(f"PyTorch GPU: {report['pytorch']['gpu_name']}")
        print(f"GPU VRAM: {report['pytorch']['gpu_vram_gib']} GiB")
    if report["storage"]:
        print(f"Storage: {json.dumps(report['storage'])}")
    for recommendation in report["recommendations"]:
        print(f"Next action: {recommendation}")


if __name__ == "__main__":
    main()
