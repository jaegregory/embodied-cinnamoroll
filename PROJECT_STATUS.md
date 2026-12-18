# PROJECT_STATUS — IP 玩偶具身智能（Embodied AI IP Doll）

> 最后更新：2026-12-18｜维护者：Antigravity（准备与 GPT-6.3 / Codex 联合推进）

---

## 1. 当前阶段
- **阶段**：**真实 MakerWorld 情人节限定玉桂狗 `.3mf`（49.5 万面）已拉取、缩放到 200 mm、切分 4 块多色 `.glb`（`body/head/ear_left/ear_right`）并挂载进 `http://127.0.0.1:8788/`（500 Hz MuJoCo 真实闭链驱动 + X-Ray 双推杆透视 + 一键切回程序毛绒）！**
- **最新完成**：
  - R2 骨架 vs 真实玉桂狗轮廓正交拟合对比图 `sim/outputs/cinnamoroll_shell_vs_r2_fit.png`（抓出躯干 X 深度 `96 vs 78 mm`、大耳云朵外展倾角 `30° vs 55–60°`、真实眼位 `|Y|=39.5, Z=143.5` 3 处 R3 精修项）；
  - 2025–2026 爆款商业化 AI 陪伴产品调研 `docs/research/03_commercial_ai_companions_2025_2026.md`（芙崽 Fuzozo / Ropet / Mirumi / SwitchBot KATA Friends / Takway Sweekar / NICOBO / BubblePal）；
  - GPT 下一轮任务单 `handoff/TASK_GPT_R3_SHELL_FIT.md`（R3 外壳贴合精修 + Gate-03 交互审查）。
- **下一步**：
  1. 线下核实飞特卖家精确后缀/图纸后下 **¥390 单轴先验台架**，实测后跑 `firmware/benchtop_servo_test.py`；
  2. 将实测孔距/花键回灌至 R3 可打印版，发嘉立创 3D 打印；
  3. 同步进行 P4 五人无声盲测（可在 MakerWorld/Sketchfab/Tripo3D 选一个高颜值玉桂狗 `.glb/.stl` 放进 `assets/` 绑定到 5-DoF 骨骼用于社媒展示）。

---

## 2. 已完成事项与实测验证
1. **ADR-002 & Gate-02 审查闭环（2026-12-18）**：
   - `handoff/GATE-02_GPT_REVIEW.md` + `docs/adr/ADR-002_gate02_mechanical_and_drive_freeze.md`：采纳**偏置 m0.8 24T/36T 齿轮副保 Ø10 中央过线孔**、**头侧 2-DoF 大耳严格限平滑力矩 ≤0.049 N·m**、**有条件放行 ¥390 单轴台架 + R1 三维验证件 + P4 盲测**（整机采购继续暂缓）。
   - **已落地的 4 项 Gate-02 纠偏与复跑实测（MuJoCo 4.2.0 全绿）**：
     - BOM 修正：`ST-3032-C001` 全长 `32×12×27.5 mm`、`SCS0009` 碳膜电位器/额定 `0.0735 N·m`、电源升级 6V/8A 限流 + `R_path=0.12 Ω`（2.2 A 压降至 **`5.74 V`**，满足 ≤0.5 V 压降）；
     - Case 3 耳部改为 C² 连续 1.1 Hz 反相波 + 平滑下垂：峰值耳轴力矩从 `0.141 N·m` 降至 **`0.0127 N·m`**（< `0.049 N·m` 1.5× 额定限值），颈部横滚耦合仅 `0.029 N·m`，0 碰撞；
     - Case 5 改用 `mj_applyFT` 精确施加于 `z = 180 mm` 顶点：`model_total_mass = 0.746 kg`，理论静倾覆 **`2.12 N`** vs MuJoCo 实测 **`2.13 N`**（0.5% 吻合，彻底消除原 CoM `154 mm` 推力点偏差）；
     - P3 补测 `0.35 m` 精确近场边界目标：右眼 FOV 可见，稳态脸朝向误差 **`1.45°`**。
