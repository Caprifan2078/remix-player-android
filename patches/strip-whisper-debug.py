#!/usr/bin/env python3
"""Remove DWARF only, proving that the Android loader sees identical data."""
import os, pathlib, struct, subprocess, sys, tempfile


def runtime_image(data):
    h = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    if h[0][:6] != b'\x7fELF\x02\x01' or h[1] != 3 or h[2] not in (62, 183) or h[9] != 56:
        raise ValueError('Expected little-endian ELF64 Android shared library')
    # Only normalize section-table metadata, which the dynamic loader does not use.
    normalized = bytearray(data)
    normalized[40:48] = b'\0' * 8
    normalized[60:64] = b'\0' * 4
    segments = []
    for i in range(h[10]):
        p = struct.unpack_from('<IIQQQQQQ', data, h[5] + i * h[9])
        offset, size = p[2], p[5]
        if offset + size > len(data):
            raise ValueError('Invalid ELF program segment')
        segments.append((p, bytes(normalized[offset:offset+size])))
    if not any(p[0] == 1 for p, _ in segments):
        raise ValueError('No loadable segment')
    return bytes(normalized[:64]), segments


def strip_one(path, tool):
    before = path.read_bytes()
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        output = pathlib.Path(tmp) / path.name
        subprocess.run([tool, '--strip-debug', str(path), str(output)], check=True)
        after = output.read_bytes()
        if runtime_image(before) != runtime_image(after):
            raise ValueError(f'Runtime ELF data changed: {path}')
        if len(after) > len(before):
            raise ValueError(f'Library grew: {path}')
        # Negative control: prove the comparison rejects a modified mapped byte.
        h = struct.unpack_from('<16sHHIQQQIHHHHHH', after)
        damaged = bytearray(after)
        for i in range(h[10]):
            p = struct.unpack_from('<IIQQQQQQ', after, h[5] + i * h[9])
            if p[0] == 1 and p[5] > 4096:
                damaged[p[2] + p[5] - 1] ^= 1
                break
        else:
            raise ValueError('No sufficiently large loadable segment')
        if runtime_image(before) == runtime_image(damaged):
            raise ValueError('Runtime comparison failed negative control')
        os.chmod(output, path.stat().st_mode & 0o777)
        os.replace(output, path)
    print(f'{path}: {len(before)} -> {len(after)} bytes; runtime segments identical')


if __name__ == '__main__':
    tool = sys.argv[1]
    root = pathlib.Path(sys.argv[2])
    for abi, machine in (('arm64-v8a', 183), ('x86_64', 62)):
        matches = [p for p in root.rglob('libremixwhisper.so') if p.parent.name == abi]
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one {abi} Whisper library, got {matches}')
        path = matches[0]
        if struct.unpack_from('<H', path.read_bytes(), 18)[0] != machine:
            raise ValueError(f'ABI mismatch: {path}')
        strip_one(path, tool)
