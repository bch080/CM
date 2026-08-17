"""入口脚本 —— 输入标签串，生成一张二次元插画"""

from src.pipeline import AnimePipeline


def main():
    pipeline = AnimePipeline()
    pipeline.run(
        "1girl, safe, sailor uniform, cherry blossoms, spring, looking at viewer, smile, outdoors, blue sky, masterpiece, best quality, absurdres"
    )


if __name__ == "__main__":
    main()
