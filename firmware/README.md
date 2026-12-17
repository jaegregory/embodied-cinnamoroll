# 固件与单轴先验台架测试说明 (`firmware/`)

> 严格遵守 `ADR-002` 与 `GATE-02` Q3 决议：**在买整机前，先买 ¥390 单轴台架（`1× STS3032 + 1× SCS0009 + 1× FE-URT-1`）做独立隔离验证**。

## 1. 淘宝下单前必问卖家 4 句话
1. `STS3032`（`ST-3032-C001`）精确后缀、含安装耳外形尺寸图（核实 32 mm 长度与螺孔距）、**6V 额定扭矩与堵转电流**；
2. `SCS0009` 精确后缀与尺寸图（确认是否 6V、碳膜电位器、配套金属/塑料摇臂规格）；
3. `FE-URT-1` 是否同时兼容 **STS 协议（小端）** 与 **SCS 协议（大端）**，以及 6V 外部电源接入方式；
4. 两种舵机配套连接线序与舵盘螺丝是否随货附带。

## 2. 接线与协议隔离铁律
- **严禁把 `STS3032` 与 `SCS0009` 混插在同一条总线上同时上电调试！** 两者出厂 ID 可能均为 `1` 且 **字节序相反**（STS 为小端 12-bit，SCS 为大端 10-bit），必须逐个单独测试并修改 ID。
- 电源端建议先接 **限流稳压电源（6.0 V，限流 1.5 A）**，严禁用电脑 USB 5V 直接硬拉满载舵机。

## 3. 运行单轴自动测试脚本
```powershell
# 安装串口依赖（仅真机时需要）
python -m pip install pyserial

# 1) 无硬件自检（验证脚本与 CSV 日志）
python firmware/benchtop_servo_test.py --dry-run --series sts3032 --test all

# 2) 真机单轴扫频与回差测试（替换 COMx 为 FE-URT-1 实际端口）
python firmware/benchtop_servo_test.py --port COM5 --series sts3032 --id 1 --test all
python firmware/benchtop_servo_test.py --port COM5 --series scs0009 --id 1 --test all

# 3) 包绒 15 分钟持续保持温升测试（≥58°C 或 ≤4.9V 自动断力保护）
python firmware/benchtop_servo_test.py --port COM5 --series sts3032 --id 1 --test thermal_hold --minutes 15
```
