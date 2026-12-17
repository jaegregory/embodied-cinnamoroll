# PROJECT_STATUS — IP 玩偶具身智能（Embodied AI IP Doll）

> 最后更新：2026-12-18｜维护者：Antigravity（准备与 GPT-6.3 / Codex 联合推进）

---

## 1. 当前阶段
- **阶段**：**Phase 2 已启动**（Gate 1 已有条件放行；用户拍板 **玉桂狗 Cinnamoroll** 为 V1 目标 IP；**Phase 2 首要算例《2-RUS 并联颈部可行域/死点/力矩/近距离注视叠加校核》已完成并产出 V0 失败 → V1 优化闭环**）。
- **下一步重点**：建立显式闭链 **MuJoCo MJCF 玉桂狗数字样机**（含双耳扫掠 + 受推倾覆 + 热电估算）与 **Three.js 实时预览**。

---

## 2. 已完成事项与实测验证
1. **ADR-001 架构冻结（Phase 2 数字验证基线）**：
   - `docs/adr/ADR-001_cinnamoroll_v1_architecture.md`：固化 Gate 1 审查结论 + 玉桂狗 200 mm 坐姿五轴拓扑（下层独立 Yaw 轴承 + 上层中央十字铰 2-RUS 双推杆 Pitch/Roll + 头部两侧 2-DoF 轻量化大耳朵；随头单眼蓝瞳相机 + 固定躯干三麦 + 头顶/背部触摸）。
2. **Phase 2 第一优先级工程算例完成（实测代码与诊断图）**：
   - 脚本：`sim/phase2_neck_feasibility.py`；报告：`sim/outputs/neck_feasibility_report.json`；叠加诊断图：`sim/outputs/cinnamoroll_neck_feasibility_map.png`。
   - **关键物理发现（直接复现并解决了 Gate-01 预警的两个致命机构坑）**：
     - 初版几何（`a=22, b=22, r_horn=14, L=36 mm`）在组合极值 `(Pitch +30°, Roll ±15°)` 处发生**死点锁死**（`min_lever_arm_ratio = 0.03`）且竖直安装球头摆角达 **`40.86°`** 必然卡死；
     - 优化至 **V1 参数（`a=18, b=18, r_horn=20, L=44 mm` + 鱼眼轴承改 Y 轴穿销安装使俯仰自由旋转）** 后：目标箱体 `Pitch [-15°,+30°] × Roll [±15°]` **100% 可达**，最小力臂比提升至 **`0.757`**，最大鱼眼侧摆降至 **`15.8°`**（< 20° 限值）；最坏工况（0.30 kg 含双耳与皮套 + 0.025 N·m 领口毛绒阻力 + 动态加速）单杆峰值力 `5.37 N`、单舵机峰值力矩 `0.096 N·m`（×1.5 余量 = `0.144 N·m`，保持力矩 `0.048 N·m`）。
     - 近距离注视验证：无中性仰角时 0.35 m 看人需抬头 `44.6°`（超限 `30°`）；加 **+15° 中性面仰角**后 0.35–1.20 m 所需颈部俯仰降至 **`29.6°–1.0°`**，全段落在可行域内。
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
