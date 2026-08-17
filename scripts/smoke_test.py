# -*- coding: utf-8 -*-
"""Smoke test: FastAPI 全链路（标签库 → 匹配 → 生成 → SSE），使用假生成器，不加载真实模型。

Run with the `test` conda environment:
    python scripts/smoke_test.py
"""
import os
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 用假生成器替换 src.generator，避免 diffusers 依赖
class FakeGenerator:
    def __init__(self, *args, **kwargs):
        pass

    def generate(self, tags, output_path, **kwargs):
        from PIL import Image
        img = Image.new("RGB", (64, 64), (180, 120, 220))
        steps = int(kwargs.get("steps", 4))
        cb = kwargs.get("progress_callback")
        pc = kwargs.get("preview_callback")
        for i in range(1, steps + 1):
            if cb:
                cb(i)
            if pc:
                pc(i, img)
        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path)
        return img


fake_module = types.ModuleType("src.generator")
fake_module.ImageGenerator = FakeGenerator
sys.modules["src.generator"] = fake_module

from fastapi.testclient import TestClient
import app as server_app

# 使用临时数据库，避免污染真实历史记录
import tempfile
server_app.DB_PATH = os.path.join(tempfile.mkdtemp(), "smoke_test.db")


def main():
    with TestClient(server_app.app) as client:
        dims = client.get("/tag-library").json()
        total = sum(d["tag_count"] for d in dims)
        print(f"[1/4] /tag-library: {len(dims)} 个维度, {total} 个标签")
        assert len(dims) == 13 and total >= 1500, (len(dims), total)

        res = client.post("/match", json={"dimension": "clothing", "text": "米色贝雷帽黑色过膝袜"})
        data = res.json()
        print(f"[2/4] /match: {[t['en'] for t in data['matched']]} unmatched={data['unmatched']!r}")
        assert data["matched"][0]["en"] == "beige beret"
        assert data["matched"][1]["en"] == "black thighhighs"
        assert not data["unmatched"]

        res = client.post("/match", json={"dimension": "clothing", "text": "白色过膝袜"})
        data = res.json()
        assert data["matched"][0]["en"] == "white thighhighs", data
        assert not data["unmatched"]

        res = client.get("/suggest?dimension=character&q=m")
        items = res.json()["items"]
        print(f"[2/4] /suggest: {len(items)} 条")
        assert len(items) >= 10 and items[0]["en"] == "m4a1", items[:3]

        gen = client.post("/generate", json={
            "dimensions": {
                "subject": "一个女孩",
                "character": "蕾米莉亚",
                "series": "东方project",
                "rating": "safe",
                "clothing": "白色帽子，米色贝雷帽，全裸",
                "expression": "微笑",
            }
        })
        body = gen.json()
        mid, cid = body["message_id"], body["conversation_id"]
        print(f"[3/4] /generate: message_id={mid} conversation_id={cid}")

        events = []
        with client.stream("GET", f"/stream/{mid}") as r:
            for line in r.iter_lines():
                if line.startswith("data: "):
                    events.append(line[6:])
        statuses = [json.loads(e)["status"] for e in events]
        tags_evt = json.loads(events[1])
        assert tags_evt["rating"]["warning"], f"评级冲突未触发: {tags_evt}"
        assert "nude" in tags_evt["tags"]
        print(f"[4/4] /stream: {statuses}")
        assert statuses[:3] == ["matching", "tags", "generating"], statuses
        assert statuses[-1] == "done", statuses
        assert statuses.count("preview") == 28, statuses
        assert statuses.count("progress") == 28, statuses
        done = json.loads(events[-1])
        assert "image_base64" in done and done["tags"].startswith("1girl, remilia scarlet")
        path = done.get("path")
        assert path and Path(path).exists(), f"图片未落盘: {path!r}"
        print(f"[5/4] 图片已保存: {path}")
        Path(path).unlink()  # 清理测试产物
        print("[OK] 全链路验证通过")


if __name__ == "__main__":
    import json
    main()
