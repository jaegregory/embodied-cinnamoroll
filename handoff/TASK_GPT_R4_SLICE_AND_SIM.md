# TASK-GPT-R4-VERIFY｜任务 B：R4 骨架 vs 新版无爱心 200 mm 外壳真实 3D 防穿模切片 + MuJoCo ±25° 复测

> **协作分工（严守文件边界）**：
> - 本任务由 **GPT** 独立执行。
> - **不要修改** `gate02_core/`、`gate02_r2/`、`gate02_r3/`、`gate02_r4/` 原始文件、`sim/live_studio/index.html`、`firmware/`。
> - 新建验证脚本放到 `sim/verify_r4_vs_shell/`，评审结论写入 `handoff/GATE-05_GPT_R4_SLICE_REPORT.md`。

---

## 背景更新（关键变化！）
用户已正式放弃旧版带爱心的 Valentine 3MF，换用了**新版干净无爱心、无底座的坐姿玉桂狗 STL**（MakerWorld `1626513`，已归一化至 `200.0 mm` 高、`+X` 朝脸、`+Y` 朝左、`+Z` 朝上、躯干 `Y` 居中，水密网格 `315,052` 面）：
- **外壳真源路径**：`assets/cinnamoroll_clean_200mm.stl`
- **初步截面发现（重大利好）**：
  - 躯干深度比旧版宽敞得多：`Z = 10..70 mm` 处深度达 **`106–129 mm`**（旧版仅 78 mm），宽度 **`97–120 mm`**；
  - 脖子收窄高度约在 **`Z = 78–82 mm`**（比旧版 `106 mm` 略低，请重点核查 R4 `Z = 102 mm` 躯干顶板与领口是否需要下移或把外壳适当放大至 `220–240 mm`）；
  - 双眼位置（微歪头雕塑）：右眼 `(-43.5, 136.5)`，左眼 `(+50.5, 128.5)`（`ZUP, mm`）。

---

## 本次必须完成的 3 项验证与交付

### 1. 真实 3D 2 mm 水平分层防穿模检查（R4 ZUP vs `cinnamoroll_clean_200mm.stl`）
- **输入**：`cad/workspace/gate02_r4/step/00_FULL_R4_ZUP.step` + `assets/cinnamoroll_clean_200mm.stl`
- **要求**：
  - 可直接复用 WSL `Ubuntu-24.04` 环境 `~/venvs/cinnamoroll-sim/bin/python`（已装 `trimesh`, `scipy`, `matplotlib`, `mujoco 4.2.0`）以及 Node 24 / OpenCascade.js WASM（从 R4 STEP 导出 STL）。
  - 按 **2 mm 步长**从 `Z = 0` 到 `200 mm` 切片，计算 R4 所有关键零件（尤其后背外鼓 3 mm 区 `Z = 54..96 mm`、底板、耳骨、头壳）到外壳内表面的**精确有符号距离（SDF / 最小余量）**。
  - **额外对比**：分别评估 `200 mm` 原高 vs `225 mm` 放大版下，脖子高度（`Z = 78..82` vs R4 `Z = 102`）与最大可用偏航角（既然新躯干深 115 mm，**是否能直接放开到 ±35°–40° 且不用后背外鼓？**）。
  - 输出清晰叠加切片图：`sim/verify_r4_vs_shell/r4_vs_clean_shell_slices.png` + 逐层最小余量 JSON。

### 2. MuJoCo 4.2.0 ±25° 偏航 + 58° 外展双耳动力学复测
- 基于 `sim/models/cinnamoroll_r2_mesh.xml`（或 `sim/build_mjcf.py`），**不要覆盖原文件**，在 `sim/verify_r4_vs_shell/` 生成 R4 对应 MJCF 并跑 P2 关键动力学复测：
  - 偏航限幅 **`±25°`**（同时测试 `±19.9°` 肩麦最小 0.61 mm 临界点附近响应）；
  - 双耳 **`58°` 外展、单耳 `5.18 g`（含额外 5 g 毛绒蒙皮余量，即 10 g 整耳保守值）** 的静态保持力矩与平滑 C² 摆动峰值力矩，核对是否超过 SCS0009 额定 `0.0735 N·m`；
  - 颈部 2-RUS 闭链残差（要求 `≤ 0.5 mm`）与头顶侧推抗倾覆力。

### 3. 交付物
- 评审报告：`handoff/GATE-05_GPT_R4_SLICE_REPORT.md`（必须给出明确结论：**R4 能否直接塞进新版 200 mm 外壳？若脖子高度撞壳，给出精确下移毫米数或推荐外壳高度，作为下一版 R5 的唯一输入；同时说明新躯干下是否能恢复 ±35°–40° 偏航**）。
- 验证代码、切片图与 JSON：`sim/verify_r4_vs_shell/`。
