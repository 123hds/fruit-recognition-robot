# project1 集成与部署步骤

## 一、结论

### 1. 需要加入 Vivado 工程的文件

**没有。**

本次新增代码是 Python 板端应用，运行在 Zynq ARM 的 Ubuntu 中，不属于
Verilog/VHDL、约束文件、Block Design 或 IP。把它通过 Vivado 的
“Add Sources”加入设计源文件没有意义，还可能被误当成设计源参与工程检查。

保持下面这些原有内容不变：

- `project_1.xpr`
- `constrs_1/ai7030.xdc`
- `constrs_1/impl_constraints.xdc`
- `ps_ai.bd`
- `AI_Mate.edif`
- `AI_Mate_stub.v`
- `ai7030_edif_top.v`
- `project_1.runs/impl_1/ai7030_edif_top.bit`
- 现有 SDI、HDMI、CMOS/DVP、AI_Mate、MIG 相关代码和 IP

### 2. 需要从原工程删除的文件

**没有。不要删除。**

USB 相机方案没有使用原模板的 DVP `cam_clk/cam_de/cam_vs/cam_rgb` 输入，
但保留这些文件不会影响 USB 相机。删除它们反而可能破坏现有顶层端口、
Block Design 或已经验证过的 bitstream。

### 3. 代码放置位置

把整个 `guobao_eyes_hh_hd_v1` 目录放到**板端 Linux 文件系统**：

```text
/home/root/guobao_eyes_hh_hd_v1/
```

它不是 Vivado 工程子目录。若只在本地保存一份开发备份，可放到任意不会被
Vivado 加入 `project_1.srcs` 的目录，例如：

```text
<workspace>/software/guobao_eyes_hh_hd_v1/
```

`software` 目录不在 `project_1.srcs` 中，Vivado 不会把它加入综合。

## 二、文件用途

| 文件或目录 | 是否必须上板 | 作用 |
|---|---:|---|
| `guobao_eyes/` | 是 | 相机取流、识别、跟踪、播报、串口上报 |
| `config.json` | 是 | 相机、模型、阈值、串口配置 |
| `database/fruit_db.json` | 是 | 水果名称、模型类别、旧串口类别 |
| `tools/` | 建议 | 安装、自检、训练、串口监视 |
| `systemd/` | 可选 | 开机自动启动服务 |
| `assets/voices/` | 可选 | 自定义固定语音；缺失时安装脚本生成 |
| `models/fruit_yolov8n.onnx` | 可选 | 训练后的正式识别模型 |
| `tests/` | 可选 | 离线自检，不参与板端推理 |
| `README.md`、`HARDWARE_AUDIT.md` | 可选 | 使用说明和硬件核对记录 |

## 三、按你们实际的 SD/PUSART 方式部署

经检查，当前 SD 镜像布局为：

```text
p1  FAT16  约 1 GiB   BOOT.bin、Image、dtb、uEnv.txt、U-BOOT
p2  ext4   约 26 GiB  Ubuntu rootfs
```

`BOOT.bin` 是 FSBL/U-Boot 启动链的一部分，不是 Python 程序容器。
**不要为了加入水果识别代码而替换 BOOT.bin。**

### 推荐方式：程序目录放在 FAT，rootfs 仅安装一次依赖

这种方式最符合“以后通过改 FAT 分区更新功能”的要求：

1. 以后更新代码，只替换 FAT 分区里的 `guobao_eyes_hh_hd_v1` 目录；
2. 板端 Python 直接运行该目录，不需要 SSH；
3. 第一次需要通过 PSUART 执行安装，把 OpenCV、音频和自启服务装到 rootfs；
4. 日志写入 rootfs 的 `/var/log/guobao`，不频繁写 FAT。

第一次操作如下。

#### 1. 电脑修改 FAT 分区

1. 关机、拔 SD 卡，用读卡器插 Windows。
2. 只打开约 1 GB 的 FAT 分区，不要格式化另一个 Linux 分区。
3. 确认该分区内有：

```text
BOOT.bin
Image
fmqlmp-verify.dtb
uEnv.txt
U-BOOT
```

4. 先把 `BOOT.bin` 和 `uEnv.txt` 复制到电脑备份。
5. 把整个 `guobao_eyes_hh_hd_v1` 文件夹复制到 FAT 分区根目录。

最终应为：

```text
FAT:\guobao_eyes_hh_hd_v1\guobao_eyes\
FAT:\guobao_eyes_hh_hd_v1\config.json
FAT:\guobao_eyes_hh_hd_v1\tools\install_from_sd.sh
...
```

