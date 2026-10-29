"""DDC/CI (VESA DDC/CI 1.1) packet building. Pure Python: runs on MicroPython and CPython.

The Studio Display 17" ADC only acts on VCP 0xD6 (power mode) over I2C and does not
answer the capability probe, so we write the packet blind and never wait for a reply.
"""

DDCCI_ADDR = 0x37     # 7-bit I2C address of the DDC/CI endpoint
HOST_ADDR = 0x51      # source address byte sent by the host
DEST_WRITE = 0x6E     # 0x37 << 1, included in the checksum

OP_SET_VCP = 0x03
VCP_POWER_MODE = 0xD6
POWER_ON = 0x01
POWER_OFF_SOFT = 0x04


def checksum(dest, body):
  c = dest
  for b in body:
    c ^= b
  return c & 0xFF


def set_vcp(code, value):
  """Payload for i2c.writeto(0x37, ...): source, length|0x80, opcode, code, value hi, lo, checksum."""
  body = bytes([HOST_ADDR, 0x80 | 4, OP_SET_VCP, code & 0xFF, (value >> 8) & 0xFF, value & 0xFF])
  return body + bytes([checksum(DEST_WRITE, body)])


def power_on():
  return set_vcp(VCP_POWER_MODE, POWER_ON)


def power_off_soft():
  return set_vcp(VCP_POWER_MODE, POWER_OFF_SOFT)
