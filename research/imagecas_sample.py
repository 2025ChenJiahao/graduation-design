"""Fetch only the first members of the public ImageCAS split archive."""

import re
import struct
import zlib
from pathlib import Path

import requests

URL = "https://www.kaggle.com/api/v1/datasets/download/xiaoweixumedicalai/imagecas/1-200.z01"
LIMIT = 105 * 1024**2
HEADER = struct.Struct("<4s5H3I2H")


def member(buffer, offset):
    magic, _, flags, method, _, _, crc, size, length, name_length, extra = HEADER.unpack_from(buffer, offset)
    if magic != b"PK\x03\x04" or flags & 9 or method not in (0, 8):
        raise ValueError("归档成员格式变化，停止提取")
    start = offset + HEADER.size
    name = buffer[start:start + name_length].decode("utf-8")
    start += name_length + extra
    return name, start, start + size, crc, length, method


def fetch(destination):
    with requests.get(URL, stream=True, headers={"Range": f"bytes=0-{LIMIT-1}"}, timeout=90) as response:
        if response.status_code != 206 or not response.headers.get("Content-Range", "").startswith("bytes 0-"):
            raise ValueError("服务器不支持本次分段下载，已停止")
        chunks = response.iter_content(1024 * 1024)
        first = next(chunks)
        archive, start, *_, method = member(first, 0)
        if archive != "1-200.z01" or method != 8:
            raise ValueError("数据版本不匹配")
        decoder = zlib.decompressobj(-15)
        data = bytearray(decoder.decompress(first[start:], LIMIT))
        offset = 4 if data.startswith(b"PK\x07\x08") else 0
        consumed = len(first)
        for _ in range(3):
            if offset + 256 > len(data):
                raise ValueError("成员头不完整")
            name, start, end, crc, length, method = member(data, offset)
            if name == "1-200/":
                offset = end
                continue
            if not re.fullmatch(r"1-200/1\.(img|label)\.nii\.gz", name):
                break
            if end > LIMIT or length > LIMIT:
                raise ValueError("数据超出单例体积限制")
            while len(data) < end + 256 and consumed < LIMIT:
                chunk = next(chunks)
                consumed += len(chunk)
                data.extend(decoder.decompress(chunk, LIMIT-len(data)))
            content = data[start:end]
            if method == 8:
                inflater = zlib.decompressobj(-15)
                content = inflater.decompress(content, length+1)
                if not inflater.eof:
                    raise ValueError("压缩成员不完整")
            if len(content) != length or zlib.crc32(content) != crc:
                raise ValueError("文件校验未通过")
            destination.mkdir(parents=True, exist_ok=True)
            target = destination / Path(name).name
            if target.exists():
                if target.read_bytes() != content:
                    raise FileExistsError(target)
            else:
                with target.open("xb") as output:
                    output.write(content)
            print(target, length, f"CRC32 {crc:08x}")
            offset = end
    if not (destination / "1.img.nii.gz").is_file():
        raise ValueError("未能提取第一个病例")


if __name__ == "__main__":
    fetch(Path("data/imagecas"))
