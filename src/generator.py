"""Generate images with Animagine XL 4.0 (auto GPU/CPU, auto model download)."""

import os
import threading

import torch
from diffusers import EulerAncestralDiscreteScheduler, StableDiffusionXLPipeline

from src import config
from src.model_download import ensure_model_available


def detect_device():
    """自动选择设备：CUDA GPU > Apple MPS > CPU，并返回对应精度。"""
    if torch.cuda.is_available():
        return "cuda", torch.float16
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps", torch.float16
    return "cpu", torch.float32


class ImageGenerator:

    def __init__(self, model_path: str):
        # 模型缺失时先从 ModelScope 自动下载（终端实时显示进度）
        model_path = ensure_model_available(model_path)
        model_path = os.path.abspath(model_path)

        if os.path.isdir(model_path):
            sfiles = [f for f in os.listdir(model_path) if f.endswith(".safetensors")]
            if sfiles:
                model_path = os.path.join(model_path, sfiles[0])

        device, dtype = detect_device()

        print(f"  Loading model from {model_path}...")
        print(f"  Device: {device.upper()} | dtype: {dtype}")

        import huggingface_hub.utils._validators as v
        _orig = v.validate_repo_id
        v.validate_repo_id = lambda x: None

        self.pipe = StableDiffusionXLPipeline.from_single_file(
            model_path,
            torch_dtype=dtype,
            use_safetensors=True,
        )

        v.validate_repo_id = _orig

        self.pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(
            self.pipe.scheduler.config
        )

        self.pipe.to(device)
        if device == "cuda":
            torch.cuda.empty_cache()
        print(f"  Model loaded on {device.upper()} (Euler Ancestral).")
        # 同一 pipe 实例不支持并发调用，生成时全局串行化
        self._gen_lock = threading.Lock()
        self._total_steps = 0
        self._progress_cb = None
        self._preview_cb = None
        self._preview_every = 1

    def _decode_latents(self, latents):
        """Decode the current latent into a PIL image (step preview)."""
        latents = latents / self.pipe.vae.config.scaling_factor
        with torch.no_grad():
            image = self.pipe.vae.decode(
                latents.to(self.pipe.vae.dtype), return_dict=False
            )[0]
        return self.pipe.image_processor.postprocess(
            image, output_type="pil", do_denormalize=[True]
        )[0]

    def _on_step(self, pipe, step: int, timestep, callback_kwargs):
        step_no = int(step) + 1
        if self._progress_cb:
            self._progress_cb(step_no)
        if (
            self._preview_cb
            and "latents" in callback_kwargs
            and step_no % self._preview_every == 0
        ):
            pil_image = self._decode_latents(callback_kwargs["latents"])
            self._preview_cb(step_no, pil_image)
        return callback_kwargs

    def generate(self, tags: str, output_path: str, negative_prompt: str = None,
                 progress_callback=None, preview_callback=None,
                 preview_every: int = 1, **kwargs):
        steps = kwargs.get("steps", config.STEPS)
        self._total_steps = steps
        self._progress_cb = progress_callback
        self._preview_cb = preview_callback
        self._preview_every = max(1, int(preview_every))

        print(f"  Sampling {steps} steps with Euler Ancestral...")

        with self._gen_lock:
            image = self.pipe(
                prompt=tags,
                negative_prompt=negative_prompt or config.NEGATIVE_PROMPT,
                num_inference_steps=steps,
                guidance_scale=kwargs.get("cfg_scale", config.CFG_SCALE),
                width=kwargs.get("width", config.WIDTH),
                height=kwargs.get("height", config.HEIGHT),
                callback_on_step_end=self._on_step,
            ).images[0]

            if output_path:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                image.save(output_path)

        return image
