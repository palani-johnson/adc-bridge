use adc_bridge_core::ddcci;

#[test]
fn wake_packet_bytes() {
  // 0x6E^0x51^0x84^0x03^0xD6^0x00^0x01 = 0x6F
  assert_eq!(ddcci::power_on(), [0x51, 0x84, 0x03, 0xD6, 0x00, 0x01, 0x6F]);
}

#[test]
fn soft_off_packet_bytes() {
  assert_eq!(ddcci::power_off_soft(), [0x51, 0x84, 0x03, 0xD6, 0x00, 0x04, 0x6A]);
}

#[test]
fn checksum_closes_to_zero() {
  for (code, value) in [(0x10, 50), (0xD6, 1), (0x12, 0x1234)] {
    let pkt = ddcci::set_vcp(code, value);
    assert_eq!(pkt.iter().fold(ddcci::DEST_WRITE, |x, b| x ^ b), 0);
  }
}
