# IP 玩偶具身智能项目协作规约 (`D:\Workspace\01_Projects\玩偶`)

> 本文件为跨 Agent（Antigravity / Codex GPT-6.3 / Claude Code / DeepSeek）共享的项目级工作区规约。
> 进入本目录协作前，请先阅读：`PROJECT_VISION.md`（产品愿景）+ `COLLABORATION_PROTOCOL.md`（省额度门禁协作协议）+ `PROJECT_STATUS.md`（实时进度）。
> 若你是 **GPT Plus（Codex）** 做门禁评审，只需读 `PROJECT_VISION.md` + 对应的 `handoff/GATE-XX_FOR_GPT.md`，无需扫描整个仓库以节省额度。

---

## 1. 项目愿景与方向
- **目标方向**：**IP 玩偶的具身智能（Embodied AI IP Doll）** — 结合 IP 角色外观/情感交互、紧凑机电结构、传感器/执行器/语音多模态 AI 硬件与软件栈，打造可工程落地、可复现的软硬件仓库。
- **协作模式**：用户将协调 **Antigravity** 与 **GPT-6.3（Codex）** 共同完成产品设想收敛、系统架构、仓库搭建、机电 CAD 结构建模与原型迭代。

---

## 2. 目录结构与 CAD Skill 位置

```text
D:\Workspace\01_Projects\玩偶\
├── AGENTS.md                        # 本文件（跨 Agent 项目规约）
├── PROJECT_STATUS.md                # 进度、环境验证结果、关键决策与下一步
├── .agents\skills\                  # 项目级 Skill（同步自 cad-operations-skill，含主技能 + 9 子技能）
└── cad\
    ├── .agents\skills\              # cad 子目录级 Skill（若直接以 cad/ 为工作区打开同样生效）
    ├── workspace\                   # 玩偶 CAD 图纸/STEP/DXF/输出物工作区（推荐 MCP --workspace 指向此处）
    └── cad-operations-skill\        # XiaoGuai23/cad-operations-skill 源码与独立 Python 3.11 .venv
```

---

## 3. 本机 CAD 与 SolidWorks 环境（已核实）
- **本机商业 3D CAD**：**SOLIDWORKS 2026**（版本 `34.2.1.0002`）
  - 主程序路径：`C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\SLDWORKS.exe`
  - eDrawings：`C:\Program Files\SOLIDWORKS Corp\eDrawings`
- **CAD Operations Skill 运行时（已实测通过本机 Windows SAC 策略）**：
  - 虚拟环境：`D:\Workspace\01_Projects\玩偶\cad\cad-operations-skill\.venv\Scripts\python.exe`（已通过 `sitecustomize.py` 默认开启 `EZDXF_DISABLE_C_EXT=1` 纯 Python 模式）
  - 命令行入口：`D:\Workspace\01_Projects\玩偶\cad\cad-skill.cmd`（或直接调用 `.venv\Scripts\python.exe -B -m cad_skill_core.cli`；**不要**直接执行 `.venv\Scripts\cad-skill.exe`，该未签名包装器会被本机 Windows 智能应用控制 SAC 拦截）
  - 已验证可用：`ezdxf 1.4.5`（纯 Python 2D DXF）、`cad-operations-skill 2.16.0` 内置纯 Python 3D 流形/STEP/GLB/STL 内核、`reportlab`、`matplotlib`、`fastapi`/`uvicorn`（Web Studio）、`pywin32`（`win32com.client`，可用于调用本机 SOLIDWORKS 2026 COM `SldWorks.Application`）。
  - **本机已知限制（Windows SAC）**：`cadquery-ocp-novtk` / `build123d` 的未签名原生 `OCP.pyd` 会被系统 SAC 拦截，因此重型 3D B-Rep 布尔/自由曲面/装配干涉请优先走本机 **SOLIDWORKS 2026**（含 `win32com.client` 自动化脚本或直接导入本 skill 生成的 `.step`/`.dxf`）。
