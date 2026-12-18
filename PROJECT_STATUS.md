# Embodied AI Companion — Cinnamoroll 5-DoF 项目实时进度台账

> **最后更新**：2026-12-19 03:07 (UTC+8)
> **GitHub 公开仓库**：https://github.com/jaegregory/embodied-cinnamoroll （分支 `main`）
> **工作区根目录**：`D:\Workspace\01_Projects\玩偶`
> **本文件为跨会话 / 跨 Agent 接力唯一进度真源（不掺水、不夸大，严格区分仿真与实机边界）。**

---

## 1. 一句话现状（真实水位）
- **数字骨架 V1（R6）已正式封板**，但**尚未采购任何硬件、尚未 3D 打印实物、尚未在真机上跑过控制或 RL**。
- **软件仿真与原型**：MuJoCo 4.2.0 闭链物理仿真、2D→5DoF 节拍编译器（Track A）、毛绒阻力残差 RL（Track B，纯仿真假设参数）、以及 Codex 刚写完但未提交的「R6 统一模型 + 实体 AI 管家（`butler.py`/`butler.js`）」均已落盘。
- **客观求职定位**：仅凭当前电脑仿真或“装出一台 5 轴有线版但不做真机训练/实验改进”，**不够投具身算法/RL 实习**，投机电/系统岗仅刚过及格线；真正建立竞争力必须补齐**真机装配 + 实测对比数据 + 自己讲得透的工程/算法闭环**。

---

## 2. 已完成与未完成分层实盘清单

| 层次 | 真实状态 | 关键文件 / 数据 | 明确边界（尚未完成） |
|---|---|---|---|
| **① 外观参考壳** | ✅ 已替换为无爱心干净坐姿玉桂狗 | `assets/cinnamoroll_clean_200mm.stl`（MakerWorld `1626513`，315k 面水密）与 `assets/cinnamoroll_parts/full_cinnamoroll.glb`（88k 面无缝 4 骨骼蒙皮） | 仅作开发参考与网页皮肤；量产/实机皮套改用淘宝 22–25 cm 毛绒公仔或定制布料版型 |
| **② 内部机械骨架** | ✅ **R6 正式冻结**（不再开新 Gate） | `cad/workspace/gate02_r6/00_FULL_R6_YUP.step` / `ZUP.step`、`handoff/V1_CAD_FREEZE.md`、`cad/workspace/gate02_r6/R6_neck_single_ear.zip`（12 刚性件 + 1 TPU 耳骨，水密 STL） | 225 mm 严格左右对称，5 轴（颈 3 + 双耳 2，预留静态眼模块化前脸给 V1.5 机械眨眼），±25° 偏航，钨合金配重 196.27 g，整机估 701 g，电池间隙 1.35 mm，肩麦 1.546 mm，全表面包覆余量 ≥3.01 mm，48/48 STEP、946 对 0 干涉。**舵机到货前仍需实物复核 3 项尺寸（机壳/花键/出线包络）** |
| **③ 硬件 BOM & 接线** | ✅ 选型已定，🟡 未采购、未画 PCB | `docs/bom/v1_bom_draft.md`（整机约 ¥2,235）、`hardware/cinnamoroll_wiring_diagram.png` | 核心执行器：`STS3032`×3 + `SCS0009`×2。**用户明确要求 0 锡焊拼积木路线**（飞特 3-Pin 插头 + `FE-URT-1` / 微雪 ESP32-S3 驱动板 + DC 圆口电源 + 螺母槽/自攻螺丝，不用热熔螺母）。0 锡焊有线桌面版：3 舵机最小试装约 ¥400，完整 5 轴约 ¥600；头号易损件为 `SCS0009`、M2 鱼眼球头、3-Pin 细线 |
| **④ R6 动力学仿真** | ✅ MuJoCo 4.2.0 复测通过 | `sim/verify_r6_final/r6_final.xml`、`results.json`、`comparison.png` | 196 g 配重下重心 62.3 mm、最弱方向失稳力 1.053 N（较 103 g 提升 16.4%）、闭链残差 ≤0.00823 mm、耳轴峰值力矩 < 额定 8%、快速转向瞬时误差 7.16° |
| **⑤ Track A：2D 动画→5DoF 节拍** | ✅ 框架与 5 套预设跑通 | `ai_motion/schema.py`、`ai_motion/vlm_video_extractor.py`、`ai_motion/primitives_library.json` | R6 硬限位编译器（Yaw ±25°、耳速 ≤2.8 rad/s）已验证；**尚未喂入真实 2D 动画 MP4/GIF 用真实 VLM API 现场抽取** |
| **⑥ Track B：5 轴残差 RL** | ✅ 纯仿真训练跑通（73.9s / 7,200 回合） | `rl/plush_env.py`、`rl/train_residual_plush_rl.py`、`rl/checkpoints/r6_plush_residual_mlp.npz`、`rl/outputs/residual_rl_training_and_eval.png` | 基于 `r6_final.xml` 注入假设的非线性毛绒阻尼 + ±1.3°–2.3° 死区 + 20 ms 延迟：10 组未见域随机化测试 RMSE 从 `5.065° → 2.390°`（-52.8%），峰值 `19.984° → 14.875°`。**局限：毛绒阻力为数学假设，尚未做真机实测与 Sim-to-Real 迁移** |
| **⑦ Live Studio + 实体 AI 管家** | 🟡 **Codex 刚改完、未提交未重启 8788** | **未提交修改**：`sim/live_studio/butler.py`、`butler.js`、`test_studio.py`、`server.py`、`index.html`、`README.md`、`.gitignore` | Codex（GPT-6.3 Astra）在 02:50 额度耗尽前已写完 R6 `r6_final.xml` 切换 + 本地/云端 AI 管家（待办/提醒/记忆/动作联动）并在临时端口 39701 跑通 4 组自动化测试（闭链残差 0.141 mm），最后卡在“旧版后端兼容性”断掉。**新对话启动后需先检查 `git diff`、跑 `test_studio.py`、重启 `127.0.0.1:8788` 并提交** |
| **⑧ 嵌入式固件 & 实机感知** | ❌ 未开始 | 仅有电脑端测试脚本 `firmware/benchtop_servo_test.py` | 桌面有线版可先用笔记本摄像头（人脸跟踪）+ 电脑麦 + **STS3032 电流/位置残差检测拍头**（0 额外传感器）；无线版后期再上 ESP32-S3 固件 + 机内微镜头 + 3 麦 |

