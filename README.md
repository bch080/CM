# CM · 基于 Animagine XL 4.0 二次元特化图片生成模型的中英文标签自动转换器

本项目是一个**图片生成模型输入标签转换器**：输入中文或英文的自然描述（角色、服饰、场景、评级、姿势、画风等），系统自动分词并匹配为 13 个维度的英文 Danbooru 风格标签，按固定顺序拼接后交由开源的 **Animagine XL 4.0**（基于 Stable Diffusion XL 架构，cagliostrolab 发布，ModelScope 仓库 `cagliostrolab/animagine-xl-4.0`）生成图片；绘制过程中每步实时预览（SSE 推送），成图保存到 `output/`。

为解决中文场景下用户的输入问题，我们围绕它做了这些工作：

- **自建中→英标签词典**：2376 个标签、13 个维度，覆盖 426 个角色、66 部作品、591 个服饰词条、371 个场景词条等，支持中文 / 英文 / 别名输入；不调用任何 LLM，纯本地匹配，模型就绪后完全离线可用；
- **四级评级体系**：safe / sensitive / nsfw / explicit 与内容词自动联动，前端选项卡点选，评级过低时自动提示；
- **服装修饰词智能组合**：颜色 / 长度 / 贴合 / 腰位 / 材质五类修饰自动合并，如「白色过膝袜」→ `white thighhighs`；
- **角色作品自动联动 + 自定义标签**：输入词库中的角色自动补上所属作品；角色 / 作品既支持词表快捷选择，也支持手动输入自定义标签；
- **完整 Web 界面**：13 个维度输入框、实时候选联想、SSE 分步预览、对话历史管理；
- **开箱即用**：GPU / CPU 自动检测，模型缺失时自动从 ModelScope 下载（约 6.5 GB，支持断点续传）。

## 目录结构

```
CM/
├── app.py                  # FastAPI 后端（SSE 流式进度 + 对话历史）
├── main.py                 # 命令行入口：输入标签串直接出图
├── requirements.txt
├── imagine-xl-4.0/         # Animagine XL 4.0 模型（首次运行自动下载）
├── output/                 # 生成的图片
├── src/
│   ├── config.py           # 模型路径、采样参数、负面提示词
│   ├── generator.py        # diffusers 出图封装（自动 GPU/CPU 检测）
│   ├── model_download.py   # 模型检测与 ModelScope 自动下载
│   ├── pipeline.py         # 标签串 → 图片流水线
│   ├── tag_dictionary.py   # 中→英标签词典（按维度分区，唯一的词条来源）
│   ├── tag_library.json    # 构建产物：13 维度 2376 标签
│   └── tag_matcher.py      # 词典最长匹配（中/英、无标点、任意顺序）
├── static/                 # 前端（13 个维度输入框 + 实时匹配预览）
└── scripts/
    ├── build_tag_library.py  # 从词典+系列/角色种子重建 tag_library.json
    ├── series_seed.json      # 66 个作品系列（中英对照）
    ├── characters_seed.json  # 426 个角色（中英对照+别名）
    └── smoke_test.py         # 冒烟测试（假生成器，无需 GPU）
```

## 词典覆盖

标签库共 **2376 个标签**，覆盖 13 个维度，重点维度词条数如下：

- 角色：426（中文名 / 英文名 / 别名）
- 所属作品：66
- 服装与饰品：591
- 背景与场景：371
- 外貌：223
- 姿势与动作：246
- 光照与氛围：132
- 表情：72 · 构图与视角：35 · 画风与画质：94 · 气质与性格：92
- 主体：24 · 分级：4

> 说明：由于不清楚元模型训练数据与标签设计的具体细节，本项目词典与模型实际标签并非 100% 完全匹配；已依据社区常见标签与公开信息力求全面，差异通常只影响个别措辞或极冷门词条。

## 运行

```powershell
# 安装依赖后
python app.py        # 打开 http://127.0.0.1:7860
```

首次运行：如果 `imagine-xl-4.0/` 里没有模型，程序会自动从 ModelScope 下载（约 6.5 GB），下载进度实时显示在终端；中途中断可重跑断点续传。模型就绪后即完全离线运行。

设备自动检测：有 NVIDIA GPU 自动用 CUDA + FP16 加速；Apple 芯片走 MPS；都没有则自动退回 CPU（FP32）。

## 评级与内容等级

四级评级与内容词自动联动：词典中的敏感词带有最低内容等级，匹配后若用户选择的评级偏低（例如 `safe` + 全裸），界面会给出评级提示，建议改为对应等级。

前端评级为选项卡点选（全年龄 / 敏感 / NSFW / 露骨），无需手动输入单词；选中后系统按对应等级参与匹配与评级冲突提示。

- `safe`：零擦边
- `sensitive`：禁全裸与性行为（内衣、浴巾、低胸等会触发提示）
- `nsfw`：可有性行为，禁一切暴力元素（裸体、性行为、性玩具等触发提示）
- `explicit`：可有性行为与暴力元素（血、伤、尸体、性器官、鞭具等触发提示）

内容等级定义在 `scripts/build_tag_library.py` 的 `CONTENT_LEVELS`，新增敏感词后重新构建标签库即可生效。
## 服装修饰词组合

服装词条带有类别（top / bottom / legs / head / full / accessory），修饰词按 5 类（颜色 / 长度 / 贴合 / 腰位 / 材质）组合：

- 词典标准词条永远优先：`白衬衫` → white shirt、`黑丝袜` → black pantyhose
- 符合类别适用范围才合并：`白色长裙` → white long skirt、`宽松卫衣` → loose hoodie
- 豁免名单保住标准专用词：`宽松和服` → loose + kimono、`紧身婚纱` → tight + wedding dress
- 裸体类（nude / topless 等）完全不参与组合
- 颜色与材质适用于所有类别，长度适用于上装/下装/袜鞋/全身，贴合适用于上装/下装/全身，腰位适用于下装/全身

## 扩展标签库

1. 在 `src/tag_dictionary.py` 对应分区（如「发色 / Hair color」）下添加词条；
2. 新增系列：`scripts/series_seed.json`；新增角色：`scripts/characters_seed.json`；
   作者示例专用词条在 `scripts/build_tag_library.py` 顶部的 `MANUAL_TAGS`；
3. 重新构建：

```powershell
python scripts/build_tag_library.py
```

4. （可选）运行冒烟测试做基础校验：

```powershell
python scripts/smoke_test.py
```
