# 现有工程硬件核对记录

本文件记录生成代码时实际读取到的工程信息，避免把开发板型号、摄像头接口
或时钟当成猜测值。

## 1. Vivado 工程

| 项目 | 实际值 | 来源 |
|---|---|---|
| 工程文件 | `project_1.xpr` | 原始 Vivado 工程（私有基础工程未随仓库分发） |
| 器件 | `xc7z030ffg676-2` | `.xpr` 的 `Part` |
| Vivado 版本 | 2018.3 | `.xpr` 头与运行中的进程 |
| 顶层 | `ai7030_edif_top` | 实现报告 |
| bitstream | `project_1.runs\impl_1\ai7030_edif_top.bit` | 实现输出 |
| bitstream 大小 | 5,980,025 B | 文件系统 |
| PS/PL 参考工程 | `fpai_demo_fpga` | 原始 `.xpr` 引用，未随仓库分发 |
| SD 启动镜像 | `Image` | 原始 SD 备份中的启动文件，未随仓库分发 |
| 设备树 | `fmqlmp-verify.dtb` | 原始 SD 备份中的设备树，未随仓库分发 |

该工程是厂商 AI7030 参考设计，包含：

- Zynq PS7、1 GB DDR3（32-bit，1066F）；
- PL 侧 64-bit DDR3 MIG；
- AI_Mate 加速 IP 与 SDI/HDMI 视频链路；
- 原模板的 DVP 摄像头输入 `cam_clk/cam_de/cam_vs/cam_rgb`；
- PS FCLK0 50 MHz，PL 使用后的实现报告中 Slice LUT 45.71%、
  Block RAM 59.06%、MMCM 100%。

本次只新增 PS Linux 端视觉应用，不重新布局已经接近满占用率的 MMCM 设计。

## 2. 摄像头接口

公开检索结果将 `HH-HD-V1` 对应到“芙号 4K 高清 USB 工业相机”，
商品页为 [京东商品 100365491314](https://ic-item.jd.com/100365491314.html)。
因此其接口是 USB/UVC，而不是 24-bit DVP。现有模板的 `cam_*` 信号不能
直接连接该相机。

正确的数据路径是：

```text
HH-HD-V1 USB 相机
  → Zynq PS USB Host
  → Linux UVC (/dev/video0)
  → OpenCV MJPG 1920×1080 取流
  → 640×640 ONNX 或 HSV 后端
  → 中文语音 + 串口
```

## 3. Linux 运行时核对

只读扫描 `fmqlmp-verify.dtb` 可看到：

```text
usb@e0045000
usb@e0046000
fmqlmp,dwc2-usb
usb0_phy / usb1_phy
usb-nop-xceiv
```

只读扫描原始 SD 备份中的 `Image` 可看到已包含：

```text
uvcvideo
usb-storage
v4l2-core / videobuf2-v4l2
snd_usb_audio
```

这说明板端内核已经具备 USB 摄像头、USB 存储和 USB 音频支持。
插上相机后直接执行本项目的 `tools/check_hardware.sh` 即可确认设备节点。

进一步解析 dtb 的节点属性得到：

```text
/amba-apu@0/usb@e0045000
  compatible = fmqlmp,dwc2-usb, snps,dwc2
  status     = okay
  dr_mode    = otg

/amba-apu@0/usbphy0
  compatible = usb-nop-xceiv
  status     = okay

/amba-apu@0/usb@e0046000
  status     = disabled
```

即第一路 USB 控制器及其 PHY 已启用，`otg` 模式下由板上 USB ID/接口连接
决定 Host 角色。开发板的 USB Host 口接地 ID 后按 Host 工作。上电后以
`lsusb` 和 `v4l2-ctl --list-devices` 的枚举结果为准。

## 4. 为什么没有改 `project1`

1. 相机是 USB 外设，数据不经过 PL 的 DVP 或 SDI 接收器；
2. 当前 bitstream 已成功实现，且 MMCM 已用满、Slice 使用率约 46%；
3. USB 相机可直接在 PS Linux 使用，不需要占用额外 PL 资源；
4. 无需重生成 `.xsa`、FSBL、设备树或启动镜像；
5. 保留现有 SDI/HDMI/AI_Mate 链路，后续想在该链路增加别的功能仍然可用。

如果最终板卡启动后 `lsusb` 看不到相机，应先确认使用的是板上的 USB Host
口、线缆为数据线，并用另一只 U 盘验证 Host 口供电和枚举，而不应先改
FPGA RTL。

