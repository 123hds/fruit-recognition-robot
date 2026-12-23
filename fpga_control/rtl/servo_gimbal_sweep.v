`timescale 1ns / 1ps

//==============================================================================
// 双路 MG996R 舵机云台扫描控制器
//------------------------------------------------------------------------------
// clk : 50 MHz 时钟（Zynq PS FCLK_CLK0 或其他同频时钟）
// rst : 高电平有效同步复位
//
// pan_pwm  : 水平轴，50 Hz PWM，脉宽 500~2500 us，约 180 度
// tilt_pwm : 俯仰轴，50 Hz PWM，脉宽 1000~2000 us，约 90 度
//
// 两路舵机均由独立 5 V 电源供电，并与 FPGA 共地。
// 引脚映射请查看 constraints/servo_pinout.xdc；该约束为原始参考约束，
// 与其他外设共同集成前需要重新检查引脚冲突。
//==============================================================================
module servo_gimbal_sweep #(
    parameter integer CLK_HZ                = 50_000_000,
    parameter integer PWM_PERIOD_US         = 20_000,
    parameter integer PAN_MIN_US            = 500,
    parameter integer PAN_MAX_US            = 2_500,
    parameter integer TILT_MIN_US           = 1_000,
    parameter integer TILT_MAX_US           = 2_000,
    parameter integer PAN_STEP_US           = 10,
    parameter integer TILT_STEP_US          = 10,
    parameter integer PAN_STEP_INTERVAL_US  = 20_000,
    parameter integer TILT_STEP_INTERVAL_US = 30_000,
    parameter integer STARTUP_HOLD_MS       = 500
) (
    input  wire clk,
    input  wire rst,
    output wire pan_pwm,
    output wire tilt_pwm
);

    localparam integer CYCLES_PER_US = CLK_HZ / 1_000_000;

    localparam integer PERIOD_COUNTS = CYCLES_PER_US * PWM_PERIOD_US;
    localparam integer PAN_MIN       = CYCLES_PER_US * PAN_MIN_US;
    localparam integer PAN_MAX       = CYCLES_PER_US * PAN_MAX_US;
    localparam integer TILT_MIN      = CYCLES_PER_US * TILT_MIN_US;
    localparam integer TILT_MAX      = CYCLES_PER_US * TILT_MAX_US;
    localparam integer PAN_MID       = (PAN_MIN + PAN_MAX) / 2;
    localparam integer TILT_MID      = (TILT_MIN + TILT_MAX) / 2;
    localparam integer PAN_STEP      = CYCLES_PER_US * PAN_STEP_US;
    localparam integer TILT_STEP     = CYCLES_PER_US * TILT_STEP_US;
    localparam integer PAN_TICK      = CYCLES_PER_US * PAN_STEP_INTERVAL_US;
    localparam integer TILT_TICK     = CYCLES_PER_US * TILT_STEP_INTERVAL_US;
    localparam integer HOLD_COUNTS   = (CLK_HZ / 1_000) * STARTUP_HOLD_MS;

    reg [31:0] pwm_cnt;
    reg [31:0] pan_pulse;
    reg [31:0] tilt_pulse;
    reg [31:0] pan_tick_cnt;
    reg [31:0] tilt_tick_cnt;
    reg [31:0] hold_cnt;
    reg        pan_up;
    reg        tilt_up;
    reg        startup_hold;

    // 两路 PWM 共用严格的 20 ms 周期，即 50 Hz。
    always @(posedge clk) begin
        if (rst) begin
            pwm_cnt <= 32'd0;
        end else if (pwm_cnt >= PERIOD_COUNTS - 1) begin
            pwm_cnt <= 32'd0;
        end else begin
            pwm_cnt <= pwm_cnt + 32'd1;
        end
    end

    // 上电后保持 500 ms，期间两轴停在各自中点位置。
    always @(posedge clk) begin
        if (rst) begin
            hold_cnt     <= 32'd0;
            startup_hold <= 1'b1;
        end else if (startup_hold && (hold_cnt >= HOLD_COUNTS - 1)) begin
            startup_hold <= 1'b0;
        end else if (startup_hold) begin
            hold_cnt <= hold_cnt + 32'd1;
        end
    end

    // 水平轴：500 -> 2500 -> 500 us，每 20 ms 步进 10 us。
    always @(posedge clk) begin
        if (rst || startup_hold) begin
            pan_pulse    <= PAN_MID;
            pan_tick_cnt <= 32'd0;
            pan_up       <= 1'b1;
        end else if (pan_tick_cnt >= PAN_TICK - 1) begin
            pan_tick_cnt <= 32'd0;
            if (pan_up) begin
                if (pan_pulse + PAN_STEP >= PAN_MAX) begin
                    pan_pulse <= PAN_MAX;
                    pan_up    <= 1'b0;
                end else begin
                    pan_pulse <= pan_pulse + PAN_STEP;
                end
            end else begin
                if (pan_pulse <= PAN_MIN + PAN_STEP) begin
                    pan_pulse <= PAN_MIN;
                    pan_up    <= 1'b1;
                end else begin
                    pan_pulse <= pan_pulse - PAN_STEP;
                end
            end
        end else begin
            pan_tick_cnt <= pan_tick_cnt + 32'd1;
        end
    end

    // 俯仰轴：1000 -> 2000 -> 1000 us，每 30 ms 步进 10 us。
    always @(posedge clk) begin
        if (rst || startup_hold) begin
            tilt_pulse    <= TILT_MID;
            tilt_tick_cnt <= 32'd0;
            tilt_up       <= 1'b1;
        end else if (tilt_tick_cnt >= TILT_TICK - 1) begin
            tilt_tick_cnt <= 32'd0;
            if (tilt_up) begin
                if (tilt_pulse + TILT_STEP >= TILT_MAX) begin
                    tilt_pulse <= TILT_MAX;
                    tilt_up    <= 1'b0;
                end else begin
                    tilt_pulse <= tilt_pulse + TILT_STEP;
                end
            end else begin
                if (tilt_pulse <= TILT_MIN + TILT_STEP) begin
                    tilt_pulse <= TILT_MIN;
                    tilt_up    <= 1'b1;
                end else begin
                    tilt_pulse <= tilt_pulse - TILT_STEP;
                end
            end
        end else begin
            tilt_tick_cnt <= tilt_tick_cnt + 32'd1;
        end
    end

    assign pan_pwm  = (pwm_cnt < pan_pulse);
    assign tilt_pwm = (pwm_cnt < tilt_pulse);

endmodule
