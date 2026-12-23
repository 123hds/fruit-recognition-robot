# PS_KEY/SW3 启停水果识别

## 可行性

- SW3 对应 `PS_KEY`、`PS_MIO47`、FPGA B19。
- 原理图中 SW3 接 1.8 V，`PS_KEY` 有 10 kΩ 下拉，因此按下为 1，松开为 0。
- 这是 PS 侧 GPIO，不需要修改 Vivado、bitstream 或 BOOT.bin。
- 当前设备树没有把 SW3 绑定为标准 gpio-keys 输入事件，因此使用 Linux
  GPIO sysfs 读取 MIO47。

## 放置脚本

把以下文件分别放到 SD 卡程序目录：

```text
/mnt/guobao_boot/guobao_eyes_hh_hd_v1/tools/start_on_ps_key.py
/mnt/guobao_boot/guobao_eyes_hh_hd_v1/tools/install_button_control.sh
/mnt/guobao_boot/guobao_eyes_hh_hd_v1/systemd/guobao-button.service
```

`BOOT.bin`、bitstream 和 Vivado 工程都不需要再修改。

## 先确认 GPIO

```bash
sudo -s
for d in /sys/bus/platform/devices/e0003*.gpio/gpio/gpiochip*; do
  echo "$d base=$(cat "$d/base")"
done
```

正常应看到 `e0003100.gpio` 对应的 gpiochip。

## 一次性启用按键控制

```bash
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo sh tools/install_button_control.sh
```

安装完成后，第一次按 SW3 打开摄像头和识别；再次按 SW3 关闭摄像头和
播报。以后每次开机都会自动进入等待按键状态，不需要再打开 MobaXterm。

## 手动测试（可选）

```bash
sudo systemctl stop guobao-button.service
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo python3 tools/start_on_ps_key.py --source 0 --backend heuristic
```

恢复后台运行：

```bash
sudo systemctl start guobao-button.service
```

## 使用 ONNX

把服务文件中的 `--backend heuristic` 改为 `--backend onnx`，然后重新执行：

```bash
cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
sudo sh tools/install_button_control.sh
```

## GPIO 检测失败时

先查看实际控制器：

```bash
ls -l /sys/bus/platform/devices/*.gpio/gpio/gpiochip*
for d in /sys/class/gpio/gpiochip*; do
  echo "$d base=$(cat "$d/base") label=$(cat "$d/label" 2>/dev/null)"
done
```

若 MIO47 不在 `e0003100.gpio` 的 offset 15，则按实际 `base` 和 offset
使用：

```bash
sudo python3 tools/start_on_ps_key.py --chip-device <控制器设备名> --offset <偏移>
```

也可以直接指定 Linux 全局 GPIO 编号：

```bash
sudo python3 tools/start_on_ps_key.py --gpio-number <GPIO编号>
```
