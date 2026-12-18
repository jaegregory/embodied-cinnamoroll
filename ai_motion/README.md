# Track A: 2D Animation → VLM Semantic Rhythm → 5-DoF Physical Motion

跳过容易崩溃的 2D 卡通 → 3D 骨骼几何重建，借鉴 [RoboMirror](https://arxiv.org/abs/2512.23649)、[SeeDo](https://arxiv.org/abs/2410.08792) 与 [Apple ELEGNT](https://arxiv.org/abs/2501.12493) 的「先理解节奏语义，再物理约束执行」范式：

```text
2D 玉桂狗动画 (.mp4 / .gif / 关键帧)
        │  sample_keyframes_to_b64()
        ▼
流式 / 多模态 VLM (Gemini / OpenAI)
        │  提取结构化 JSON 节拍（情绪、预期停顿、头部姿态、耳朵滞后相位、扑腾频率）
        ▼
R6 物理安全编译器 (ai_motion/schema.py)
        │  强制裁切至 R6 冻结限位（Yaw ±25°、耳速 ≤ 2.8 rad/s）+ C² 平滑轨迹
        ▼
Live Studio (127.0.0.1:8788) & MuJoCo 4.2 闭环实时演绎
```

## 快速用法

1. **生成/校验内置 5 套经典玉桂狗 2D 动画节拍库（无需 API Key）**：
   ```bash
   python ai_motion/vlm_video_extractor.py --build-curated
   ```
2. **从任意 2D 玉桂狗动画片段抽取新动作并自动接入网页**：
   ```bash
   GEMINI_API_KEY="你的key" python ai_motion/vlm_video_extractor.py \
       --input my_cinnamoroll_clip.mp4 --id happy_spin --label "✨ 转圈开心" --provider gemini
   ```
   （同样支持 `--provider openai`，读取 `OPENAI_API_KEY` 与可选 `OPENAI_BASE_URL`。）
