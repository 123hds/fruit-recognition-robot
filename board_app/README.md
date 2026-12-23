# 果宝机器人“眼睛”：HH-HD-V1 USB 相机水果识别与播报

本目录是可复制到 SD 卡 FAT 分区运行的板端应用。它与原私有 Vivado 工程
`project_1.xpr` 配合，但本仓库只公开可确认归属项目的控制 RTL 与板端应用，
不分发厂商标识基础工程。

- 原始工程：`project_1.xpr`（私有基础工程未随仓库分发）
- FPGA：`xc7z030ffg676-2`
- 已有运行系统：Zynq PS7 + DDR3 + Linux（SD 卡启动）
- 相机：芙号 `HH-HD-V1`，4K USB 工业相机（UVC）
- 目标：识别菠萝、青苹果、橙子，现场播放中文名称，并通过串口输出识别结果

> 重要结论：HH-HD-V1 是 USB 摄像头，不应连接到工程模板里的 CMOS/DVP
> `cam_clk/cam_de/cam_vs/cam_rgb` 接口。应用直接使用 Zynq 的 USB Host
> 和 Linux V4L2/UVC。现有 PL 的 SDI、HDMI、AI_Mate 和 DDR 链路不需要改动。

## 1. 目录说明

```text
guobao_eyes_hh_hd_v1/
├── config.json                   # 相机、模型、播报、串口配置
├── PROJECT1_INTEGRATION.md       # 与 Vivado project1 的文件边界和部署步骤
├── database/fruit_db.json        # 水果名称、别名、颜色特征和语音文件
├── guobao_eyes/                  # 板端 Python 应用
│   ├── camera.py                 # HH-HD-V1/UVC 持久化取流与自动重连
│   ├── detector.py               # ONNX + 内置 HSV/形状后端
│   ├── tracker.py                # 多帧确认、重复播报抑制
│   ├── announcer.py              # WAV 优先、espeak-ng 兜底
│   ├── protocol.py               # 与现有果宝串口协议兼容
│   ├── uplink.py                 # 串口文本/二进制上报
│   └── app.py                    # 主程序
├── assets/voices/                # 可选预录 WAV（没有则用 espeak-ng）
├── tools/
│   ├── check_hardware.sh         # 板端相机/音频/串口自检
│   ├── install_on_board.sh       # Ubuntu 板端安装
│   ├── install_from_sd.sh        # 从 SD FAT 分区直接安装/自启
│   ├── download_fruit_dataset.sh # 下载公开 6 类水果检测集
│   ├── train_fruit_model.py      # 训练 YOLOv8n
│   └── export_onnx.py            # 导出板端 ONNX
├── systemd/                       # rootfs 运行和 FAT 直跑两套自启模板
└── tests/                        # 无相机、无模型的离线自测
```

## 2. 与现有 Vivado 工程的配合

不需要修改 `project_1` 的 RTL、XDC 或 Block Design。上板顺序如下：

1. 将构建好的 bitstream 放到 SD 卡 FAT 分区，命名为 `download.bit`。
2. 将本目录复制到板端 Linux，例如 `/home/root/guobao_eyes`。
3. USB 相机插到开发板 USB Host 口，USB 声卡/有源音箱插到另一个 USB 口。
4. 执行 `tools/check_hardware.sh`，确认能看到 `/dev/video0` 和
   `/dev/ttyUSB*` 或 `/dev/ttyS*`。
5. 运行 `python3 -m guobao_eyes.app --source 0`。

现有 `ai7030_edif_top.bit` 的文件长度为 5,980,025 字节，器件与工程
一致。未改 PL 的原因是：USB 相机由 PS 的 USB Host 控制器直接接收；
若强行接到当前 DVP 采集端口，引脚和视频格式都不匹配。

硬件核对结果见 [`HARDWARE_AUDIT.md`](HARDWARE_AUDIT.md)。其中还核对了
SD 卡 Linux 的 dtb/Image：USB0/USB1、`uvcvideo` 和 `snd_usb_audio`
驱动均已编入，因此使用 USB 相机与 USB 声卡不需要重新编译内核。

## 3. 快速开始

你们的实际启动方式是 SD 卡 + PSUART，无 SSH。推荐将
`guobao_eyes_hh_hd_v1` 整个目录放到 SD 卡 FAT 分区根目录，然后通过
PSUART 做一次安装：

```bash
sudo mkdir -p /mnt/guobao_boot
sudo mount /dev/mmcblk0p1 /mnt/guobao_boot
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo chmod +x tools/*.sh
sudo ./tools/install_from_sd.sh
```

完成后程序从 FAT 分区直接运行，自启服务也已注册。以后更新代码只需关机、
在 Windows 中替换 FAT 分区里的 `guobao_eyes_hh_hd_v1` 目录，再重启。
不需要修改 `BOOT.bin`、`Image`、dtb 或 `uEnv.txt`。

为了保留首次调试用的 PSUART 控制台，自启开关默认关闭。手动试跑正常后，
在 FAT 根目录新建空文件 `guobao_enable`，再执行：

```bash
sudo systemctl enable --now guobao-eyes
```

先做无模型演示，验证相机、识别和语音：

```bash
sudo python3 -m guobao_eyes.app --source 0 --backend heuristic --port none
```

使用训练后的模型：

```bash
# 将 fruit_yolov8n.onnx 放到 models/
python3 -m guobao_eyes.app --source 0 --backend onnx
```

只跑离线功能自测：

```bash
python3 -m unittest discover -s tests -v
```

## 4. 识别策略

应用有两个后端：

