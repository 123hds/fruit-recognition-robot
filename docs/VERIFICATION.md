# 仓库级验证记录

本文件只记录本次整理可以重新核对的结果；硬件实测以原始工程报告和交付材料
中的说明为依据，不把静态材料推断成现场测试数据。

## 1. 板端应用离线测试

测试环境：

- Windows
- Python 3.12.7
- 执行目录：`board_app/`
- 命令：`python -m unittest discover -s tests -v`

结果：

```text
Ran 10 tests in 0.004s
OK (skipped=1)
```

通过项覆盖：

- 水果数据库目标、别名和语音文件路径
- CRC16-MODBUS 参考值
- 二进制帧头、长度和旧协议 22 字节负载
- 多帧确认、去重和再次出现逻辑
- 中文识别事件 JSON 序列化与上报

跳过项为 `test_demo_frames_are_detected`：当前 Windows 测试环境没有安装
`cv2`，测试按设计自动跳过。因此本次没有在整理电脑上重新执行 OpenCV 图像
检测；原始板端交付说明记录 Ubuntu 20.04 开发板已带 OpenCV/NumPy。

## 2. SD 卡交付包完整性

- 原始目录 `guobao_eyes_hh_hd_v1` 共 56 个文件，约 649 KB。
- 仓库保留全部源码、配置、脚本、测试、文档和 5 个 WAV，共 46 个有意义的
  板端文件；仅排除可由 Python 自动生成的 `__pycache__/*.pyc`。
- 未发现密码、令牌、私钥或账号凭据；部署文档中的本机路径和示例局域网
  地址已在公开版本中脱敏。
- `models/` 只有说明文件，没有训练后的 ONNX/PT 权重；`dataset/` 未随包提供。

## 3. FPGA 控制模块

- 发布的两个 RTL 文件与原工程对应源文件在去除注释和空白后逐字符一致。
- 原始 Vivado 2018.3 工程目标为 `xc7z030ffg676-2`，实现报告显示生成了
  `ai7030_edif_top.bit`。
- 布局 I/O 报告证明 UART 的 `motor_uart_tx` 以 `LVCMOS33` 固定在 `AB12`
  并进入该次比特流；报告中不存在两路舵机端口。
- 时序报告显示 WNS 0.000 ns、WHS 0.029 ns，但 WPWS -0.409 ns，仍有
  2 个最小脉宽违例端点，因此不能写成“时序完全收敛”。
- UART 与舵机参考约束都占用 `AB12`，联合集成前需要改引脚并重跑 DRC。

更具体的报告字段和集成检查项见
[`fpga_control/docs/verification.md`](../fpga_control/docs/verification.md)。

## 4. 未包含或未证实的内容

- 未包含厂商标识 AI_Mate/AI7030 基础工程、专有 EDIF/IP、DDR/HDMI/SDI 源码。
- 未包含 SD 卡中的 `BOOT.bin`、Linux `Image`、dtb、rootfs 或完整启动镜像。
- 未包含水果数据集、训练权重、现场图片/视频、串口抓包或示波器波形。
- 未在仓库中声明现场识别准确率、端到端延迟、帧率或整机功耗；这些指标需要
  可复现实验记录后才能写入项目成果。
