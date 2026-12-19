# Embodied AI Companion — Cinnamoroll 5-DoF（当 AI 拥有身体）

面向真实生命感与桌面陪伴体验的开源软硬件具身智能研发项目（~200 mm 坐姿玉桂狗 5-DoF 桌面伙伴）。

> **核心验收标准**：即使彻底关闭语音功能，仅仅观察它的身体动作、注视转移、耳朵微动与环境反应，人是否依然会觉得它是一个“活着的小家伙”？

> [!NOTE]
> **Non-Commercial Research Disclaimer / 非商用研究声明**：本项目为个人非商用机器人机构与具身交互开源研究原型，**不涉及任何商业销售、众筹或盈利行为**，与 Sanrio（三丽鸥）无任何官方关联或授权关系。仓库仅开源通用 5-DoF 机械骨架、仿真与控制代码，**不包含也不分发任何第三方 IP 角色 3D 外壳模型文件**（相关测试网格仅本地隔离，已在 `.gitignore` 中排除）。  
> *This repository is a non-commercial, personal robotics research prototype and is not affiliated with, endorsed by, or sponsored by Sanrio Co., Ltd. Only generic 5-DoF mechanical, simulation, and control architectures are published here; no third-party character 3D assets (`.3mf`/`.glb`/`.stl`) are distributed.*

---

## 项目亮点与当前实测进展（Phase 2 数字样机已跑通）

- **真实物理闭链，拒绝假动画**：采用下层独立回转支承 `Yaw` + 上层中央十字铰约束的 **2-RUS 双推杆并联颈部** + **头侧 2-DoF 轻量化大耳朵**，在 **MuJoCo 4.2.0** 中显式建立 `<connect>` 闭链约束（零假头部伺服），闭链残差 **`0.0118 mm`**（`dt=2ms`），步长减半力收敛 **`1.88%`**。
- **从失败几何到工程优化闭环**：初版几何（`a=22, b=22, r=14, L=36 mm`）在组合极值处死点锁死（力臂比 `0.03`）且竖直球头摆角 `40.86°` 卡死；优化至 V1（`a=18, b=18, r=20, L=44 mm` + **Y 轴穿销鱼眼轴承** + **+15° 中性面仰角**）后，目标箱体 `Pitch [-15°,+30°] × Roll [±15°]` 100% 可达，最小力臂比提升至 **`0.757`**，最大侧摆降至 **`15.8°`**。
- **热-声-感知联合验证（致敬 Disney Olaf & AheadForm Emo）**：
  - 识别低头 `-15°` 前倾保持为温升主导工况（扭矩为抬头 `+25°` 的 5.8 倍），最坏厚绒包覆（`Rth=45 K/W`）30 分钟壳温估算 `40.6°C`；
  - 虚拟右眼相机（78° FOV）追踪左右近远 4 目标最大稳态脸朝向误差 **`2.30°`**；
  - 60 s 空场电机自噪测试下实现 **`0` 次误自激转头**，同时运动中外部呼唤检出 `10/10`。
- **浏览器实时预览与静音生命感逗玩台**：500 Hz MuJoCo 真实闭链物理驱动 Three.js 玉桂狗实时预览，内置 **X-Ray 内部双推杆透视**、鼠标注视习惯化、点击头顶摸头打断、拍手惊吓预备/过冲与 **P4 A/B 错时盲测模式**。

---

## 工程验证可视化

### 1. 2-RUS 并联颈部可行域、死点、扭矩与近距离注视叠加图
![Cinnamoroll 2-RUS Neck Feasibility Map](sim/outputs/cinnamoroll_neck_feasibility_map.png)

### 2. MuJoCo 4.2.0 显式闭链 P2 五工况验证（跟踪、残差、包绒温升、受推倾覆）
![MuJoCo P2 Verification Suite](sim/outputs/p2_mujoco_verification.png)

### 3. P3 虚拟右眼注视与 60 s 电机自噪抑制验证
![P3 Perception Verification](sim/outputs/p3_perception_verification.png)

### 4. P1 200 mm 整机机电剖视与大耳扫掠布局（已同步 SolidWorks 2026 方程表）
![P1 Mechanical Section Layout](cad/workspace/cinnamoroll_v1_section_layout.png)

---

## 快速启动本地实时数字样机（MuJoCo + Three.js）

```powershell
# Windows (WSL Ubuntu-24.04 内运行原生 MuJoCo 4.2.0，端口 8788 自动映射至本机浏览器)
.\sim\start_live_studio.cmd
# 浏览器打开 http://127.0.0.1:8788/
```

---

## 核心文档导航

| 文档 | 内容 |
| :--- | :--- |
| [PROJECT_VISION.md](PROJECT_VISION.md) | 产品愿景、10 大研发板块与作品集/开源共建目标 |
| [docs/adr/ADR-001_cinnamoroll_v1_architecture.md](docs/adr/ADR-001_cinnamoroll_v1_architecture.md) | V1 玉桂狗 5-DoF 机械、感知与仿真基础架构决策 |
| [docs/adr/ADR-002_gate02_mechanical_and_drive_freeze.md](docs/adr/ADR-002_gate02_mechanical_and_drive_freeze.md) | Gate-02 偏置齿轮/双耳限矩/规格书纠偏与 ¥390 台架决议 |
| [cad/workspace/gate02_core/README.md](cad/workspace/gate02_core/README.md) | R1 26 件核心颈部/头骨 STEP 验证包 |
| [cad/workspace/gate02_r2/README.md](cad/workspace/gate02_r2/README.md) | **R2 44 件完整全身内骨架 STEP 总成**（878 g，单耳 TPU 4.95 g，946 对 0 干涉） |
| [docs/research/01_landscape_and_actuators.md](docs/research/01_landscape_and_actuators.md) | Reachy Mini / Moflin / LOVOT / Eilik / 微型执行器调研 |
| [docs/research/02_sota_character_robots_and_oss.md](docs/research/02_sota_character_robots_and_oss.md) | Disney Olaf / Newton / 首形科技 AheadForm / 闪电麦昆 / 乐森拆解 |
| [docs/bom/v1_bom_draft.md](docs/bom/v1_bom_draft.md) | V1 动态可采购 BOM 清单（全机 ~¥2,235；单轴先验台架 ¥390） |
| [hardware/README.md](hardware/README.md) | 系统级电源分配、双串口隔离与传感器电气接线拓扑图 |
| [COLLABORATION_PROTOCOL.md](COLLABORATION_PROTOCOL.md) | Antigravity + GPT Plus 门禁式低额度跨模型协作协议 |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | 实时研发进度、验证数据与避坑台账 |