1. `onnx`：推荐正式演示使用。默认类别顺序与公开数据集一致：
   `Apple, Banana, Grape, Orange, Pineapple, Watermelon`。
   当模型检测到 `Apple` 时，再检查检测框内的绿色像素占比；青绿色占优时
   显示为“青苹果”，否则显示为“苹果”。这一级只做品种细分，不改变检测框。
2. `heuristic`：无需下载模型即可运行的兜底。用 HSV 分割加轮廓圆度、
   面积和纹理区分青苹果、橙子和菠萝。适合固定展台、充足照明的演示，
   不等同于训练模型精度。

每个目标需连续命中 `confirm_hits` 帧；同一目标在
`dedup_window_s` 内只播报一次。不同水果共用
`global_report_interval_s` 限流，防止连续大喊。

默认开启 `announce_once_per_track`：同一水果持续停留在画面里只播一次；
水果离开超过跟踪存活时间后再次进入画面，会重新播报。

## 5. 水果数据库与公开数据来源

`database/fruit_db.json` 保存中文名、英文别名、模型类别、颜色范围、
典型成熟特征、串口旧协议类别和语音文件。

本项目的六类检测数据采用公开、CC0-1.0 许可的
[lightly-ai/dataset_fruits_detection](https://github.com/lightly-ai/dataset_fruits_detection)：
8479 张图片，含 Apple、Banana、Grape、Orange、Pineapple、Watermelon，
YOLOv8 格式。该仓库说明数据来自
[Kaggle Fruit Detection](https://www.kaggle.com/datasets/lakshaytyagi01/fruit-detection/data)。

类别定义可在仓库的
[`data.yaml`](https://github.com/lightly-ai/dataset_fruits_detection/blob/main/data.yaml)
核对。下载：

```bash
./tools/download_fruit_dataset.sh ./dataset
```

若比赛只要求三个目标，建议在此基础上补拍真实展台水果，增加：

- 顺光、逆光、阴影；
- 青苹果与绿植背景；
- 橙子与黄色包装干扰；
- 菠萝冠叶与桌面纹理。

训练与导出：

```bash
python tools/train_fruit_model.py --data dataset/data.yaml --epochs 80
python tools/export_onnx.py --weights runs/detect/fruit6/weights/best.pt
```

训练脚本会核对 `data.yaml` 的类别顺序，防止“模型输出橙子、代码显示菠萝”
这类错位。

## 6. 播报与串口

安装脚本会优先使用 `assets/voices/` 中的固定 WAV。若文件缺失且板端
存在 `espeak-ng`，安装时自动生成三段 WAV；当前测试镜像没有安装
`espeak-ng`，因此默认先不启用语音，但水果名称仍会通过 PSUART 上报。
建议用自己录制的真人声音替换同名文件。`announcer.enabled=false` 可关闭语音。

串口有两种格式，配置项为 `protocol.format`：

- `text`（默认）：一行一个事件，方便 Windows 上位机和比赛调试：

  ```text
  GUOBAO_FRUIT {"name":"青苹果","class_key":"green_apple","confidence":0.91,...}
  ```

- `binary`：续用果宝协议 `AA 55 | VER | TYPE | SEQ | LEN | PAYLOAD | CRC16`。
  同时发送兼容的 `0x01` 果实帧和扩展的 `0x09` UTF-8 名称帧。
- `both`：两种同时发送。

例如：

```bash
python3 -m guobao_eyes.app \
  --source 0 \
  --backend onnx \
  --port /dev/ttyPS0 \
  --protocol both
```

## 7. 语音文件

交付包共包含五个普通话 WAV，其中当前三个主要目标绑定如下：

- `detected_pineapple.wav`：“检测到菠萝”
- `detected_green_apple.wav`：“检测到青苹果”
- `detected_orange.wav`：“检测到橙子”

另外还包含 `detected_banana.wav` 与 `detected_dragon_fruit.wav`，可在扩展
水果数据库时复用。

配置中 `audio_device` 默认为 `auto`。程序会读取
`/proc/asound/cards`，自动选择名称中包含 `USB-Audio` 的声卡，
例如 `plughw:1,0`，不要求手工对应 card 编号。

板端检查：

```bash
cat /proc/asound/cards
aplay -l
python3 tools/test_audio.py
```

如果 USB 声卡编号不是自动结果，可以手工设置，例如：

```json
"audio_device": "plughw:1,0"
```

## 8. 常见问题

**只有 `/dev/video0` 没有画面**

HH-HD-V1 首次使用先等 5～10 秒；执行：

```bash
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video0 --list-formats-ext
ffplay -f v4l2 -input_format mjpeg -video_size 1920x1080 /dev/video0
```

应用会优先设置 `MJPG 1920x1080`。Zynq-7030 的双核 Cortex-A9 不建议
直接解码 4K；相机可以保持 4K 能力，但识别链路使用 1080P 取流后再缩放。

**串口没有输出**

确认 `/dev/ttyUSB1` 的权限，并检查波特率 115200。若该口是相机以外的
调试口，请先不要占用；可以用 `--port` 指定独立的上报口。

**误识别**

先切到 ONNX 训练模型；用 `--save-debug runtime/debug` 保存标注画面，
检查是否为曝光过强、背景同色或目标过远。调整 `config.json` 中的
`min_box_ratio` 和置信度阈值，重新采集现场数据后微调。

## 9. 边界说明

- 本项目负责“看”和“报告”；电机、云台、底盘运动仍由果宝主控执行。
- USB 相机使用 PS 端 Linux；PL 的 DVP 输入在该方案中保持闲置。
- 正式比赛建议使用训练后的 ONNX 后端，内置颜色后端用于快速联调与兜底。

