"""Observed EWB 5.12 container codec: DCL streams, 65-column wrapper and block CRC XOR.

PKWARE DCL decoding follows the format documented in Mark Adler's blast.c:
https://github.com/madler/zlib/blob/master/contrib/blast/blast.c
Only binary literal mode is supported. The wrapper was inferred from samples.
"""
from pathlib import Path
import json
import re
import sys
import zlib


def huffman_table(runs):
    lengths = []
    for run in runs:
        lengths.extend([run & 15] * ((run >> 4) + 1))
    return {n: [i for i, length in enumerate(lengths) if length == n]
            for n in range(1, 14)}


LENGTHS = huffman_table([2, 35, 36, 53, 38, 23])
DISTANCES = huffman_table([2, 20, 53, 230, 247, 151, 248])
BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]


def explode(data):
    position = 0

    def read(n):
        nonlocal position
        if position + n > len(data) * 8:
            raise ValueError('Truncated compressed stream')
        result = 0
        for bit in range(n):
            result |= ((data[position // 8] >> (position % 8)) & 1) << bit
            position += 1
        return result

    def symbol(table):
        code = first = 0
        for width in range(1, 14):
            code = (code << 1) | (read(1) ^ 1)
            first <<= 1
            entries = table[width]
            if first <= code < first + len(entries):
                return entries[code - first]
            first += len(entries)
        raise ValueError('Invalid Huffman code')

    mode, dictionary = read(8), read(8)
    if mode != 0 or dictionary not in (4, 5, 6):
        raise ValueError(f'Unsupported header {mode}, {dictionary}')
    out = bytearray()
    while True:
        if read(1) == 0:
            out.append(read(8))
        else:
            index = symbol(LENGTHS)
            length = BASE[index] + read(EXTRA[index])
            if length == 519:
                return bytes(out)
            width = 2 if length == 2 else dictionary
            distance = (symbol(DISTANCES) << width) + read(width) + 1
            if distance > len(out):
                raise ValueError('Invalid backward distance')
            for _ in range(length):
                out.append(out[-distance])
        if len(out) > 10_000_000:
            raise ValueError('Output limit exceeded')



def end_symbol_bits():
    first = 0
    for width in range(1, 14):
        first <<= 1
        symbols = LENGTHS[width]
        if 15 in symbols:
            code = first + symbols.index(15)
            return [((code >> shift) & 1) ^ 1 for shift in range(width - 1, -1, -1)]
        first += len(symbols)
    raise AssertionError('Missing end symbol')


def encode_dcl(data):
    bits = []
    for value in data:
        bits.append(0)
        bits.extend((value >> shift) & 1 for shift in range(8))
    bits.append(1)
    bits.extend(end_symbol_bits())
    bits.extend([1] * 8)  # length 264 + 255 = 519, end marker
    out = bytearray(b'\x00\x04')
    for start in range(0, len(bits), 8):
        out.append(sum(bit << i for i, bit in enumerate(bits[start:start + 8])))
    encoded = bytes(out)
    if explode(encoded) != data:
        raise AssertionError('Compression round-trip failed')
    return encoded


def checksum(chunks):
    value = 0
    for chunk in chunks:
        value ^= zlib.crc32(chunk)
    return value


def pack(header, payload):
    chunks = [payload[i:i + 1024] for i in range(0, len(payload), 1024)]
    if not chunks:
        chunks = [b'']
    body = bytearray(b'/')
    for chunk in chunks:
        for byte in encode_dcl(chunk):
            body.extend((48 + (byte >> 3), 48 + ((byte & 7) << 2)))
        body.extend(b'$')
    body.extend(f'!{checksum(chunks):08x}'.encode('ascii'))
    # EWB 5 skips CR/LF only after exactly 65 encoded characters.
    # The leading slash is consumed before this column counter starts.
    encoded_body = body[1:]
    wrapped = b'/' + b'\n'.join(encoded_body[i:i + 65]
                               for i in range(0, len(encoded_body), 65))
    return header + wrapped



def read_native(path):
    raw = Path(path).read_bytes()
    marker = b'UsingVectorGraphics: 0\r\n'
    header = raw.split(marker, 1)[0]
    if not raw.startswith(b'Electronics Workbench Circuit File\r\n') or marker not in raw or b'Version: 5\r\n' not in header or b'EncryptionType: 2\r\n' not in header:
        raise ValueError('Unsupported EWB container: expected Version 5, EncryptionType 2, vector graphics 0')
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError('Input exceeds the 32 MiB codec limit')
    data = raw.split(marker, 1)[1]
    if data[:1] != b'/':
        raise ValueError('Missing stream marker')
    source = iter(data[1:])
    column = 0

    def char():
        nonlocal column
        try:
            value = next(source)
        except StopIteration:
            raise ValueError('Truncated EWB container') from None
        while True:
            old = column
            column += 1
            if old <= 64:
                return value
            if value not in (10, 13):
                column = 1
                return value
            try:
                value = next(source)
            except StopIteration:
                raise ValueError('Truncated EWB container') from None

    chunks = []
    block = bytearray()
    while True:
        first = char()
        if first == ord('!'):
            if block:
                raise ValueError('Unterminated compressed block')
            trailer = bytes(char() for _ in range(8))
            if checksum(chunks) != int(trailer, 16):
                raise ValueError('Checksum mismatch')
            return b''.join(chunks)
        if first == ord('$'):
            chunks.append(explode(bytes(block)))
            if sum(map(len, chunks)) > 64 * 1024 * 1024:
                raise ValueError('Decoded project exceeds 64 MiB')
            block.clear()
            continue
        second = char()
        if not (48 <= first <= 79 and second in range(48, 80, 4)):
            raise ValueError(f'Invalid pair at stream column {column}: {first}, {second}')
        block.append((first - 48) * 8 + (second - 48) // 4)
