`timescale 1ns / 1ps

// FMQL30TAI -> Arduino Uno command and greeting UART bridge.
//
// PS software writes one ASCII or UTF-8 byte at 0x400C0380. The low eight
// data bits are queued and sent as 8N1 UART. The PL automatically sends a
// UTF-8 greeting once after reset:
//
//     Hello， arduino\r\n
//
// The comma in the greeting is the full-width Unicode comma. Its UTF-8 bytes
// are EF BC 8C.
//
// Command bytes accepted by the Arduino-side protocol:
//   'F' / "FORWARD\r\n" = forward
//   'L' / "LEFT\r\n"    = turn left
//   'R' / "RIGHT\r\n"   = turn right
//   'S' / "STOP\r\n"    = stop
//
// The output is connected to Arduino Uno R3 D2 (SoftwareSerial RX).

module fmql_arduino_uart_bridge #(
    parameter integer CLK_HZ                = 100_000_000,
    parameter integer BAUD                  = 19_200,
    parameter integer GREETING_DELAY_CYCLES = 100_000_000
) (
    input  wire        clk,
    input  wire        rst,        // active high
    input  wire [31:0] reg_awaddr,
    input  wire [31:0] reg_awdata,
    input  wire        reg_awvalid,
    input  wire        reg_awready,
    output reg         uart_tx
);

    // Round to the nearest integer divider. At 100 MHz and 19200 baud the
    // divider is 5208, giving 19201.23 baud (0.0064 % error).
    localparam integer BAUD_DIV =
        (CLK_HZ + (BAUD / 2)) / BAUD;

    localparam integer FIFO_DEPTH = 64;
    localparam integer FIFO_AW    = 6;
    localparam integer GREETING_LEN = 18;
    localparam [15:0] CMD_WORD = 16'h00E0; // 0x380 / 4

    reg [7:0] fifo_mem [0:FIFO_DEPTH-1];
    reg [FIFO_AW:0] wr_ptr;
    reg [FIFO_AW:0] rd_ptr;

    wire [FIFO_AW:0] fifo_count = wr_ptr - rd_ptr;
    wire             fifo_empty = (wr_ptr == rd_ptr);
    wire             fifo_full  = (fifo_count == FIFO_DEPTH);

    reg              awvalid_d;
    wire             command_write =
        reg_awvalid && reg_awready && !awvalid_d &&
        (reg_awaddr[17:2] == CMD_WORD);
    wire             fifo_write = command_write && !fifo_full;
    wire [7:0]       fifo_data  = fifo_mem[rd_ptr[FIFO_AW-1:0]];

    reg              boot_active;
    reg [4:0]        boot_index;
    reg [31:0]       boot_delay;

    reg              tx_busy;
    reg [7:0]        tx_data;
    reg [3:0]        tx_bit_index;
    reg [15:0]       baud_count;

    function [7:0] greeting_byte;
        input [4:0] index;
        begin
            case (index)
                5'd0:  greeting_byte = 8'h48; // H
                5'd1:  greeting_byte = 8'h65; // e
                5'd2:  greeting_byte = 8'h6C; // l
                5'd3:  greeting_byte = 8'h6C; // l
                5'd4:  greeting_byte = 8'h6F; // o
                5'd5:  greeting_byte = 8'hEF; // UTF-8 full-width comma
                5'd6:  greeting_byte = 8'hBC;
                5'd7:  greeting_byte = 8'h8C;
                5'd8:  greeting_byte = 8'h20; // space
                5'd9:  greeting_byte = 8'h61; // a
                5'd10: greeting_byte = 8'h72; // r
                5'd11: greeting_byte = 8'h64; // d
                5'd12: greeting_byte = 8'h75; // u
                5'd13: greeting_byte = 8'h69; // i
                5'd14: greeting_byte = 8'h6E; // n
                5'd15: greeting_byte = 8'h6F; // o
                5'd16: greeting_byte = 8'h0D; // CR
                5'd17: greeting_byte = 8'h0A; // LF
                default: greeting_byte = 8'h00;
            endcase
        end
    endfunction

    wire boot_ready =
        boot_active && (boot_delay >= GREETING_DELAY_CYCLES);
    wire send_greeting = !tx_busy && boot_ready;
    wire send_command  = !tx_busy && !boot_active && !fifo_empty;

    // 8N1 transmitter:
    // bit_index 0 = start, 1..8 = data LSB first, 9 = stop.
    always @(*) begin
        if (!tx_busy) begin
            uart_tx = 1'b1;
        end else begin
            case (tx_bit_index)
                4'd0:    uart_tx = 1'b0;
                4'd1:    uart_tx = tx_data[0];
                4'd2:    uart_tx = tx_data[1];
                4'd3:    uart_tx = tx_data[2];
                4'd4:    uart_tx = tx_data[3];
                4'd5:    uart_tx = tx_data[4];
                4'd6:    uart_tx = tx_data[5];
                4'd7:    uart_tx = tx_data[6];
                4'd8:    uart_tx = tx_data[7];
                default: uart_tx = 1'b1;
            endcase
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            wr_ptr       <= {(FIFO_AW+1){1'b0}};
            rd_ptr       <= {(FIFO_AW+1){1'b0}};
            awvalid_d    <= 1'b0;
            boot_active  <= 1'b1;
            boot_index   <= 5'd0;
            boot_delay   <= 32'd0;
            tx_busy      <= 1'b0;
            tx_data      <= 8'd0;
            tx_bit_index <= 4'd0;
            baud_count   <= 16'd0;
        end else begin
            awvalid_d <= reg_awvalid;

            if (boot_active && (boot_delay < GREETING_DELAY_CYCLES)) begin
                boot_delay <= boot_delay + 32'd1;
            end

            if (fifo_write) begin
                fifo_mem[wr_ptr[FIFO_AW-1:0]] <= reg_awdata[7:0];
                wr_ptr <= wr_ptr + {{FIFO_AW{1'b0}}, 1'b1};
            end

            if (!tx_busy) begin
                baud_count   <= 16'd0;
                tx_bit_index <= 4'd0;

                if (boot_ready) begin
                    tx_data     <= greeting_byte(boot_index);
                    tx_busy     <= 1'b1;
                    boot_index  <= boot_index + 5'd1;
                    if (boot_index == (GREETING_LEN - 1)) begin
                        boot_active <= 1'b0;
                    end
                end else if (!boot_active && !fifo_empty) begin
                    tx_data <= fifo_data;
                    tx_busy <= 1'b1;
                    rd_ptr  <= rd_ptr + {{FIFO_AW{1'b0}}, 1'b1};
                end
            end else if (baud_count >= (BAUD_DIV - 1)) begin
                baud_count <= 16'd0;
                if (tx_bit_index == 4'd9) begin
                    tx_bit_index <= 4'd0;
                    tx_busy      <= 1'b0;
                end else begin
                    tx_bit_index <= tx_bit_index + 4'd1;
                end
            end else begin
                baud_count <= baud_count + 16'd1;
            end
        end
    end

    // Synthesis-time sanity checks.
    // synopsys translate_off
    initial begin
        if (BAUD_DIV < 1 || BAUD_DIV > 65535) begin
            $display("ERROR: invalid UART BAUD_DIV=%0d", BAUD_DIV);
            $finish;
        end
        if (GREETING_DELAY_CYCLES < 1) begin
            $display("ERROR: GREETING_DELAY_CYCLES must be positive");
            $finish;
        end
    end
    // synopsys translate_on

endmodule
