# 果宝机器人：Zynq 边缘水果识别与运动控制

基于 **FMQL30TAI / XC7Z030（Zynq-7000）** 的水果识别机器人项目。仓库包含两大部分：

1. 运行在 Zynq ARM/Linux 上的“果宝之眼”视觉应用：USB 相机取流、ONNX/HSV
   双后端水果检测、多帧跟踪、中文语音播报、串口上报、SD 卡部署与按键启停。
2. FPGA PL 侧运动控制与通信模块：双轴 MG996R 舵机扫描 PWM 控制器，以及
   FPGA 到 Arduino Uno 的 UART 运动指令桥。

> **真实性边界**
>
> - 板端应用包含完整的 ONNX 推理接入与训练后的模型导出工具，但原始 SD
>   交付目录中没有 `fruit_yolov8n.onnx` 权重，也没有数据集。因此仓库不虚构
>   模型准确率、推理延迟或现场识别效果。
> - `heuristic` 后端可脱离模型运行，使用 HSV、轮廓形状和纹理做三类水果的
>   现场兜底识别。
> - FPGA 工程是控制与通信子系统的工程摘录；厂商标识 AI 基座、完整 SD
>   启动镜像和私有 IP 不在仓库中。
> - 现有证据可以分别证明板端视觉应用与 FPGA 模块的实现内容，但不足以证明
>   所有链路已在同一份交付包中完成整机闭环联调。

## 项目亮点

- **视觉识别双后端**：支持 YOLOv8n 导出的 ONNX 检测模型；缺少模型时自动
  回退到无需权重的 HSV + 轮廓圆度/长宽比/Canny 纹理启发式后端。
- **从检测到事件的完整板端流程**：V4L2/UVC 取流、letterbox 预处理、ONNX
  输出解析、NMS、绿色占比细分青苹果、多帧确认、IoU 跟踪、播报去重和限流。
- **离线可部署**：安装脚本优先复用板端已有 OpenCV/NumPy；缺少 `pyserial`
  时使用 Linux `termios` 标准库串口实现；固定 WAV 可脱离 `espeak-ng` 播放。
- **SD 卡启动适配**：应用放在 FAT 分区、日志写入 rootfs，通过 `guobao_enable`
  文件控制系统自启；支持 SW3/PS_KEY 按键启停，不需要重做 `BOOT.bin`。
- **FPGA 参数化 RTL**：50 Hz 双轴舵机 PWM、上电中点保持、自动往复扫描；
  100 MHz 下 19200 baud 8N1 UART、64 字节 FIFO、寄存器写译码和上电问候帧。
- **可验证的工程材料**：10 项板端离线单元测试、Vivado 实现/时序/布局报告
  摘录、逐模块验证边界说明和简历可直接使用的项目描述。

## 系统架构

```mermaid
flowchart LR
    CAM["HH-HD-V1 USB 相机<br/>UVC / MJPG"] --> V4L["Linux V4L2 / OpenCV<br/>1920×1080 取流"]
    V4L --> DET["水果检测<br/>ONNX YOLOv8n / HSV 启发式"]
    DET --> TRACK["多帧确认与 IoU 跟踪<br/>播报去重 / 全局限流"]
    TRACK --> DB["水果数据库<br/>中文名 / 类别映射 / 语音"]
    DB --> VOICE["USB 声卡播报<br/>WAV 优先 / espeak 兜底"]
    DB --> PROTO["事件上报<br/>文本 JSON / 二进制 CRC16 帧"]

    PS["Zynq PS 软件"] -.->|"寄存器偏移 0x380"| UART["FPGA UART 指令桥<br/>64-byte FIFO / 8N1"]
    UART -.->|"19200 baud"| UNO["Arduino Uno R3"]
    CLK["50 MHz 同步时钟"] --> GIMBAL["FPGA 双轴云台扫描控制器"]
    GIMBAL --> SERVO["MG996R 水平/俯仰舵机<br/>50 Hz PWM"]
```

图中实线是仓库中板端应用已实现的数据流；虚线是 FPGA 控制模块的独立接口。
原始交付材料没有包含把这些接口全部串接起来的完整顶层程序或板级联调记录。

## 仓库目录

```text
.
├── README.md
├── board_app/                 # 可部署到 SD 卡 FAT 分区的板端应用
│   ├── guobao_eyes/           # 相机、检测、跟踪、播报、协议与主程序
│   ├── assets/voices/         # 普通话 WAV 语音
│   ├── database/              # 水果知识库和类别映射
│   ├── tools/                 # 安装、自检、训练、ONNX 导出和串口工具
│   ├── systemd/               # SD 直跑、rootfs 自启、SW3 按键控制服务
│   ├── tests/                 # 离线单元测试
│   └── config.json
├── fpga_control/              # FPGA 运动控制与通信子系统的工程摘录
│   ├── rtl/                   # servo_gimbal_sweep / fmql_arduino_uart_bridge
│   ├── constraints/           # 原始参考引脚约束及冲突警告
│   └── docs/verification.md
└── docs/
    ├── RESUME.md              # 简历项目描述与面试要点
    └── VERIFICATION.md        # 仓库级验证记录与已知限制
```

## 1. 板端水果识别应用

### 处理流程

1. `camera.py` 通过 OpenCV/V4L2 打开 HH-HD-V1 USB 相机，优先设置
   `MJPG 1920×1080`，断流后自动重连。
