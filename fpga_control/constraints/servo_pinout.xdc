# MG996R dual-axis gimbal reference constraints
# Board: FMQL30TAI / WuJing Lite / xc7z030ffg676-2
# Header: J17, 2x14, 2.54 mm
#
# WARNING:
# These are reference constraints for the standalone servo controller.
# servo_tilt_pwm uses AB12, while the final UART reference constraint also uses
# AB12 for motor_uart_tx. Before combining both peripherals, move one signal to
# a free board pin, regenerate the bitstream, and review the I/O and DRC reports.
#
# Both servo outputs are asynchronous PWM signals and use LVCMOS33 in the
# original bank configuration. Servos require an independent 5 V supply and a
# common ground with the FPGA.

set_property PACKAGE_PIN Y12 [get_ports servo_pan_pwm]
set_property IOSTANDARD LVCMOS33 [get_ports servo_pan_pwm]
set_property DRIVE 8 [get_ports servo_pan_pwm]
set_property SLEW SLOW [get_ports servo_pan_pwm]

set_property PACKAGE_PIN AB12 [get_ports servo_tilt_pwm]
set_property IOSTANDARD LVCMOS33 [get_ports servo_tilt_pwm]
set_property DRIVE 8 [get_ports servo_tilt_pwm]
set_property SLEW SLOW [get_ports servo_tilt_pwm]

set_false_path -to [get_ports servo_pan_pwm]
set_false_path -to [get_ports servo_tilt_pwm]
