# 水果识别机器人：FPGA 云台扫描与运动通信模块

面向水果识别机器人的 FPGA 运动控制与通信工程摘录。项目在
**FMQL30TAI / XC7Z030（Zynq-7030）** 平台上实现了双轴 MG996R 云台扫描控制，
以及 FPGA 到 Arduino Uno 的 UART 运动指令桥。

> **仓库范围说明**
>
> 本仓库收录原始项目中可确认归属本项目的 Verilog RTL、参考 XDC 约束和验证
> 记录。原始工程中的厂商标识 AI 基座、水果识别模型/数据集、DDR 与视频链路
> 未包含在交付快照中，也没有证据表明识别算法由本项目从零实现，因此这里不
> 把模型训练或识别准确率写成本项目成果。仓库定位是“水果识别机器人的 FPGA
> 控制与通信部分”，强调可核验的 RTL 与集成工作。

## 技术关键词

`Verilog HDL` · `Zynq-7000 / XC7Z030` · `Vivado 2018.3` · `PWM` · `UART` ·
`FIFO` · `VDMA/PS 外设集成` · `XDC 约束`

## 系统职责

```mermaid
flowchart LR
    PS["Zynq PS 软件"] -->|"32 位寄存器写接口<br/>偏移 0x380"| UART["UART 指令桥<br/>64-byte FIFO + 8N1 TX"]
    UART -->|"19200 baud TX<br/>上电问候 + 运动字节"| UNO["Arduino Uno R3<br/>D2 SoftwareSerial RX"]
    UNO --> MOTOR["底盘电机驱动"]
    CLK["50 MHz 同步时钟"] --> GIMBAL["双轴舵机扫描控制器"]
    GIMBAL -->|"50 Hz PWM<br/>500–2500 us 水平"| PAN["MG996R 水平舵机"]
    GIMBAL -->|"50 Hz PWM<br/>1000–2000 us 俯仰"| TILT["MG996R 俯仰舵机"]
```

## 核心实现

| 模块 | 功能 | 接口与关键参数 |
| --- | --- | --- |
| [`servo_gimbal_sweep.v`](rtl/servo_gimbal_sweep.v) | 双轴 MG996R 云台自动往复扫描 | 50 MHz 时钟；两路 50 Hz PWM；水平 500–2500 µs、俯仰 1000–2000 µs；10 µs 步进；上电保持中点 500 ms |
| [`fmql_arduino_uart_bridge.v`](rtl/fmql_arduino_uart_bridge.v) | PS 到 Arduino 的单向运动指令串口桥 | 100 MHz 时钟；19200 baud、8N1；64 字节 FIFO；写有效边沿检测；寄存器偏移 `0x380/4`；上电发送 18 字节 UTF-8 问候帧 |

### 1. 双轴舵机扫描控制器

- 使用同步计数器产生严格 20 ms 周期 PWM，两轴共用周期基准，避免软件定时抖动。
- 水平轴每 20 ms 步进 10 µs，俯仰轴每 30 ms 步进 10 µs，到达边界后自动反向。
- 支持时钟频率、脉宽范围、步长、步进周期和启动保持时间参数化。
- 复位后先保持在中点 500 ms，再进入扫描，降低上电瞬间的大幅机械冲击。

### 2. FPGA → Arduino 运动指令桥

- 通过 32 位寄存器写接口接收 PS 写入的字节，检测写有效边沿，避免重复入队。
- 64 字节环形 FIFO 将 PS 写入与低速 UART 发送解耦。
- 采用 8N1 格式，分频系数取整方式为 `(CLK_HZ + BAUD/2) / BAUD`；100 MHz、
  19200 baud 时为 5208，实际约 19201.23 baud，误差约 0.0064%。
- 上电先发送 `Hello， arduino\r\n` 的 UTF-8 字节流，再发送运动指令；
  Arduino 侧协议使用 `F/L/R/S` 或 `FORWARD/LEFT/RIGHT/STOP\r\n`。

## 工程目录

```text
.
├── README.md
├── rtl/
│   ├── fmql_arduino_uart_bridge.v
│   └── servo_gimbal_sweep.v
├── constraints/
│   ├── servo_pinout.xdc
│   └── uart_pinout.xdc
└── docs/
    └── verification.md
```

## 集成方式

1. 在 Vivado 2018.3 或兼容版本中新建/打开面向 `xc7z030ffg676-2` 的工程。
2. 添加 `rtl/` 下两个 Verilog 文件，并在顶层例化。
3. 为 UART 桥接入 100 MHz 同步时钟、高有效复位和 PS 寄存器写接口；为云台
   接入 50 MHz 同步时钟及高有效复位，前提是实际系统时钟与默认参数一致。
4. 参考 `constraints/` 设置引脚、电平标准和异步输出 false path。
5. **联合集成前先消除 `AB12` 引脚冲突**：最终 UART 参考约束和云台俯仰参考约束
   都选择了 `AB12`。应把其中一个信号移动到可用引脚，再运行 DRC 与实现。

本仓库是控制子系统的源码摘录，不能替代缺失的厂商标识 AI 基座独立生成原始
整机比特流。复现边界与报告数据见 [`docs/verification.md`](docs/verification.md)。

## 验证与已知限制

- 原始 Vivado `impl_1` 报告显示曾生成 `ai7030_edif_top.bit`。
- 布局后 I/O 报告证明 `motor_uart_tx` 以 `LVCMOS33` 固定在 `AB12`，进入该次
  比特流实现。
- 同一份布局 I/O 报告中没有两路舵机端口，说明当时的顶层实现只纳入了 UART
  桥；云台模块仍需显式集成和板级验证。
- 原始整机实现 WNS 为 0.000 ns、WHS 为 0.029 ns，但 WPWS 为 -0.409 ns，
  存在 2 个脉宽违例端点，不能宣称时序完全收敛。
- 本仓库未附带串口抓包、示波器波形或整机联调视频，不虚构识别准确率、延迟、
  功耗等未经测量的指标。

## 简历可直接使用的写法

**项目名称：** 水果识别机器人——基于 Zynq-7030 的 FPGA 运动控制与通信模块

- 基于 FMQL30TAI（XC7Z030 / Zynq-7000）设计双轴 MG996R 云台扫描控制器，采用
  参数化 Verilog 和 50 MHz 同步计数架构输出两路 50 Hz PWM，实现 10 µs 步进、
  上电中点保持及水平/俯仰自动往复扫描。
- 设计 FPGA 至 Arduino Uno 的 19200 baud、8N1 UART 运动指令桥，集成 64 字节
  FIFO、寄存器写偏移译码、写有效边沿检测及上电 UTF-8 问候帧，将 PS 写入的
  运动控制字节可靠转换为底盘控制串口数据。
- 在 Vivado 2018.3 中完成 RTL、XDC 与 FPGA AI 基座的集成和实现验证，并结合
  布局 I/O、DRC、时序报告核对端口映射、时钟域边界及实现状态，定位联合集成
  时的引脚复用与最小脉宽约束风险。

**面试讲解重点：** 为什么用硬件 PWM 而不是软件定时；FIFO 如何吸收 PS 与
19200 baud 串口之间的速率差；写有效边沿检测解决什么问题；异步串口输出为何
设置 false path；联合集成时如何通过 I/O/DRC/时序报告发现问题。