不要改 `BOOT.bin`，不要改 `Image`、dtb 或 `uEnv.txt`。

#### 2. 连接 PSUART

1. 板上 PSUART/Mini-USB 接电脑。
2. 打开 MobaXterm、PuTTY 或串口助手。
3. 参数选择：`115200 bps`、`8 data bits`、`No parity`、`1 stop bit`、
   `No flow control`。
4. 开发板上电，等待进入 Ubuntu 登录提示。

#### 3. PSUART 中挂载 FAT

登录后执行：

```bash
lsblk -f
sudo mkdir -p /mnt/guobao_boot
sudo mount /dev/mmcblk0p1 /mnt/guobao_boot
ls /mnt/guobao_boot
```

应能看到 `BOOT.bin` 和 `guobao_eyes_hh_hd_v1`。

#### 4. 一次性安装依赖和自启

```bash
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo chmod +x tools/*.sh
sudo ./tools/install_from_sd.sh
```

该脚本只做以下事情：

- 检查 OpenCV/NumPy，已存在时不访问网络；
- 在 rootfs 创建 `/var/log/guobao`；
- 在 `/etc/systemd/system/guobao-eyes.service` 创建自启服务；
- 自启服务每次开机自动挂载 `/dev/mmcblk0p1` 到
  `/mnt/guobao_boot`；
- 程序本身仍从 SD 卡 FAT 目录运行。

它不会覆盖 `BOOT.bin`。

你们截图中的实际环境已经确认：

- OpenCV：可用；
- NumPy：可用；
- pyserial：未安装；
- espeak-ng：未安装；
- 板端当前无法解析软件源域名，因此不能在线 `apt`。

新版程序已经去掉 pyserial 依赖，PSUART 改用 Linux 自带的
`termios` 标准库；OpenCV 和 NumPy 已存在，所以核心识别与串口上报
可以完全离线运行。语音在缺少 `espeak-ng` 时自动跳过，不影响识别结果。

#### 5. 第一次手动检查

```bash
sudo systemctl stop guobao-eyes 2>/dev/null || true
lsusb
v4l2-ctl --list-devices
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo python3 -m guobao_eyes.app --source 0 --backend heuristic --port none
```

这里使用 `--port none`，识别日志会直接显示在 PSUART 终端，避免程序
同时抢占正在使用的控制台串口。

#### 6. 启用开机自动运行

```bash
sudo touch /mnt/guobao_boot/guobao_enable
sudo systemctl enable --now guobao-eyes
sudo systemctl status guobao-eyes
journalctl -u guobao-eyes -f
```

`guobao_enable` 是一个开关文件：

- FAT 根目录有它：开机自动启动水果识别；
- 删除或改名它：下次开机不启动，PSUART 保持正常登录控制台。

自动运行后程序会向 `/dev/ttyPS0` 输出
`GUOBAO_FRUIT {...}`。如果需要在电脑上停止观察、保留控制台，
可以直接重启并在下一轮开机前从 Windows 删除 FAT 根目录的
`guobao_enable`；也可以在启动前通过 PSUART 执行
`sudo systemctl stop guobao-eyes`。

#### 7. 以后更新水果识别代码

1. 开发板关机，拔 SD 卡。
2. Windows 打开 FAT 分区。
3. 备份旧 `guobao_eyes_hh_hd_v1` 目录。
4. 用新版本替换整个 `guobao_eyes_hh_hd_v1` 目录。
5. 插卡、上电。

开机服务会自动运行新代码。若依赖没有变化，就不需要再次通过
PSUART 登录，也不需要修改 `BOOT.bin` 或 rootfs。

如果新代码有问题，关机后在 Windows 删除 FAT 根目录的
`guobao_enable`，再上电即可通过 PSUART 登录排查。

## 四、备选部署方式：SSH 传输（本项目不需要）

### 1. 启动开发板并确认 IP

连接板端串口或显示器，执行：

```bash
ip addr
```

假设板端地址为 `<board-ip>`，登录用户为 `root`。请替换成实际地址。

### 2. 从 Windows 传输整个目录

在 Windows PowerShell 中执行：

```powershell
scp -r ".\guobao_eyes_hh_hd_v1" `
  root@<board-ip>:/home/root/
