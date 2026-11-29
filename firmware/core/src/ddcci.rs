//! DDC/CI (VESA DDC/CI 1.1) packet building.
//!
//! Over I2C, the Studio Display 17" ADC accepts only VCP 0xD6 (power mode), and it does not answer the capability probe. Thus the firmware writes the packet without a check and does not wait for a reply.

/// 7-bit I2C address of the DDC/CI endpoint.
pub const DDCCI_ADDR: u8 = 0x37;
/// Source address byte sent by the host.
pub const HOST_ADDR: u8 = 0x51;
/// 0x37 << 1, included in the checksum.
pub const DEST_WRITE: u8 = 0x6E;

pub const OP_SET_VCP: u8 = 0x03;
pub const VCP_POWER_MODE: u8 = 0xD6;
pub const POWER_ON: u16 = 0x01;
pub const POWER_OFF_SOFT: u16 = 0x04;

/// XOR of the destination byte and the packet body.
pub fn checksum(dest: u8, body: &[u8]) -> u8 {
  body.iter().fold(dest, |c, b| c ^ b)
}

/// Payload for an I2C write to 0x37: source, length | 0x80, opcode, code, value hi, value lo, checksum.
pub fn set_vcp(code: u8, value: u16) -> [u8; 7] {
  let [hi, lo] = value.to_be_bytes();
  let body = [HOST_ADDR, 0x80 | 4, OP_SET_VCP, code, hi, lo];
  let mut p = [0; 7];
  p[..6].copy_from_slice(&body);
  p[6] = checksum(DEST_WRITE, &body);
  p
}

pub fn power_on() -> [u8; 7] {
  set_vcp(VCP_POWER_MODE, POWER_ON)
}

pub fn power_off_soft() -> [u8; 7] {
  set_vcp(VCP_POWER_MODE, POWER_OFF_SOFT)
}
