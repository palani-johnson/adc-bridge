// Smoke tests of the compiled Pico firmware in the rp2040js emulator. They check the pin map, the PWM sync counter, the ADC scaling and the DDC/CI writes from outside, through GPIO and I2C.
// core/tests tests the logic. These tests do not check the USB log, because the USB host is the least accurate part of the emulator (see board.js). Build first; `just firmware sim` does both.

import assert from 'node:assert/strict';
import test from 'node:test';
import { Board, SOFT_OFF, WAKE } from './board.js';

const H_IN_WINDOW_HZ = 81_250; // 1600x1200@65
const V_HZ = 65;
const WAKE_RETRIES = 5;

test('host +5 V powers the display; in-window sync wakes it with five DDC/CI writes', () => {
  const b = new Board();
  b.host5v = true;
  assert.ok(b.runUntil(() => b.displayPowered, 3), 'MON_EN (GP9) never went high');

  b.hsync.hz = H_IN_WINDOW_HZ;
  b.vsync.hz = V_HZ;
  const woke = b.runUntil(() => b.display.count(WAKE) === WAKE_RETRIES && b.greenLed, 20);
  assert.ok(woke, `wakes ${b.display.count(WAKE)}/${WAKE_RETRIES}, green LED ${b.greenLed}`);
  assert.ok(b.display.on);
  assert.equal(b.display.packets.length, WAKE_RETRIES); // nothing but wake packets

  b.run(10);
  assert.equal(b.display.count(WAKE), WAKE_RETRIES, 'no more writes once woken');
});

test('sync loss sends one soft-off and keeps 24 V; sync back wakes again', () => {
  const b = new Board();
  b.host5v = true;
  b.hsync.hz = H_IN_WINDOW_HZ;
  assert.ok(b.runUntil(() => b.display.count(WAKE) === WAKE_RETRIES, 25));

  b.hsync.hz = 0;
  assert.ok(b.runUntil(() => b.display.count(SOFT_OFF) === 1, 5), 'no soft-off after sync loss');
  b.run(5);
  assert.equal(b.display.count(SOFT_OFF), 1, 'soft-off is sent once');
  assert.ok(b.displayPowered, '24 V stays on');

  b.hsync.hz = H_IN_WINDOW_HZ;
  assert.ok(b.runUntil(() => b.display.count(WAKE) === 2 * WAKE_RETRIES, 15));
});

test('a display that never ACKs leaves the bridge in FAULT (amber flashing), not hung', () => {
  const b = new Board();
  b.host5v = true;
  b.display.answers = false;
  b.hsync.hz = H_IN_WINDOW_HZ;
  b.run(16); // settle 2 s + five attempts 2 s apart, each NACKed three times
  let amberOn = 0;
  for (let i = 0; i < 20; i++) {
    b.run(0.1);
    amberOn += b.mcu.gpio[14].outputValue ? 1 : 0;
  }
  assert.ok(amberOn >= 8 && amberOn <= 12, `amber on ${amberOn}/20 steps, expected a fast flash`);
  assert.ok(!b.greenLed);
  assert.equal(b.display.packets.length, 0);
});

test('out-of-window sync powers the display but sends nothing', () => {
  const b = new Board();
  b.hsync.hz = 48_363; // 1024x768@60: the CRT cannot sync it
  assert.ok(b.runUntil(() => b.displayPowered, 5), 'sync did not power the display');
  b.run(10);
  assert.equal(b.display.packets.length, 0);
});
