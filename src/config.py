"""Project config"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Model paths
ANIMAGINE_MODEL = os.path.join(ROOT, "imagine-xl-4.0")


# Output directory
OUTPUT_DIR = os.path.join(ROOT, "output")

# Animagine XL 4.0 recommended settings
STEPS = 28
CFG_SCALE = 5.0
SAMPLER = "euler_ancestral"
WIDTH = 1024
HEIGHT = 1024

NEGATIVE_PROMPT = (
    "lowres, bad anatomy, bad hands, text, error, missing finger, "
    "extra digits, fewer digits, cropped, worst quality, low quality, "
    "low score, bad score, average score, signature, watermark, username, blurry"
)
