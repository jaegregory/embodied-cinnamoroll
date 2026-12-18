# Track B: 5-DoF MuJoCo R6 残差 RL（毛绒非线性阻力 + 廉价舵机死区补偿）

直接基于冻结版 **R6 MuJoCo 4.2.0 闭链物理模型** (`sim/verify_r6_final/r6_final.xml`)，解决大机器人遇不到、但 225 mm 毛绒小玩偶最真实的 Sim-to-Real 痛点：

1. **毛绒皮套非线性弹性回拉与褶皱摩擦**：三次刚度项 `-(k1·q + k3·q³)` + 库仑干摩擦 + 粘性阻尼 + 偏航-侧倾布料扭转耦合；
2. **百元级舵机齿隙死区与总线延迟**：`±1.3°–2.3°` 随机死区 + `20 ms` 串口延迟；
3. **安全残差策略（Residual MLP）**：输出层零初始化（起步等于安全基线控制器，绝不胡乱甩头），20 核并行 OpenAI-ES + 域随机化训练，训练后的轻量权重（`.npz`）可直接加载进 `127.0.0.1:8788` Live Studio 实时开关对比。

## 一键复现训练
```bash
wsl -d Ubuntu-24.04 -- /home/czj/venvs/cinnamoroll-sim/bin/python /mnt/d/Workspace/01_Projects/玩偶/rl/train_residual_plush_rl.py
```
