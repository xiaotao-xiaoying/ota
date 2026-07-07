def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


data = b"123456789"
crc = crc16_ccitt(data)

print(f"data = {data!r}")
print(f"crc  = 0x{crc:04X}")
print("pass" if crc == 0x29B1 else "fail")
