# TASK-GPT-R3｜按真实 MakerWorld 玉桂狗外壳精修 R3 骨架 + Gate-03 审查

> **给 GPT 的指令**：请只读以下 4 个文件（**不要扫描全仓，节省 Plus 额度**）：
> 1. `D:\Workspace\01_Projects\玩偶\cad\workspace\gate02_r2\README.md`
> 2. `D:\Workspace\01_Projects\玩偶\cad\workspace\cinnamoroll_sw_equations.txt`
> 3. `D:\Workspace\01_Projects\玩偶\sim\outputs\cinnamoroll_shell_vs_r2_fit.png`（直接看叠加图！）
> 4. 本文件 `D:\Workspace\01_Projects\玩偶\handoff\TASK_GPT_R3_SHELL_FIT.md`

---

## 背景：Antigravity 已拉取并切分真实 MakerWorld 玉桂狗 `.3mf`（`1740773`）
- 已将 49.5 万面高精度雕塑统一缩放到 **200 mm 总高**（`+X` 朝脸、`+Y` 朝左、`+Z` 朝上），并与你做的 **R2 44 件骨架**做了精确正交叠加（见 `sim/outputs/cinnamoroll_shell_vs_r2_fit.png`），同时切分了 `body/head/ear_left/ear_right.glb` 挂进了 `http://127.0.0.1:8788/`。
- **叠加实测暴露出 3 处 R2 骨架与真实外壳的贴合偏差**：
  1. **躯干前后深度偏厚**：真实 200 mm 玉桂狗腰身在 `Z=30..90` 处 `X ∈ [-38, +40]`（约 **78 mm** 深），而 R2 躯干内壳为 `±48 mm`（**96 mm**，前后各超约 9 mm）；左右宽度 `Y ∈ [-52, +52]`（104 mm）则刚好包住。
  2. **大耳骨架倾角与长度需匹配云朵耳**：真实玉桂狗双耳是**近水平外展的云朵桨叶**（`Z = 100..178 mm`，`|Y| = 60..143 mm`，耳尖离桌高达 **100 mm**！），而不是 R2 里 `30°` 陡峭下垂到 `Z = 64 mm` 的直板。
  3. **眼睛/心形坐标与底座圆盘**：真实雕塑双眼中心在 `|Y| ≈ 39.5 mm, Z ≈ 143.5 mm`（R2 此前用 `Y=24, Z=155`）；底部自带 `Ø195 × 15.5 mm` 圆盘底座（可考虑作为可拆卸配重底座或裁掉）。

---

## 请 GPT 完成的 2 件事（单轮高杠杆产出）
1. **拍板方案选型（写进 `handoff/GATE-03_GPT_REVIEW.md`）**：
   - 针对躯干深度 `96 mm vs 78 mm`，你是建议 **方案 A：把整机外壳等比放大到 225–230 mm（+12–15%，R2 内部骨架零改动，余量充裕）**，还是 **方案 B：坚持 200 mm 并把 R2 躯干 X 向收窄至 70 mm（需重排电池/PCB 竖放）**？请给出明确裁决与理由。
   - 同步审查新竞品调研（`docs/research/03_commercial_ai_companions_2025_2026.md` 核心发现：Ropet 把 37–39°C 电机/芯片微热当“真宠体温”、Mirumi 零语音靠“害羞转头躲开”、Fuzozo 靠“毛毛语+互动日记”），指出 V1 交互最该砍掉什么、最该强化什么。
2. **输出 R3 增量骨架（`cad/workspace/gate02_r3/`）**：
   - 按你裁决的尺寸方案，在全新目录 `cad/workspace/gate02_r3/` 更新：① **23/24 TPU 镂空大耳骨**（改为 `~55–60°` 外展云朵耳廓，贴合 `|Y|=60..140, Z=105..175`，单耳仍 ≤ 6 g）；② **13/14 前头骨右眼摄像头开孔**（对齐真实雕塑右眼位置并保持 +15° 仰角）；③ 导出 `00_FULL_R3_YUP.step` 与 `00_FULL_R3_ZUP.step`（复用 `gate02_core/node_modules`，不要修改 `sim/`、`firmware/`、`gate02_core/` 或 `gate02_r2/`）。
