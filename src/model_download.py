"""本地模型检测与 ModelScope 自动下载。

用户从 GitHub 克隆本项目后只有代码、没有模型；运行 app.py 时若检测到
imagine-xl-4.0/ 缺少模型文件（或文件不完整），会自动从 ModelScope 下载，
并在终端（PyCharm 控制台）实时显示下载进度。
"""

import os

MODELSCOPE_REPO = "cagliostrolab/animagine-xl-4.0"

# 与本地 imagine-xl-4.0/ 目录保持一致的最小文件集
REQUIRED_FILES = [
    "animagine-xl-4.0.safetensors",
    "model_index.json",
    "configuration.json",
]

# 模型主文件健康阈值：大于 1GB 才算有效，避免半截下载被误判为已就绪
_MIN_MODEL_BYTES = 1024 ** 3


def model_ready(model_dir: str) -> bool:
    """检查本地模型是否完整可用。"""
    if not os.path.isdir(model_dir):
        return False
    for name in REQUIRED_FILES:
        if not os.path.isfile(os.path.join(model_dir, name)):
            return False
    try:
        size = os.path.getsize(os.path.join(model_dir, REQUIRED_FILES[0]))
    except OSError:
        return False
    return size > _MIN_MODEL_BYTES


def ensure_model_available(model_dir: str) -> str:
    """确保模型可用；缺失或损坏时自动从 ModelScope 下载并实时显示进度。"""
    if model_ready(model_dir):
        return model_dir

    print("=" * 64)
    print(" 未检测到完整模型，将从 ModelScope 自动下载（约 6.5 GB）。")
    print(f" 模型仓库: {MODELSCOPE_REPO}")
    print(f" 目标目录: {os.path.abspath(model_dir)}")
    print(" 网络受限时可设置环境变量 MODELSCOPE_ENDPOINT 指向可用镜像。")
    print("=" * 64)

    try:
        from modelscope import snapshot_download
    except ImportError:
        raise RuntimeError(
            "未安装 modelscope，无法自动下载模型。请先执行: pip install modelscope"
        )

    os.makedirs(model_dir, exist_ok=True)
    snapshot_download(
        MODELSCOPE_REPO,
        local_dir=model_dir,
        allow_patterns=REQUIRED_FILES,
    )

    if not model_ready(model_dir):
        raise RuntimeError(
            "模型下载不完整或校验失败，请检查网络后重新运行（可自动断点续传）。"
        )
    print(f"[OK] 模型就绪: {os.path.abspath(model_dir)}")
    return model_dir