2. `detector.py` 按配置选择 `auto / onnx / heuristic`：
   - **ONNX 后端**：640×640 等比缩放和灰边填充，解析 Ultralytics 常见
     `[1, 4+nc, N]` 输出，完成置信度过滤、类内 NMS、面积过滤和坐标还原；
     `Apple` 类再根据框内绿色像素占比细分为“青苹果”。
   - **启发式后端**：对菠萝、青苹果、橙子建立 HSV 掩膜，结合形态学开闭、
     轮廓面积、圆度、长宽比与 Canny 边缘纹理计算检测结果。
3. `tracker.py` 用 IoU 将相邻帧检测结果关联为航迹，默认连续命中 2 帧才确认，
   同一航迹只播报一次；配合去重窗口和 1.5 秒全局上报间隔抑制重复触发。
4. `announcer.py` 优先播放 `assets/voices/` 中的 WAV，自动识别名字含
   `usb-audio` 的 ALSA 声卡；缺少 WAV 时可回退到 `espeak-ng`。
5. `uplink.py` 输出 `GUOBAO_FRUIT {...}` 文本事件或
   `AA 55 | VER | TYPE | SEQ | LEN | PAYLOAD | CRC16-MODBUS` 二进制帧，
   同时可写入 JSONL 日志。

### 板端快速开始

部署目标为 Ubuntu 20.04 arm64、有 USB Host 的 Zynq Linux 系统。把
`board_app/` 中的内容复制到 SD 卡 FAT 分区根目录并命名为
`guobao_eyes_hh_hd_v1`，然后通过 PSUART 执行：

```bash
sudo mkdir -p /mnt/guobao_boot
sudo mount /dev/mmcblk0p1 /mnt/guobao_boot
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo chmod +x tools/*.sh
sudo ./tools/install_from_sd.sh

# 无模型先验证相机、启发式识别和串口日志
sudo python3 -m guobao_eyes.app --source 0 --backend heuristic --port none
```

正式 ONNX 模式需要先把训练并导出的 `fruit_yolov8n.onnx` 放入
`board_app/models/`：

```bash
python3 -m guobao_eyes.app --source 0 --backend onnx
```

更详细的串口、按键、systemd、离线安装与故障排查步骤见
[`board_app/README.md`](board_app/README.md)、
[`board_app/PROJECT1_INTEGRATION.md`](board_app/PROJECT1_INTEGRATION.md) 和
[`board_app/PS_KEY_toggle_guide.md`](board_app/PS_KEY_toggle_guide.md)。

### 模型训练与导出

目标数据集采用 CC0-1.0 的
[`lightly-ai/dataset_fruits_detection`](https://github.com/lightly-ai/dataset_fruits_detection)，
包含 Apple、Banana、Grape、Orange、Pineapple、Watermelon 六类。数据本身不打入
仓库，可由脚本下载：

```bash
cd board_app
./tools/download_fruit_dataset.sh ./dataset
python tools/train_fruit_model.py --data dataset/data.yaml --epochs 80
python tools/export_onnx.py --weights runs/detect/fruit6/weights/best.pt
```

训练脚本会检查 `data.yaml` 的 `nc: 6` 与类别顺序，避免模型输出索引和中文
名称映射错位。

## 2. FPGA 运动控制与通信

| 模块 | 已实现内容 |
| --- | --- |
| `fpga_control/rtl/servo_gimbal_sweep.v` | 50 MHz 同步计数器；两路 50 Hz PWM；水平 500–2500 µs、俯仰 1000–2000 µs；10 µs 步进；上电中点保持 500 ms；自动往复扫描 |
| `fpga_control/rtl/fmql_arduino_uart_bridge.v` | 100 MHz、19200 baud、8N1 UART；64 字节 FIFO；写有效边沿检测；寄存器偏移 `0x380/4` 译码；18 字节 UTF-8 上电问候帧 |

原始 Vivado 2018.3 实现报告显示生成过 `ai7030_edif_top.bit`，布局 I/O 报告
确认 `motor_uart_tx` 固定到 `AB12` 并进入该次实现；同次实现的 I/O 表中没有
两路舵机端口，说明云台模块尚未进入该比特流顶层。UART 和云台参考约束还同时
占用了 `AB12`，联合实现前必须改引脚。详细证据见
[`fpga_control/docs/verification.md`](fpga_control/docs/verification.md)。

## 本地离线验证

在具有 Python 3、NumPy、OpenCV 的电脑上执行：

```bash
cd board_app
python3 -m unittest discover -s tests -v
```

无相机、无模型时也可运行合成画面演示：

```bash
python3 -m guobao_eyes.app --source demo --backend heuristic --port none --disable-voice
```

本次整理在 Windows Python 3.12 环境执行了离线测试：**10 项运行，9 项通过，
1 项因当前电脑未安装 OpenCV 而按测试设计跳过**。没有夸大识别精度或板端帧率；
仓库级验证范围见 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)。

## 简历与面试材料

[`docs/RESUME.md`](docs/RESUME.md) 提供一版项目标题、四条简历要点、技术关键词
和面试讲解顺序。内容只使用仓库源码、约束、构建报告和离线测试能够支持的表述。

## 数据与第三方说明

- 检测数据集：`lightly-ai/dataset_fruits_detection`，CC0-1.0；本项目不分发
  数据集图片。
- 预训练权重、训练后的 ONNX/PT 权重未包含在仓库中。
- 厂商标识 AI7030 参考设计、Vivado 生成缓存、启动镜像与专有 IP 未包含在
  仓库中。
