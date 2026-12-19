"""VIO source manager. Python 3.12+, standard library only."""
import argparse
from branding import rename, media_file
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / "upstreams.json"
REPOS = {"phone": "ShixmSimon/orbira-browser",
         "desktop": "nimmi114514/chromium-desktop-ohos"}
VERSION = r"[0-9]+(?:\.[0-9]+){3}"
PHONE = Path("overlay/chromium-ui")


def validate_sha(sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid commit ID")
    return sha


def version(side, read):
    doc = read("README.md")
    if side == "phone":
        matches = re.findall(r"(?m)^- Chromium: `(" + VERSION + r")`\s*$", doc)
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous phone baseline")
        manifest = json.loads(read(f"patches/migration-{matches[0].split('.')[0]}/manifest.json"))
        if manifest["target_chromium"] != matches[0]:
            raise ValueError("Phone manifest disagrees with README")
    else:
        # scripts/chromium-version.gni is a historical 132 template.
        matches = re.findall(r"Chromium\s+(" + VERSION + r")(?![.\d])", doc.split("## 仓库架构")[0])
        if len(matches) < 2 or len(set(matches)) != 1:
            raise ValueError("Desktop overview and device table must agree")
    return matches[0]


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read().decode()


def latest():
    result = {}
    for side, repo in REPOS.items():
        sha = validate_sha(json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/HEAD"))["sha"])
        base = f"https://raw.githubusercontent.com/{repo}/{sha}/"
        result[side] = dict(sha=sha, version=version(side, lambda name: fetch(base + name)))
    return result


def eligible(old, new):
    values = [new[s]["version"] for s in REPOS]
    if len(set(values)) != 1 or new == old:
        return False
    def parts(v):
        if not re.fullmatch(VERSION, v):
            raise ValueError(v)
        return tuple(map(int, v.split(".")))
    return all(parts(values[0]) >= parts(old[s]["version"]) for s in REPOS)


def unpack(side, pin, dest):
    sha = validate_sha(pin["sha"])
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    archive = cache / (sha + ".tgz")
    if not archive.exists():
        url = f"https://api.github.com/repos/{REPOS[side]}/tarball/{sha}"
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as out:
            with urllib.request.urlopen(url, timeout=180) as stream:
                shutil.copyfileobj(stream, out)
        Path(out.name).replace(archive)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter="data")
        source, = Path(tmp).iterdir()
        if not source.name.endswith("-" + sha[:7]):
            raise ValueError("Unexpected archive root")
        if version(side, lambda p: (source / p).read_text(encoding="utf8")) != pin["version"]:
            raise ValueError("Locked Chromium version differs from archive")
        source.rename(dest)


def replace(path, old, new):
    content = path.read_text(encoding="utf8")
    if old not in content:
        raise ValueError(f"{path}: expected {old}")
    path.write_text(content.replace(old, new), encoding="utf8")


def brand(side, source):
    phone = side == "phone"
    project = source / PHONE if phone else source
    app = project / "AppScope"
    main = project / ("entry" if phone else "chromium") / "src/main"
    profile = app / "app.json5"
    identity = "com.vio.browser" if phone else "com.vio.browser.desktop"
    old = "com.orbira.browser" if phone else "com.example.ohos.chromium"
    replace(profile, old, identity)
    cfg = json.loads(profile.read_text())
    replace(profile, '"vendor": "' + cfg["app"]["vendor"] + '"', '"vendor": "VIO"')
    module = (main / "module.json5").read_text(encoding="utf8")
    devices = json.loads(re.search(r'"deviceTypes"\s*:\s*(\[[^\]]+\])', module).group(1))
    if set(devices) != ({"phone"} if phone else {"tablet", "2in1"}):
        raise ValueError(f"Unexpected device types: {devices}")
    for folder, key in [(app, "app_name"), (main, "EntryAbility_label")]:
        for path in (folder / "resources").glob("*/element/string.json"):
            obj = json.loads(path.read_text(encoding="utf8"))
            names = {row["name"] for row in obj["string"]}
            if path.parents[1].name == "base" and key not in names:
                raise ValueError(f"Missing {key}")
            for row in obj["string"]:
                if row["name"] == key:
                    row["value"] = "VIO"
                elif phone:
                    row["value"] = row["value"].replace("Orbira", "VIO")
            path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        if not (folder / "resources/base/element/string.json").exists():
            raise ValueError("Missing base strings")
    if phone:
        for path in (main / "ets").rglob("*.ets"):
            text = path.read_text(encoding="utf8")
            if rename(text) != text:
                path.write_text(rename(text), encoding="utf8")
        for folder in (app, main):
            media = folder / "resources/base/media"
            for layer in ("background", "foreground"):
                for prev in media.glob(layer + ".*"):
                    prev.unlink()
                shutil.copy(ROOT / "assets" / (layer + ".png"), media)
            for logo in (folder / "resources").glob("*/media/*.png"):
                if asset := media_file(logo):
                    shutil.copy(ROOT / "assets" / asset, logo)
        replace(main / "module.json5", "$media:startIcon", "$media:vio_start")
        shutil.copy(ROOT / "assets/vio.png", main / "resources/base/media/vio_start.png")
    else:
        replace(main / "resources/base/profile/shortcuts_config.json", old, identity)
        for name in ("AppWindowAdapter", "WebAppAdapter"):
            replace(project / f"web_engine/src/main/ets/adapter/{name}.ets", old, identity)
        shutil.copy(ROOT / "assets/vio.png", app / "resources/base/media/app_icon.png")


def prepare(pins):
    work = ROOT / "work"
    work.mkdir(exist_ok=True)
    target = work / "-".join(validate_sha(pins[s]["sha"])[:12] for s in REPOS)
    if target.exists():
        if json.loads((target / "pins.json").read_text()) != pins:
            raise ValueError("Existing directory has different pins")
    else:
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp) / "pair"
            stage.mkdir()
            for side in REPOS:
                unpack(side, pins[side], stage / side)
                brand(side, stage / side)
            (stage / "pins.json").write_text(json.dumps(pins, indent=2))
            stage.rename(target)
    print("手机", target / "phone" / PHONE, "\n平板和 PC", target / "desktop")
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["check", "prepare", "sync", "verify", "stage"])
    parser.add_argument("--src", type=Path, help="Chromium src directory for verify")
    parser.add_argument("--out", type=Path, help="Native build output directory")
    parser.add_argument("--side", choices=list(REPOS))
    args = parser.parse_args()
    pins = json.loads(LOCK.read_text())
    if args.command in ("verify", "stage"):
        if not args.src or not args.side:
            parser.error("verify/stage requires --src and --side")
        fields = dict(line.split("=", 1) for line in (args.src / "chrome/VERSION").read_text().splitlines() if "=" in line)
        actual = ".".join(fields[k].strip() for k in ("MAJOR", "MINOR", "BUILD", "PATCH"))
        if actual != pins[args.side]["version"]:
            raise ValueError(f"Chromium {actual} does not match {pins[args.side]}")
        print("Chromium", actual)
        if args.command == "stage":
            if not args.out or not args.out.is_dir():
                parser.error("stage requires --out pointing to native build output")
            project = prepare(pins) / args.side
            if args.side == "phone":
                command = [project / "scripts/stage-runtime-assets.sh", args.out.resolve(), project / PHONE]
            else:
                command = [project / "scripts/prepare_chromium_runtime.sh", args.src.resolve(), args.out.resolve()]
            subprocess.run(["bash", *command], check=True)
    elif args.command == "prepare":
        prepare(pins)
    else:
        new = latest()
        print(json.dumps(new, indent=2))
        if not eligible(pins, new):
            print("保留当前锁定版本。要求两端同版、没有降级且至少一端有更新。")
        elif args.command == "sync":
            prepare(new)
            temp = LOCK.with_suffix(".tmp")
            temp.write_text(json.dumps(new, indent=2) + "\n")
            temp.replace(LOCK)
        else:
            print("可同步")


if __name__ == "__main__":
    main()
