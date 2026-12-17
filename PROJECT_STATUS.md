# PROJECT_STATUS — IP 玩偶具身智能（Embodied AI IP Doll）

> 最后更新：2026-12-18｜维护者：Antigravity（准备与 GPT-6.3 / Codex 联合推进）

---

## 1. 当前阶段
- **阶段**：Phase 1 调研与 Gate 1 评审包已就绪（**待 GPT Plus 完成 GATE-01 审查后进入 Phase 2 机械建模与 MuJoCo 数字样机**）。
- **目标方向**：围绕 **IP 玩偶具身智能** 共同打磨产品设想、硬件机电架构、软件/Agent 仓库与可制造结构件（详见 `PROJECT_VISION.md`）。

---

## 2. 已完成事项与实测验证
1. **仓库与跨模型协作体系建立**：
   - `PROJECT_VISION.md`：固化产品愿景、摄影工作室核心场景与 10 大研发板块（不预设电机/DoF/仿真栈）。
   - `COLLABORATION_PROTOCOL.md`：建立面向 **GPT Plus 有限额度**的 **85/15 门禁式异步协作协议**（5 大核心门禁 + `handoff/` 单轮高密度评审机制）。
   - 仓库骨架初始化：`git init` 完成，建立 `docs/research/`、`docs/adr/`、`docs/bom/`、`handoff/`、`sim/`、`hardware/`、`firmware/`、`software/`、`README.md`、`.gitignore`。
2. **Phase 1 全球技术、头部角色机器人与开源参考库调研完成**：
   - `docs/research/01_landscape_and_actuators.md`：覆盖 Reachy Mini、Moflin、LOVOT、Eilik/EMO、Disney Research、Feetech STS3032/SCS0009、Dynamixel XL330、无刷/步进/绳驱对比与本机仿真约束。
   - `docs/research/02_sota_character_robots_and_oss.md`：补全 **Disney × NVIDIA Olaf (`arXiv:2512.16705`) & `newton-physics/newton`**、**首形科技（AheadForm）/ 胡宇航（Emo & `SelfSimRobot`）**、**Sphero 闪电麦昆**、**乐森变形金刚**拆解，以及首形实习作品集 + 社媒共建差异化卖点。
   - 本地已浅克隆开源研究仓库至 `references_oss/`（已 `.gitignore`）：`pollen-robotics/reachy_mini`、`H-Y-H-Y-H/SelfSimRobot`。
   - 产出修订版单轮门禁评审包：`handoff/GATE-01_FOR_GPT.md`（去除单一摄影工作室绑定，纳入仿真/CAD/机电/算法先行与首形作品集视角）。
3. **CAD 技能与本机 SolidWorks 环境就绪**：
   - 项目根：`D:\Workspace\01_Projects\玩偶`；CAD 目录：`D:\Workspace\01_Projects\玩偶\cad`；输出工作区：`D:\Workspace\01_Projects\玩偶\cad\workspace`。
   - `XiaoGuai23/cad-operations-skill`（v2.16.0）安装完毕，项目级 Skill（10 个）已同步至 `.agents\skills\` 与 `cad\.agents\skills\`，命令行封装 `cad\cad-skill.cmd`，**`tests/smoke_test.py` 全量通过（Exit 0）**。
   - **SOLIDWORKS 2026**（`34.2.1.0002`）位于 `C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\SLDWORKS.exe`，`.venv` 的 `win32com.client` 导入通过。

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
