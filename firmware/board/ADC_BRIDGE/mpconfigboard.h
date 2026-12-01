// ADC bridge: RP2040, W25Q16JV (2 MB) and a 12 MHz crystal, the same as a Raspberry Pi Pico.
// The board has no USB connection to the RP2040, so the REPL runs on UART0 (GP0 = TX,
// GP1 = RX, header J6) at the Pico SDK default of 115200 baud, and USB is left off.
#define MICROPY_HW_BOARD_NAME                   "ADC bridge"
#define MICROPY_HW_ENABLE_UART_REPL             (1)
#define MICROPY_HW_ENABLE_USBDEV                (0)
