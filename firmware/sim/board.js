// The ADC bridge board around an emulated RP2040 (rp2040js). It runs the compiled Pico firmware and simulates the PC and the display. Sync signals toggle GPIO pins on the clock of the emulator, and the ADC pins read fixed voltages. A simulated display on I2C1 sends ACK to DDC/CI writes and supplies an EDID.

import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { ConsoleLogger, LogLevel, Simulator, USBCDC } from 'rp2040js';

export const ELF = new URL('../pico/target/thumbv6m-none-eabi/release/adc-bridge-pico', import.meta.url);
// The RP2040 boot ROM (revision B2) from Raspberry Pi, from https://github.com/raspberrypi/pico-bootrom-rp2040/releases/tag/b2 ; not in git. The firmware calls functions in it (for example the floating-point routines of the ROM), as on the real chip.
export const BOOTROM = new URL('./b2.elf', import.meta.url);

export const WAKE = [0x51, 0x84, 0x03, 0xd6, 0x00, 0x01, 0x6f];
export const SOFT_OFF = [0x51, 0x84, 0x03, 0xd6, 0x00, 0x04, 0x6a];

const PIN = { hsync: 7, vsync: 8, monEn: 9, front: 11, ledGreen: 13, ledAmber: 14, wake: 15 };
const ADC = { host5v: 0, vin: 1 }; // GP26, GP27
const FLASH_START = 0x10000000;
const FLASH_SIZE = 2 * 1024 * 1024;
const CYCLE_NANOS = 1e9 / 125e6; // 125 MHz
const PAD_RESET = 0x56; // RP2040 PADS_BANK0 GPIOx reset value

const ROM_SIZE = 16 * 1024;

/** Copies an ELF's loadable segments whose load address is in [start, start + size). */
function loadElf(path, memory, start, size) {
  const elf = readFileSync(path);
  const phoff = elf.readUInt32LE(0x1c);
  const phentsize = elf.readUInt16LE(0x2a);
  const phnum = elf.readUInt16LE(0x2c);
  for (let i = 0; i < phnum; i++) {
    const ph = phoff + i * phentsize;
    const type = elf.readUInt32LE(ph);
    const offset = elf.readUInt32LE(ph + 4);
    const paddr = elf.readUInt32LE(ph + 12);
    const filesz = elf.readUInt32LE(ph + 16);
    if (type === 1 && filesz > 0 && paddr >= start && paddr < start + size) {
      memory.set(elf.subarray(offset, offset + filesz), paddr - start);
    }
  }
}

function loadBootrom(mcu) {
  if (!existsSync(BOOTROM)) {
    throw new Error(`boot ROM missing: put b2.elf from pico-bootrom-rp2040 at ${fileURLToPath(BOOTROM)}`);
  }
  const rom = new Uint8Array(ROM_SIZE);
  loadElf(BOOTROM, rom, 0, ROM_SIZE);
  mcu.loadBootrom(new Uint32Array(rom.buffer));
}

/** A square wave on a GPIO input, driven by the emulator's clock (0 Hz = held low). */
class SquareWave {
  constructor(mcu, pin) {
    this.pin = mcu.gpio[pin];
    this.level = false;
    this.halfPeriodNanos = 0;
    this.alarm = mcu.clock.createAlarm(() => this.toggle());
  }

  set hz(hz) {
    this.alarm.cancel();
    this.level = false;
    this.pin.setInputValue(false);
    this.halfPeriodNanos = hz > 0 ? 1e9 / hz / 2 : 0;
    if (this.halfPeriodNanos) {
      this.alarm.schedule(this.halfPeriodNanos);
    }
  }

  toggle() {
    this.level = !this.level;
    this.pin.setInputValue(this.level);
    this.alarm.schedule(this.halfPeriodNanos);
  }
}

/** The display on the DDC bus: answers at 0x37 (DDC/CI) and 0x50 (EDID) while it has 24 V. */
class Display {
  constructor(board, i2c) {
    this.board = board;
    this.answers = true;
    this.on = false;
    this.packets = []; // every DDC/CI write the display ACKed, as byte arrays
    this.edid = new Uint8Array(128);
    let addr = 0;
    let bytes = [];
    let pointer = 0;
    i2c.onStart = () => i2c.completeStart();
    i2c.onConnect = (address) => {
      addr = address;
      bytes = [];
      i2c.completeConnect(this.listening(address));
    };
    i2c.onWriteByte = (value) => {
      bytes.push(value);
      if (addr === 0x50 && bytes.length === 1) {
        pointer = value;
      }
      i2c.completeWrite(true);
    };
    i2c.onReadByte = () => {
      i2c.completeRead(this.edid[pointer++ & 0x7f]);
    };
    i2c.onStop = () => {
      if (addr === 0x37 && bytes.length) {
        this.packets.push(bytes);
        if (sameBytes(bytes, WAKE)) this.on = true;
        if (sameBytes(bytes, SOFT_OFF)) this.on = false;
      }
      bytes = [];
      i2c.completeStop();
    };
  }

  listening(address) {
    return this.board.displayPowered && this.answers && (address === 0x37 || address === 0x50);
  }

  count(packet) {
    return this.packets.filter((p) => sameBytes(p, packet)).length;
  }
}

const EP0_OUT_BUFFER_CONTROL = 0x84; // USB DPRAM, 8 bytes per endpoint
const BUF_CTRL_AVAILABLE = 1 << 10;

