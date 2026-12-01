"""Gera o artefato `.aws-sam/build` compatível com AWS Lambda Linux x86_64 usando `uv` (sem Docker)."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / ".aws-sam" / "build"
FN_NAME = "BuscaEmpregoDailyFunction"
FN_DIR = BUILD_DIR / FN_NAME


def _find_uv() -> str:
    uv_bin = shutil.which("uv")
    if uv_bin:
        return uv_bin
    candidate = Path.home() / ".local" / "bin" / ("uv.exe" if os.name == "nt" else "uv")
    if candidate.is_file():
        return str(candidate)
    raise FileNotFoundError("Executável `uv` não encontrado no PATH nem em ~/.local/bin.")


def build_lambda_package() -> Path:
    uv_exe = _find_uv()
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    FN_DIR.mkdir(parents=True, exist_ok=True)

    cmd = [
        uv_exe,
        "pip",
        "install",
        "--python-platform",
        "x86_64-unknown-linux-gnu",
        "--python-version",
        "3.12",
        "--only-binary=:all:",
        "-r",
        str(ROOT / "requirements-lambda.txt"),
        "--target",
        str(FN_DIR),
    ]
    subprocess.run(cmd, check=True)

    # Copia código e configurações necessárias (ignorando __pycache__ e .pyc)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
    shutil.copytree(ROOT / "src", FN_DIR / "src", ignore=ignore, dirs_exist_ok=True)
    shutil.copy2(ROOT / "main.py", FN_DIR / "main.py")

    cfg_dst = FN_DIR / "config"
    cfg_dst.mkdir(parents=True, exist_ok=True)
    for cfg_name in ("filtros.yaml", "categorias.yaml"):
        src_cfg = ROOT / "config" / cfg_name
        if src_cfg.is_file():
            shutil.copy2(src_cfg, cfg_dst / cfg_name)

    template_text = (ROOT / "template.yaml").read_text(encoding="utf-8")
    built_template = template_text.replace("CodeUri: .", f"CodeUri: {FN_NAME}", 1)
    (BUILD_DIR / "template.yaml").write_text(built_template, encoding="utf-8")
    return BUILD_DIR / "template.yaml"


if __name__ == "__main__":
    out_tpl = build_lambda_package()
    print(f"Build SAM Linux x86_64 concluído em: {out_tpl}")
