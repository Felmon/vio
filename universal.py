"""Create an unsigned, single-engine VIO preview from a verified unsigned Orbira HAP."""
import argparse
import hashlib
import json
import re
import shutil
import struct
import tempfile
import urllib.request
import zipfile
import zlib
from pathlib import Path

import vio
from branding import media_file, rename_abc

ROOT = vio.ROOT
BUNDLE = "com.vioapp.browser"
ORIGINAL = "com.orbira.browser"
DEVICES = ["phone", "tablet", "2in1"]
ENGINE = "libs/arm64-v8a/libweb_engine.so"
PREVIEW = "155.0.8059.91"
DIGEST = "789761c9bb38da8514b702fc92e3e07071a859c4562fdf425f6d5aa88cd0f1d0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def labels(data):
    # Restool V2 stores absolute offsets to length-prefixed payloads.
    require(data.startswith(b"RestoolV2") and struct.unpack_from("<I", data, 128)[0] == len(data), "resource format")
    base = data.index(b"DATA", 140)
    size, count = struct.unpack_from("<II", data, base + 4)
    cursor = base + 12
    refs = {}
    for _ in range(count):
        _, length, n = struct.unpack_from("<III", data, cursor)
        require(length == 12 + 8*n, "resource record")
        for pos in range(cursor + 16, cursor + length, 8):
            offset, = struct.unpack_from("<I", data, pos)
            refs.setdefault(offset, []).append(pos)
        cursor += length
    require(cursor == base + size and min(refs) == cursor, "unexpected data pool")
    output = bytearray(data[:cursor])
    offsets = sorted(refs) + [len(data)]
    changed = 0
    for start, end in zip(offsets, offsets[1:]):
        item = data[start:end]
        if item[2:].startswith(b"Orbira"):
            require(struct.unpack_from("<H", item)[0] == len(item)-2, "string format")
            value = b"VIO" + item[8:]
            changed += value == b"VIO"
            item = struct.pack("<H", len(value)) + value
        for pos in refs[start]:
            struct.pack_into("<I", output, pos, len(output))
        output.extend(item)
    require(changed >= 1, "no launcher labels found")
    struct.pack_into("<I", output, 128, len(output))
    return output


def identity(abc):
    require(abc.startswith(b"PANDA\0\0\0") and struct.unpack_from("<I", abc, 8)[0] == zlib.adler32(abc[12:]), "ABC format")
    for route in (b"mobile_phone", b"aura_tablet", b"aura_pc"):
        require(route in abc, "missing routing constant")
    # Preserve every bytecode offset. Rewrite product strings in their original slots.
    require(len(ORIGINAL) == len(BUNDLE), "bundle length")
    result = rename_abc(abc.replace(ORIGINAL.encode(), BUNDLE.encode()))
    struct.pack_into("<I", result, 8, zlib.adler32(result[12:]))
    return result


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def build(source, version, expected):
    require(digest(source) == expected, "upstream SHA-256 mismatch")
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    target = output / f"VIO-{version}-universal-unsigned.hap"
    with tempfile.TemporaryDirectory(dir=output) as temp, zipfile.ZipFile(source) as original:
        names = original.namelist()
        require(len(names) == len(set(names)) and names.count(ENGINE) == 1, "archive layout")
        module = json.loads(original.read("module.json"))
        pack = json.loads(original.read("pack.info"))
        require(module["app"]["bundleName"] == pack["summary"]["app"]["bundleName"] == ORIGINAL, "unexpected bundle")
        require(module["module"]["deviceTypes"] == ["phone"], "upstream device policy changed")
        module["app"].update(bundleName=BUNDLE, vendor="VIO")
        # Reserve one revision for the branding update without changing Chromium.
        code = module["app"]["versionCode"] + 1
        module["app"]["versionCode"] = pack["summary"]["app"]["version"]["code"] = code
        module["module"]["deviceTypes"] = DEVICES
        pack["summary"]["app"]["bundleName"] = BUNDLE
        for entry in pack["summary"]["modules"] + pack["packages"]:
            entry["deviceType"] = DEVICES
        changes = {"module.json": encode(module), "pack.info": encode(pack),
                   "resources.index": labels(original.read("resources.index")),
                   "ets/modules.abc": identity(original.read("ets/modules.abc"))}
        for name in names:
            if name.startswith(("resources/base/media/", "resources/dark/media/")) and (asset := media_file(name)):
                changes[name] = (ROOT / "assets" / asset).read_bytes()
        for layer in ("foreground.png", "background.png"):
            changes["resources/base/media/" + layer] = (ROOT / "assets" / layer).read_bytes()
        require(changes.keys() <= set(names), "icon layout changed")
        tmp = Path(temp) / target.name
        with zipfile.ZipFile(tmp, "w") as writer:
            for info in original.infolist():
                data = changes[info.filename] if info.filename in changes else original.read(info)
                if info.filename == ENGINE:
                    require(version.encode() + b"\0" in data, "native Chromium version mismatch")
                    native_hash = hashlib.sha256(data).digest()
                writer.writestr(info, data)
        with zipfile.ZipFile(tmp) as result:
            abc = result.read("ets/modules.abc")
            require(not any(t.encode() in abc for t in ("Orbira", "星轨", "Chromium HarmonyOS Adapter")), "old product label")
            require(b"VIO" in abc and "关于 VIO".encode() in abc, "missing VIO labels")
            require(result.testzip() is None, "CRC failure")
            require(hashlib.sha256(result.read(ENGINE)).digest() == native_hash, "engine changed")
            require(json.loads(result.read("module.json"))["module"]["deviceTypes"] == DEVICES, "device list")
        tmp.replace(target)
    checksum = digest(target)
    target.with_suffix(".hap.sha256").write_text(f"{checksum}  {target.name}\n")
    print(target, checksum)


def release():
    pins = json.loads(vio.LOCK.read_text())
    version = pins["phone"]["version"]
    if version != pins["desktop"]["version"] or pins != vio.latest():
        print("跳过发布：两个默认分支未同时匹配锁定版本。")
        return
    repo = vio.REPOS["phone"]
    meta = json.loads(vio.fetch(f"https://api.github.com/repos/{repo}/releases/latest"))
    declared = set(re.findall(r"Chromium\s+(" + vio.VERSION + r")(?![.\d])", meta["body"]))
    if declared != {version}:
        print("跳过发布：手机正式发行版与双端源码版本不一致。")
        return
    asset, = [a for a in meta["assets"] if a["name"].endswith("-unsigned.hap")]
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", asset["digest"] or ""), "missing digest")
    url = asset["browser_download_url"]
    require(url.startswith(f"https://github.com/{repo}/releases/download/"), "asset location")
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "source.hap"
        with urllib.request.urlopen(url, timeout=300) as response, source.open("wb") as out:
            shutil.copyfileobj(response, out)
        build(source, version, asset["digest"][7:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-preview", type=Path, help="local Orbira 1.1.12 unsigned HAP only")
    args = parser.parse_args()
    if args.local_preview:
        build(args.local_preview, PREVIEW, DIGEST)
    else:
        release()
