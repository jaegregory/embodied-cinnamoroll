# TASK-GPT-R2｜玉桂狗 5-DoF 完整全身内骨架 CAD（R2 验证版）

> **给 GPT 的指令**：请只读以下 4 个文件（**不要扫描全仓，节省 Plus 额度**）：
> 1. `D:\Workspace\01_Projects\玩偶\cad\workspace\cinnamoroll_sw_equations.txt`
> 2. `D:\Workspace\01_Projects\玩偶\cad\workspace\gate02_core\README.md`
> 3. `D:\Workspace\01_Projects\玩偶\handoff\GATE-02_GPT_REVIEW.md`
> 4. 本文件 `D:\Workspace\01_Projects\玩偶\handoff\TASK_GPT_R2_FULLBODY_CAD.md`
>
> **目标**：复用 R1（`gate02_core`）已验证通过的核心颈部/头骨逻辑，**在全新目录 `D:\Workspace\01_Projects\玩偶\cad\workspace\gate02_r2\`**（不要覆盖 `gate02_core`）下用同样的 Node 24 + OpenCascade.js WASM 路线生成 **R2 完整全身内骨架 STEP 装配体**（可直接复用 `gate02_core/node_modules`，无需重复 `npm install`）。

---

## 本次 R2 新增零件清单（在 R1 `01–17` 基础上补齐全身）

| 编号 | 零件名称 | 核心几何与工程要求（单位 mm） |
| :--- | :--- | :--- |
| `18` | `18_base_plate.step` | 坐姿加重底板（椭圆 `116(Y) × 104(X)`，厚 `10`，`Z=0..10`），底部预留 `1.5 mm` 硅胶防滑垫凹槽，内部挖 **250 g 钢配重块槽位**（如 `Ø64 × 10` 或矩形块槽，按 7.85 g/cm³ 约需 `31.8 cm³`），带 4× M2.5 外壳固定柱。 |
| `19–20` | `19_torso_front.step` / `20_torso_rear.step` | 坐姿躯干前后分型内壳（`Z=10..102`，壁厚 `2.0`，外包络严格落在 `116(Y)×104(X)` 椭圆内并留 `4–6 mm` 毛绒层余量）。<br>• 上端承接 `01_yaw_seat`（`Z=46..53.5`）并留颈部开口；<br>• 下仓 `Z=12..46` 容纳 **2S 7.4V 锂电池包（占位 `55×34×16 mm`）** + **ESP32-S3/PCB（占位 `52×36×10 mm`）** + **偏置 Yaw 舵机**；<br>• 必须开出 **固定三麦声孔**（左肩 `(0,+42,72)`、右肩 `(0,-42,72)`、前胸 `(48,0,58)`，各 `Ø6`）及**背部 FSR 贴片平区**（`(-48,0,62)`）；<br>• 底部/后部留 USB-C 充电口与拆装维护口。 |
| `21–22` | `21_yaw_servo_mount.step` / `22_tilt_servo_adapters.step` | **Yaw 舵机固定座**（位于 `Z=10..46` 偏置 `(0,-24)` 处）+ **双倾斜舵机转台适配座**（立于 `04_hollow_table` `Z=59` 上，轴心 `(-2, ±18, 74)`）。**务必按官目录较大包络 `32 × 12.1 × 27.5 mm` 校核端耳与出线**，如 `Z=10..46` 仅 36 mm 导致 `27.5 mm` 舵机与 `07_yaw_24T` 齿毂轴向紧张，明确记录最小净空并给出调整建议。 |
| `23–24` | `23_ear_spine_L.step` / `24_ear_spine_R.step` | **左右 TPU 95A 柔性大耳朵减重内骨**（从耳根 `(0, ±56, 154)` 自然下垂微外展，总长 `100 mm`，根部粗壮接 `SCS0009` 输出端、末端宽扁呈玉桂狗“云朵桨叶状”并做**大幅减重镂空**，确保单耳 TPU 骨架质量 ≤ `12 g`（按密度 1.21 g/cm³ 即体积 ≤ `10 cm³`），把转动惯量压到最低！）。 |
| `25` | `25_servo_envelope_REF.step` | **5 颗真实舵机占位参考块**（3× `ST-3032-C001` `32×12.1×27.5` + 2× `SCS0009` `23.2×12.1×25.25`），仅作 `REF` 干涉检查，不用于打印。 |
| `00` | `00_FULL_R2_ZUP.step` & `00_FULL_R2_YUP.step` | 导出完整 R2 总成！**重点：额外导出一份绕 X 轴旋转 `-90°` 的 `00_FULL_R2_YUP.step`**，让用户在 SOLIDWORKS 2026（默认 Y 轴朝上）中**一打开就是站立正坐的完整玉桂狗骨架**，不再横躺！ |

---

## 验证要求（延续 R1 严谨标准）
1. 全部 STEP 零件通过 OpenCascade.js 回读核验（单件一实心、体积偏差 `<0.1%`），记录 `step/manifest.json`（含单耳 TPU 骨架体积与估算克重）。
2. 检查 R2 中位总成**不含 REF 占位块**以及**含 5 颗舵机 REF 占位块**两次体积重叠检查；若某处（如 `Z=10..46` 下仓电池 vs Yaw 舵机、或双倾斜舵机 32 mm 端耳）发生干涉，**优先调整布局解决，或在 README 如实暴露并标出精确干涉量**。
3. 提醒：不要修改 `cad/workspace/cinnamoroll_sw_equations.txt`、`gate02_core/` 或 `sim/`（Antigravity 正在并行更新 `sim/` 和 `firmware/`，互不冲突）。
4. 完成后输出简明 `cad/workspace/gate02_r2/README.md`，并在回复中只总结新增零件数、估算整机质量、最小净空/干涉项及打开 `00_FULL_R2_YUP.step` 的说明。
