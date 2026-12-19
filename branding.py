"""Shared VIO product names and media selection for source and preview builds."""
from pathlib import Path


def rename(text):
    return (text.replace('Orbira 星轨浏览器', 'VIO 浏览器')
            .replace('Orbira', 'VIO').replace('星轨', 'VIO')
            .replace('Chromium HarmonyOS Adapter', 'VIO')
            .replace('Chromium 不会绕过系统执行滚动更新。', 'VIO 不会绕过系统执行滚动更新。'))


def media_file(path):
    p = Path(path)
    if p.name.startswith('orbira_logo'):
        dark = 'dark' in p.parts or p.stem.endswith('_ondark')
        return 'mark-dark.png' if dark else 'mark-light.png'
    if p.name in ('startIcon.png', 'chromium_hmos_start_icon.png'):
        return 'vio.png'
    if p.name in ('chromium_hmos_foreground.png', 'chromium_hmos_background.png'):
        return p.name.removeprefix('chromium_hmos_')
    return None


def rename_abc(data):
    # Each affected Ark literal has a one-byte ULEB128 length/ASCII flag.
    # Keep subsequent string IDs at their original offsets, with zero padding.
    out = bytearray(data)
    for token in ('Orbira', '星轨', 'Chromium HarmonyOS Adapter', 'Chromium 不会绕过系统执行滚动更新。'):
        while (pos := out.find(token.encode())) != -1:
            start = out.rfind(b'\0', 0, pos) + 1
            end = out.index(0, pos)
            old = out[start+1:end].decode('utf-8')
            def record(value):
                header = len(value.encode('utf-16-le')) | int(value.isascii())
                if header >= 128:
                    raise ValueError('Unexpected Ark string length')
                return bytes([header]) + value.encode()
            new = record(rename(old))
            if record(old) != out[start:end] or len(new) > end-start or new == record(old):
                raise ValueError('Unexpected Ark string layout')
            out[start:end] = new.ljust(end-start, b'\0')
    return out