2. **R1 26 件参数化三维内骨架 STEP 验证包（GPT 产出，已纳管 Git）**：
   - `cad/workspace/gate02_core/`（含 `build.cjs`、`make_parts.py`、`sweep.py`、`README.md` 及 `step/00_NEUTRAL.step` + 26 个独立 STEP 零件，已将 `node_modules`/`com_runtime`/`history`/`*.zip` 排除在 `.gitignore` 外）。
   - 27 个 STEP 全通过 OpenCascade.js 几何回读，中位 0 体积重叠，1,426 姿态叉架最小分离量 `0.842 mm`。
2. **Phase 2 第一优先级几何与静动力学算例**：
   - `sim/phase2_neck_feasibility.py`、`sim/outputs/neck_feasibility_report.json`、`sim/outputs/cinnamoroll_neck_feasibility_map.png`。
   - 发现并解决 V0 死点（`min_lever_arm_ratio: 0.03 → 0.757`）与球头卡死（改为 **Y 轴穿销鱼眼轴承**，`40.86° → 15.8°`）；验证 `+15°` 中性面仰角让 0.35–1.20 m 注视全段落入可行域。
3. **Phase 2 显式闭链 MuJoCo 4.2.0 模型与 P2 五工况验收全通过（实测数据）**：
   - 生成器：`sim/build_mjcf.py`（产出 `cinnamoroll_5dof.xml` / `_worst.xml` / `_freebase.xml`）；验证套件：`sim/run_p2_verification.py`；报告与图：`sim/outputs/p2_verification_report.json`、`sim/outputs/p2_mujoco_verification.png`。
   - **闭链残差**：`dt=2ms` 峰值 **`0.0118 mm`**，`dt=1ms` 峰值 **`0.0031 mm`**（远优于 ≤0.5 mm 判据）；无假头部伺服，稳态跟踪误差 Pitch `0.069°` / Roll `0.164°`。
   - **步长减半收敛**：非冲击峰值力矩变化 **`1.883%`**（优于 ≤5% 判据）。
   - **大耳扫掠间隙（H3 验证）**：最坏低头歪头（`Pitch -15°, Roll +15°, 右耳垂 -18°`）下耳尖离桌 **`41.95 mm`**，**0 桌面碰撞**；但 2.2 Hz 阶跃急振时耳轴瞬态峰值力矩达 `0.141 N·m`，验证了耳朵必须采用平滑 S 曲线/最小急动度轨迹。
   - **包绒温升与母线压降（Case 4）**：持续抬头 +25° 稳态 30 min 后，最坏包绒（`Rth=45 K/W`）壳温约 **`39.48°C`**（<60°C 触摸安全线）；5 轴峰值 2.2 A 下母线估算 `5.45 V`（需后续按低头前倾工况补充最坏保持电流复核）。
   - **自由底座受推测试（Case 5）**：光滑桌面（`μ=0.25`）`1.51 N` 先滑移；硅胶防滑垫（`μ=0.60`）`1.87 N` 微滑、`2.47 N` 倾覆 >3°（与解析估算 `2.04 N` 吻合）。
4. **MuJoCo + Three.js 玉桂狗实时预览与静音生命感逗玩台（Live Studio）**：
   - `sim/live_studio/server.py` + `sim/live_studio/index.html` + Windows 一键启动脚本 `sim/start_live_studio.cmd`。
   - 500 Hz MuJoCo 真实闭链物理驱动 50 Hz WebSocket 推流；内置分层程序化生命感引擎（呼吸、微耳颤、拍手惊吓预备/过冲、注意力习惯化、点击头顶摸头打断、困倦打盹）+ **X-Ray 透视双推杆** + **P4 A/B 错时盲测切换** + 录屏纯净模式。
