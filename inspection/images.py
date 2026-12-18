"""Small dependency-free PNG reader and synthetic inspection fixtures."""
import random
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_PIXELS = 1024 * 1024


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def encode_gray(rows):
    height, width = len(rows), len(rows[0])
    raw = b"".join(b"\0" + bytes(row) for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def decode_png(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("Please upload a PNG image")
    pos, compressed, header = 8, bytearray(), None
    while pos + 12 <= len(data):
        size = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 8 + size
        if end + 4 > len(data):
            raise ValueError("Truncated PNG")
        payload = data[pos + 8:end]
        if zlib.crc32(kind + payload) & 0xffffffff != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("Invalid PNG checksum")
        if kind == b"IHDR":
            if len(payload) != 13 or header is not None:
                raise ValueError("Invalid PNG header")
            header = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            compressed.extend(payload)
        elif kind == b"IEND":
            break
        pos = end + 4
    if not header:
        raise ValueError("Missing PNG header")
    width, height, depth, color, compression, filtering, interlace = header
    if not width or not height or width * height > MAX_PIXELS:
        raise ValueError("Image must contain at most 1,048,576 pixels")
    if depth != 8 or color not in (0, 2, 6) or compression or filtering or interlace:
        raise ValueError("Use an 8-bit non-interlaced grayscale, RGB or RGBA PNG")
    channels = {0: 1, 2: 3, 6: 4}[color]
    stride = width * channels
    expected = height * (stride + 1)
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(bytes(compressed), expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG data") from exc
    if len(raw) != expected or not inflater.eof:
        raise ValueError("Invalid PNG pixel data")
    rows, previous, offset = [], bytearray(stride), 0
    for _ in range(height):
        mode = raw[offset]
        if mode > 4:
            raise ValueError("Invalid PNG filter")
        row = bytearray(raw[offset + 1:offset + 1 + stride])
        for i in range(stride):
            a = row[i - channels] if i >= channels else 0
            b = previous[i]
            c = previous[i - channels] if i >= channels else 0
            if mode == 1:
                predictor = a
            elif mode == 2:
                predictor = b
            elif mode == 3:
                predictor = (a + b) // 2
            elif mode == 4:
                p = a + b - c
                predictor = min((a, b, c), key=lambda v: abs(p - v))
            else:
                predictor = 0
            row[i] = (row[i] + predictor) & 255
        if channels == 1:
            rows.append(list(row))
        else:
            rows.append([(77 * row[i] + 150 * row[i+1] + 29 * row[i+2]) >> 8
                         for i in range(0, stride, channels)])
        previous = row
        offset += stride + 1
    return rows


def fixture(defect=True, seed=7):
    rng = random.Random(seed)
    rows = [[max(0, min(255, 150 + rng.randint(-5, 5))) for _ in range(256)] for _ in range(192)]
    if defect:
        for y in range(48, 144):
            x = 90 + (y - 48) // 3
            for dx in range(3):
                rows[y][x + dx] = 35
        for y in range(70, 95):
            for x in range(175, 196):
                if (x - 185) ** 2 + (y - 82) ** 2 < 100:
                    rows[y][x] = 65
    return rows