- **推荐工作流（面向 IP 玩偶硬件）**：
  1. **2D 结构/板件/PCB 外形/安装孔图 & 轻量参数化 3D 骨架**：用 `cad-operations-skill` 代码生成可版本管理、可 diff 的 `.dxf` / `.step` / `.stl` / `.glb` 与工程审图报告；
  2. **曲面外观壳体 / 复杂 3D 装配 / 运动干涉检查 / 工程图终审**：在 **SOLIDWORKS 2026** 中完成（可结合 `.venv` 的 `win32com.client` 编写自动化宏/COM 脚本，或外接 `SolidworksMCP-python`，详见 `cad/cad-operations-skill/references/solidworks-mcp.md`）。

---

## 4. MCP Server 接入配置（供 Codex GPT-6.3 / Antigravity / Claude Code 复用）

### stdio 模式（本地 Agent 推荐，走已签名 `python.exe` 绕过 SAC）
```json
{
  "mcpServers": {
    "cad-operations": {
      "command": "D:\\Workspace\\01_Projects\\玩偶\\cad\\cad-operations-skill\\.venv\\Scripts\\python.exe",
      "args": [
        "-B",
        "-m",
        "cad_skill_core.cli",
        "mcp-stdio",
        "--domain", "core",
        "--domain", "mechanical",
        "--domain", "3d",
        "--domain", "revision",
        "--workspace", "D:\\Workspace\\01_Projects\\玩偶\\cad\\workspace"
      ],
      "env": {
        "EZDXF_DISABLE_C_EXT": "1"
      }
    }
  }
}
```
> 若需全量 42 个工具，去掉 `--domain` 参数即可；也可追加 `--compact-tools` 降低上下文占用。

### Web Studio 本地可视化工作台
```powershell
& "D:\Workspace\01_Projects\玩偶\cad\cad-skill.cmd" mcp-http --host 127.0.0.1 --port 8765 --workspace "D:\Workspace\01_Projects\玩偶\cad\workspace"
# 浏览器访问 http://127.0.0.1:8765/studio
```

---

## 5. 跨 Agent 协作纪律
1. **每次重大阶段更新 `PROJECT_STATUS.md`**：记录已完成事项、架构/结构决策、已验证测试结果与遗留待办，确保 Antigravity 与 GPT-6.3 零损耗接棒。
2. **硬件工程实证优先**：涉及玩偶外观尺寸、壁厚、舵机/扬声器/麦克风阵列/电池/主控板堆叠、重心与散热时，所有尺寸须标明来源（`实测 / 规格书 / 暂估`），避免拍脑袋建模。
3. **CAD 文件不可破坏性**：修改已有图纸/STEP 前保留基线或使用 `.cad-checkpoints`，重要版本纳入 Git 跟踪。

## 6. 输出与协作硬偏好（2026-12-19 用户拍板）
1. **所有仓库/论文/官网必须给可点击直链**：在回复正文或 Markdown 表格中提到任何 GitHub 仓库、学术论文、开源项目或官网时，**必须直接写成可点击 Markdown 链接（或在表格后单独附直链列）**，例如 `[hrc2/blossom-public](https://github.com/hrc2/blossom-public)`；**严禁只用反引号写名称**让用户自己复制去搜。
2. **不强行使用 `xiaozhi-esp32`**：V1 原型与作品集采用 **PC 大脑（Python + 多模态 VLM API + 自研状态机/MuJoCo）+ ESP32-S3 纯实时执行器/传感器采集板** 架构，不做“套壳小智”。
3. **热管理不作为核心创新点**：仅保留防堵转/防过载的基础工程安全底线。
4. **沟通底线（零容忍）**：严禁使用夸大吹捧词（如“炸裂”“王炸”“降维打击”）或任何鼓励性废话；严禁主动提及用户的期末考试、刷均分或德国申请；始终给出冷峻、客观、区分仿真与实机边界的工程判断。
5. **硬件装调偏好**：优先 0 锡焊插接拼装方案（飞特 3-Pin 插头、现成驱动板、DC 圆口电源、螺母槽/自攻螺丝替代热熔铜螺母），明确标注易损件备用量。