5. **WSL 原生 MuJoCo 避坑经验**：
   - Windows 本机 SAC 拦截 `mujoco.dll`（实测 4.2.0 与 3.2.7 均被拦）→ **已通过 WSL `Ubuntu-24.04` 原生 Linux 虚拟环境（`~/venvs/cinnamoroll-sim`，Python 3.12 + MuJoCo 4.2.0）完美解决**，直接读写 `/mnt/d/Workspace/01_Projects/玩偶` 并映射 `127.0.0.1:8788` 给 Windows 浏览器。
3. **前期仓库、调研与 CAD 基础设施**：
   - `PROJECT_VISION.md`、`COLLABORATION_PROTOCOL.md`、`docs/research/01_landscape_and_actuators.md`、`02_sota_character_robots_and_oss.md`、`handoff/GATE-01_FOR_GPT.md`、`handoff/GATE-01_GPT_REVIEW.md`。
   - `references_oss/` 已浅克隆 `pollen-robotics/reachy_mini`（含 247 个 3D/MuJoCo LFS 资产）与 `H-Y-H-Y-H/SelfSimRobot`。
   - `XiaoGuai23/cad-operations-skill`（v2.16.0）安装完毕且 `tests/smoke_test.py` 全过；本机 **SOLIDWORKS 2026**（`34.2.1.0002`）与 `win32com.client` 就绪。

---

## 3. 本机踩坑记录（已解决 & 已知约束）
1. **Windows 智能应用控制（SAC）拦截未签名二进制**：
   - `ezdxf` Cython `.pyd` 被 SAC 拦截 → **已解决**：在 `.venv\Lib\site-packages\sitecustomize.py` 默认写入 `EZDXF_DISABLE_C_EXT=1`，纯 Python 模式稳定运行。
   - `.venv\Scripts\cad-skill.exe` 包装器被 SAC 拦截 → **已解决**：统一走已签名的 `.venv\Scripts\python.exe -B -m cad_skill_core.cli` 或 `D:\Workspace\01_Projects\玩偶\cad\cad-skill.cmd`。
   - `cadquery-ocp-novtk` / `build123d` 的 `OCP.pyd` 被 SAC 拦截 → **已知边界**：重型 3D B-Rep / 曲面外观壳体 / 装配干涉直接走本机 **SOLIDWORKS 2026**（含 `win32com.client` COM 自动化）；2D DXF/PDF 与轻量纯 Python 3D 骨架走 `cad-operations-skill`。
2. **Windows 缺少 `⌀` (`U+2300`) 直径符号字形**：
   - 默认 `font-policy.yaml` 在 `engineering` 角色下未列 Windows 自带的 `Segoe UI Symbol` → **已解决**：在 `font-policy.yaml` 的 `engineering` 回退列表追加 `Segoe UI Symbol` 与 `DejaVu Sans`，机械 2D 出图与冒烟测试全通过。

---

## 4. 下一步（待与用户 + GPT-6.3 协作启动）
1. **明确 IP 玩偶具身智能的产品定位与第一代 MVP 边界**：
   - 形态定位（桌面陪伴玩偶 / 可动关节手办 / 挂件机器人？尺寸区间与自由度 DoF？）
   - 交互模态（端侧/云端语音、表情屏幕/眼神舵机、触觉/IMU 反馈、情感记忆与 Agent 性格？）
   - 成本与制造目标（3D 打印开源原型 vs 可量产注塑/硅胶/毛绒内胆方案？）
2. **搭建主仓库骨架**：在 `D:\Workspace\01_Projects\玩偶\` 初始化 Git 仓库与模块划分（如 `docs/`、`cad/`、`hardware/`、`firmware/`、`software/`）。
3. **（按需）接入 SolidWorks MCP / COM 脚本**：若需要 AI 直接驱动本机 SOLIDWORKS 2026 生成 `.SLDPRT` / `.SLDASM`，按 `cad/cad-operations-skill/references/solidworks-mcp.md` 接通 COM/MCP。
