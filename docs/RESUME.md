# 简历项目描述

## 推荐项目标题

**果宝机器人：基于 Zynq-7030 的边缘水果识别与 FPGA 运动控制**

## 简历要点

- 面向 Zynq-7030 / FMQL30TAI 嵌入式平台，设计水果识别机器人视觉链路：
  使用 OpenCV V4L2 接入 HH-HD-V1 USB 相机，完成 MJPG 取流、断流重连、
  双后端水果检测、多帧跟踪、中文语音播报与串口事件上报。
- 实现 ONNX 与 HSV 双识别后端：ONNX 路径完成 640×640 letterbox、YOLOv8
  输出解析、置信度过滤、类内 NMS 与绿色占比品种细分；无模型时使用 HSV
  颜色分割、轮廓圆度/长宽比和 Canny 纹理分类兜底，提升离线演示可用性。
- 设计多帧确认与 IoU 目标跟踪机制，通过连续命中去抖、同航迹单次播报、
  时间窗口去重和全局上报限流降低误触发；支持文本 JSON、JSONL 与带
  CRC16-MODBUS 的二进制串口协议。
- 适配 SD 卡启动部署：应用置于 FAT 分区、日志定向 rootfs，提供 systemd
  自启、`guobao_enable` 开关、USB 声卡自动发现、Linux `termios` 串口兜底
  及 SW3/PS_KEY GPIO 按键启停。
- 使用参数化 Verilog 实现双轴 MG996R 舵机 50 Hz PWM 扫描控制器，以及带
  64 字节 FIFO、寄存器写译码、写有效边沿检测和上电问候帧的 FPGA→Arduino
  19200 baud 8N1 UART 指令桥；结合 Vivado I/O、DRC 与时序报告定位联合集成
  时的引脚复用与最小脉宽风险。

## 技术关键词

`Zynq-7000` · `FMQL30TAI` · `Verilog HDL` · `Vivado 2018.3` · `PWM` ·
`UART` · `FIFO` · `Linux` · `OpenCV` · `V4L2` · `NumPy` · `ONNX Runtime` ·
`YOLOv8` · `HSV` · `IoU Tracking` · `CRC16-MODBUS` · `systemd` · `GPIO`

## 面试讲解顺序

1. **问题与边界**：HH-HD-V1 是 USB/UVC 相机，走 PS 的 USB Host 和 Linux
   V4L2，不需要改 PL 的 DVP/CMOS 通路。
2. **识别主链路**：相机取流 → letterbox → ONNX 输出解析与 NMS → 苹果绿色
   占比细分 → 跟踪去抖 → 语音与串口事件。
3. **无模型兜底**：解释为什么 HSV/轮廓/纹理只适合固定展台，以及为什么不能
   把启发式分数称为校准概率。
4. **板端工程化**：为什么应用放在 FAT、日志写 rootfs；没有 `pyserial` 时
   如何用 `termios`；没有 `espeak-ng` 时如何播放固定 WAV；按键如何无重启启停。
5. **FPGA 模块**：为什么舵机使用硬件 PWM；FIFO 如何吸收 PS 写入与 19200 baud
   发送的速率差；异步输出为什么设置 false path。
6. **验证与诚实结论**：说明离线测试、已有 Vivado 报告能证明什么，以及
   ONNX 权重缺失、舵机未进入该次比特流、AB12 引脚冲突等尚未闭环的问题。

## 面试前应补齐的证据

- 用训练后的 ONNX 权重补一张混淆矩阵或一组现场测试结果，再把准确率写进简历。
- 拍一段上板视频：相机识别、语音播报、串口输出和 SW3 启停。
- 若要把云台和 UART 作为同一整机链路展示，先消除 `AB12` 冲突，将云台显式
  接入顶层，保存新的 I/O、DRC 与板级波形记录。