---

## 3. 运行环境速查（避免重复排错）
- **Windows SAC（Smart App Control）**：原生 Windows 会拦截未签名 `.pyd/.dll/.exe`（如 `mujoco.dll`、`OCP.pyd`、`cad-skill.exe`）。
- **已验证无阻路径**：
  - **WSL2 `Ubuntu-24.04`**：`/home/czj/venvs/cinnamoroll-sim/bin/python`（Python 3.12，20 核 CPU + `RTX 3060 Laptop 6GB`，已装 `mujoco 4.2.0`、`rerun-sdk 0.47.0`、`trimesh`、`fast-simplification`、`fastapi`、`uvicorn`、`scipy`、`matplotlib`）。
  - **Node 24 + OpenCascade.js WASM**：`cad/workspace/gate02_core/node_modules/`（GPT 生成/回读 STEP 专用）。
  - **SOLIDWORKS 2026**：`C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\SLDWORKS.exe` + `pywin32` COM。
- **后台进程提示**：旧会话关闭后若需启动网页预览，在 WSL 运行 `cd /mnt/d/Workspace/01_Projects/玩偶/sim/live_studio && ~/venvs/cinnamoroll-sim/bin/python server.py`（端口 `8788`）。

---

## 4. 已拍板的硬约束与用户偏好（新会话严格遵守）
1. **沟通风格铁律**：**严禁夸大吹捧词（如“炸裂”“王炸”“降维打击”）和鼓励废话**；**严禁主动提期末考、刷均分、申德国**；只给冷峻、客观、真实的工程水位判断。
2. **链接铁律**：提到任何 GitHub 仓库、论文、官网，**必须直接写成可点击 Markdown 链接**，禁止只写反引号名称。
3. **产品与技术边界**：
   - 不使用 `xiaozhi-esp32`；走端云结合「活人感 + 服务感」实体 AI 管家载体（分速度反射层 + 思考过渡动作 + 边说边动 + 长期记忆/自进化）。
   - 不强行把热管理当创新点（只保留防堵转安全底线）。
   - 硬件优先 **0 锡焊拼积木路线**。
   - **GPT（Codex）用中档（Medium）即可**，无需开 Ultra。

---

## 5. 新对话最直接的可选下一步
1. **收尾 Codex 未提交的 R6 + 实体管家代码**：审查 `sim/live_studio/` 改动 → 跑 `test_studio.py` → 重启 `127.0.0.1:8788` 实测 → 整理提交到 GitHub（顺手把 `cad/workspace/gate02_r2/step/*.SLD*` 加进 `.gitignore`）。
2. **整理 0 锡焊最小采购清单**（`docs/bom/MINIMAL_SHOPPING_LIST.md`）：区分 3 舵机试装（~¥400）与完整 5 轴有线版（~¥600），标清易损件与嘉立创打印参数。
3. **选定 1 个核心学习/实验主攻点**：按用户节奏带学分层架构（大脑/中脑/小脑）、跑真实 2D 视频 VLM 抽取，或等实机到货后做真机 Sim-to-Real 对比实验。