```

如果登录用户不是 `root`，替换成实际用户名。

### 3. 在板端安装

```bash
ssh root@<board-ip>
cd /home/root/guobao_eyes_hh_hd_v1
chmod +x tools/*.sh
sudo ./tools/install_on_board.sh
```

安装脚本会：

1. 检查 OpenCV、NumPy、V4L2；已存在时不访问网络；
2. 尝试安装 ONNX Runtime；
3. 生成三段固定中文 WAV；
4. 生成 systemd 服务，但不会立即启动；
5. 执行只读硬件自检。

### 4. 检查 USB 相机

```bash
lsusb
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video0 --list-formats-ext
```

能列出相机并出现 `/dev/video0` 后再运行程序。

### 5. 先无模型试跑

```bash
cd /home/root/guobao_eyes_hh_hd_v1
python3 -m guobao_eyes.app --source 0 --backend heuristic --disable-voice
```

画面和识别日志正常后，再打开语音：

```bash
python3 -m guobao_eyes.app --source 0 --backend heuristic
```

### 6. 识别确认后启用开机自启

```bash
sudo systemctl enable --now guobao-eyes
sudo systemctl status guobao-eyes
journalctl -u guobao-eyes -f
```

停止：

```bash
sudo systemctl stop guobao-eyes
sudo systemctl disable guobao-eyes
```

## 五、没有网络时用 U 盘部署

1. 将 `guobao_eyes_hh_hd_v1.zip` 复制到 FAT32 U 盘。
2. U 盘插入开发板，执行：

```bash
lsblk -f
sudo mkdir -p /mnt/usb
sudo mount /dev/sda1 /mnt/usb
cp /mnt/usb/guobao_eyes_hh_hd_v1.zip /home/root/
cd /home/root
python3 -m zipfile -e guobao_eyes_hh_hd_v1.zip .
```

如果 U 盘设备不是 `/dev/sda1`，以 `lsblk -f` 的实际结果替换。
解压后目录为：

```text
/home/root/guobao_eyes_hh_hd_v1/
```

你们当前镜像已经带有 OpenCV 和 NumPy，核心视觉可以离线运行。
新版程序已内置 Linux 原生串口实现，不再要求 `python3-serial`。
`espeak-ng` 缺失只影响语音，串口名称上报仍然正常。以后需要语音时，
可先恢复 DNS/联网，再执行：

```bash
sudo apt-get update
sudo apt-get install -y espeak-ng espeak-ng-data
sudo ./tools/install_from_sd.sh
```

也可以把真人录制的三条 WAV 放进 FAT 目录下的 `assets/voices/`，
这样完全不需要 `espeak-ng`。

## 六、bitstream 是否需要更新

本次功能不需要更新 bitstream。

如果当前 SD 卡启动的仍是旧版 bitstream，而你想使用刚生成的：

```text
project_1.runs/impl_1/ai7030_edif_top.bit
```

才需要把它复制到 SD 卡启动分区并重命名为：

```text
download.bit
```

这与 Python 应用无关。仅当确认现有启动镜像不是最新工程时才操作，
并且必须先备份原 `download.bit`。

## 七、串口配置

默认配置：

```json
{
  "protocol": {
    "format": "text",
    "port": "/dev/ttyPS0",
    "baud": 115200
  }
}
```

根据启动参数 `console=ttyPS0,115200n8`，板载 PSUART 在 Linux 中就是
`/dev/ttyPS0`。它是系统控制台，同时也可用于输出
`GUOBAO_FRUIT {...}` 识别结果。电脑端必须使用 115200 8N1。

先列出串口：

```bash
ls -l /dev/ttyUSB* /dev/ttyS* /dev/ttyPS*
```

如果以后另外接了 USB 转串口模块，也可把 `port` 改成 `/dev/ttyUSB0`
等实际设备。运行时覆盖：

```bash
python3 -m guobao_eyes.app --source 0 --port /dev/ttyUSB0
```

Windows 接收端：

```powershell
cd ".\guobao_eyes_hh_hd_v1"
python tools\monitor_serial.py COM7
```

## 八、什么时候才需要重新打开 Vivado

只有以后要新增以下硬件功能时才需要改 Vivado：

- 在 PL 中增加电机 PWM、编码器、舵机等 AXI 外设；
- 增加基于 PL 的视觉加速器；
- 接入 PL DDR；
- 修改 HDMI/SDI 数据通路；
- 修改板级引脚和时钟。

当前“USB 相机识别 + 语音 + 串口”功能不需要改 RTL，也不需要
`Generate Bitstream`。