/**
 * On the RP2040, an OUT buffer that the device marks AVAILABLE keeps that mark until the host sends a packet into it. rp2040js (1.4.0) clears the flag immediately. The Embassy USB driver reads this as "packet received". Thus its CDC receive loop runs continuously, never yields, and stops the executor.
 * While the host has nothing to send, put the flag back as the silicon would leave it.
 */
function keepOutBuffersArmed(mcu, cdc) {
  const usb = mcu.usbCtrl;
  const read = usb.onEndpointRead;
  usb.onEndpointRead = (endpoint, size) => {
    if (endpoint === cdc.outEndpoint && cdc.txFIFO.itemCount === 0) {
      const reg = EP0_OUT_BUFFER_CONTROL + endpoint * 8;
      const view = mcu.usbDPRAMView;
      view.setUint32(reg, view.getUint32(reg, true) | BUF_CTRL_AVAILABLE, true);
      return;
    }
    read(endpoint, size);
  };
}

/**
 * rp2040js (1.4.0 to 1.4.1, and main in Oct 2026) ignores PWM input edges with `if (this.gpioDirection && 1 << index) return;` (src/peripherals/pwm.ts). The code has `&&` where `&` is correct. Thus, while a PWM pin is an output, no B-input edge gets to the counter, and the H sync counter stays at zero.
 * This is the same method with the bit test it intends.
 */
function fixPwmInput(mcu) {
  const pwm = mcu.pwm;
  pwm.gpioOnInput = (index) => {
    if (pwm.gpioDirection & (1 << index)) {
      return;
    }
    for (const channel of pwm.channels) {
      if (channel.pinB1 === index || channel.pinB2 === index) {
        channel.gpioBChanged();
      }
    }
  };
}

const I2C_RAW_TX_EMPTY = 1 << 4;

/**
 * On a NACK, the I2C block of the RP2040 aborts and flushes the TX FIFO, and thus sets TX_EMPTY. rp2040js (1.4.0) flushes the FIFO, but it does not set TX_EMPTY if the abort occurs before the block took a command from the FIFO. The Embassy blocking write waits for TX_EMPTY after each byte. Thus each NACK stops the firmware in the emulator.
 * Raise it after the abort, as the empty FIFO would.
 */
function fixI2cAbort(i2c) {
  const abort = i2c.abort.bind(i2c);
  i2c.abort = (reason) => {
    abort(reason);
    i2c.setInterrupts(I2C_RAW_TX_EMPTY);
  };
}

function sameBytes(a, b) {
  return a.length === b.length && a.every((v, i) => v === b[i]);
}

export class Board {
  constructor() {
    this.sim = new Simulator();
    this.mcu = this.sim.rp2040;
    this.mcu.logger = new ConsoleLogger(LogLevel.Error);
    loadBootrom(this.mcu);
    loadElf(ELF, this.mcu.flash, FLASH_START, FLASH_SIZE);
    this.mcu.core.PC = FLASH_START; // second-stage bootloader, as after the boot ROM

    this.hsync = new SquareWave(this.mcu, PIN.hsync);
    this.vsync = new SquareWave(this.mcu, PIN.vsync);
    this.display = new Display(this, this.mcu.i2c[1]);
    this.mcu.gpio[PIN.front].setInputValue(true); // external pull-up: released
    this.mcu.gpio[PIN.wake].setInputValue(true);
    this.vin = 24.0;
    this.host5v = false;

    this.log = '';
    this.usb = new USBCDC(this.mcu.usbCtrl);
    this.usb.onSerialData = (data) => {
      this.log += Buffer.from(data).toString('utf8');
    };
    keepOutBuffersArmed(this.mcu, this.usb);
    fixPwmInput(this.mcu);
    fixI2cAbort(this.mcu.i2c[1]);
    // rp2040js resets the GPIO pads to 0x36 (input enable off). The RP2040 datasheet gives 0x56 as the reset value for PADS_BANK0 GPIOx (IE on, 4 mA, pull-down, Schmitt). Embassy needs IE on for the PWM input pin. Without this line, the H sync counter never sees an edge.
    for (const pin of this.mcu.gpio) {
      pin.padValue = PAD_RESET;
    }
  }

  /** 24 V input through 100k/10k, host +5 V through 10k/15k, as 12-bit ADC readings. */
  set vin(volts) {
    this.mcu.adc.channelValues[ADC.vin] = toAdc(volts / 11);
  }

  set host5v(on) {
    this.mcu.adc.channelValues[ADC.host5v] = toAdc(on ? (5 * 15) / 25 : 0);
  }

  get displayPowered() {
    return this.mcu.gpio[PIN.monEn].outputValue;
  }

  get greenLed() {
    return this.mcu.gpio[PIN.ledGreen].outputValue;
  }

  get seconds() {
    return this.mcu.clock.nanos / 1e9;
  }

  /** Runs the firmware for `seconds` of emulated time. */
  run(seconds) {
    const { core, clock } = this.mcu;
    const end = clock.nanos + seconds * 1e9;
    while (clock.nanos < end) {
      if (core.waiting) {
        const next = clock.nanosToNextAlarm;
        clock.tick(next > 0 ? Math.min(next, end - clock.nanos) : end - clock.nanos);
      } else {
        clock.tick(core.executeInstruction() * CYCLE_NANOS);
      }
    }
  }

  /** Runs until `predicate()` holds, checking every 10 ms; false if `seconds` pass first. */
  runUntil(predicate, seconds) {
    const end = this.seconds + seconds;
    while (this.seconds < end) {
      if (predicate()) return true;
      this.run(0.01);
    }
    return predicate();
  }
}

function toAdc(volts) {
  return Math.round((Math.min(volts, 3.3) / 3.3) * 4095);
}
