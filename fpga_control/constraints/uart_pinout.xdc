# FMQL30TAI / WuJing Lite / xc7z030ffg676-2
#
# UART TX goes to Arduino Uno R3 D2 (SoftwareSerial RX).
# This link is intentionally one-way.
#
# Reference constraint from the generated bitstream build: motor_uart_tx is
# fixed to package pin AB12. The servo reference constraint also selects AB12
# for servo_tilt_pwm. Do not add both constraints unchanged to one design.

set_property PACKAGE_PIN AB12 [get_ports motor_uart_tx]
set_property IOSTANDARD LVCMOS33 [get_ports motor_uart_tx]
set_property DRIVE 8 [get_ports motor_uart_tx]
set_property SLEW SLOW [get_ports motor_uart_tx]

# The Arduino UART receiver is asynchronous, so this output is a clock-domain
# boundary. Internal UART registers remain timed at 100 MHz.
set_false_path -to [get_ports motor_uart_tx]
