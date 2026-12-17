# Embodied AI Companion — 当 AI 拥有身体

面向真实生命感与桌面陪伴体验的开源软硬件研发项目（约 20 cm 桌面级具身智能玩偶）。

- 项目愿景与 10 大研发方向：[PROJECT_VISION.md](PROJECT_VISION.md)
- 双模型协作协议（Antigravity + GPT Plus）：[COLLABORATION_PROTOCOL.md](COLLABORATION_PROTOCOL.md)
- 跨 Agent 工作区规约：[AGENTS.md](AGENTS.md)
- 当前进度与决策台账：[PROJECT_STATUS.md](PROJECT_STATUS.md)

## 目录结构

```text
.
├── PROJECT_VISION.md          # 产品愿景与总研发目标（技术路线不预设，由调研与评审决定）
├── COLLABORATION_PROTOCOL.md  # Antigravity + GPT Plus 门禁式低额度协作协议
├── AGENTS.md                  # 本机 CAD/SolidWorks/MCP 与跨 Agent 规约
├── PROJECT_STATUS.md          # 实时研发进度与踩坑台账
├── handoff/                   # 跨模型门禁评审包（GATE-XX_FOR_GPT / GATE-XX_GPT_REVIEW）
├── docs/
│   ├── research/              # SOTA 机器人/开源项目/执行器/供应链深度调研
│   ├── adr/                   # 架构决策记录（Architecture Decision Records）
│   └── bom/                   # 动态真实可采购 BOM 清单
├── cad/                       # CAD 工作区、SolidWorks 模型与 cad-operations-skill
├── sim/                       # 数字样机、URDF/MJCF 模型、运动学/动力学仿真与动作预览
├── hardware/                  # 电气原理图、PCB、线束与电源/热管理分析
├── firmware/                  # 嵌入式底层实时控制固件
└── software/                  # 多模态感知、记忆、情绪/注意力引擎与程序化动作系统
```
