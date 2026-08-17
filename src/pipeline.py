"""标签串 → 二次元插画 完整流水线（不再调用翻译模型）"""

from src.generator import ImageGenerator
from src import config
import os
from datetime import datetime


class AnimePipeline:

    def __init__(self):
        print("=" * 50)
        print(" Anime Pipeline - 标签串 → 二次元插画")
        print("=" * 50)

        print("\n[1/1] 加载图片生成器 (Animagine XL 4.0)...")
        self.generator = ImageGenerator(config.ANIMAGINE_MODEL)

        print("\n" + "=" * 50)
        print(" 就绪！输入 Danbooru 标签串即可生成二次元插画")
        print("=" * 50 + "\n")

    def run(self, tags: str):
        tags = (tags or "").strip()
        if not tags:
            raise ValueError("标签串不能为空")

        print(f"[标签] {tags}")
        print()

        print("[生成] 正在画图，请耐心等待...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"anime_{timestamp}.png"
        output_path = os.path.join(config.OUTPUT_DIR, filename)

        self.generator.generate(
            tags,
            output_path,
            steps=config.STEPS,
            cfg_scale=config.CFG_SCALE,
            width=config.WIDTH,
            height=config.HEIGHT,
        )

        print(f"\n[完成] 图片已保存: {output_path}")
        return output_path
