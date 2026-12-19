# VIO · HarmonyOS 浏览器

同一套源码管理和品牌资源，两个独立的 arm64 HAP 工程。手机保留 Orbira 的 ArkUI 手机界面，平板和鸿蒙 PC 保留 Chromium 桌面多窗口界面。没有合并两套不兼容的原生桥接层。两个包名各自维护应用数据，未实现跨端同步。

| 工程 | DevEco Studio 打开目录（相对 work 下的版本目录） | 设备 | 默认包名 |
| --- | --- | --- | --- |
| 手机 | phone/overlay/chromium-ui | phone，最低 API 20，目标 API 26 | com.vio.browser |
| 平板 / PC | desktop | tablet、2in1，API 26 | com.vio.browser.desktop |

包名是开发占位值，发布前须确认归属并配置对应签名。VIO 替换了应用名称、图标、手机主页标识与部分界面文字，保留上游 Chromium 内核品牌及版权信息。应用 versionCode 和 versionName 沿用各自上游，正式发布时需维护递增的 versionCode。

## 开始

使用 Python 3.12 或更新版本，在 VIO 根目录运行。macOS 可将 python3 换成 python3.12。Windows 建议使用 WSL2，文件存放于支持符号链接的文件系统。

```sh
python3 vio.py prepare
python3 -m unittest -v
python3 vio.py check
```

prepare 从 upstreams.json 指定的 GitHub 提交下载并生成双端工程，打印两个目录。完整包已含 work，可直接打开。重复执行复用同一版本目录，不覆盖本地签名或修改。若要重新生成，先备份并移走对应版本目录。长期改动应写入 vio.py 的 brand 函数或独立补丁，更新时不会自动迁移 work 中的手工修改。上游 SOURCE_MANIFEST.sha256 描述原始手机快照，VIO 修改后不再适用于生成目录。

## 同步机制

初始开发快照来自 [Orbira](https://github.com/ShixmSimon/orbira-browser/tree/1a40773f42b40ccd516d1839865a6cf9dd44aced) 的 155.0.8059.91 和 [桌面工程](https://github.com/nimmi114514/chromium-desktop-ohos/tree/9944170e67702a040359809144a7426b9e8c4415) 的 158.0.8116.0。该快照仅供分别开发，未达到同版条件。

- check 只查看两个默认分支的最新提交。sync 仅在四段版本完全一致、均未降级且至少一个提交变化时生成新目录，成功后一次性替换锁文件。同一内核的应用修复也会同步。不回溯历史提交。
- 手机核对 README Baseline 和迁移清单 target_chromium。桌面核对 README 概述及设备表，忽略历史 132 模板。比较的是上游声明，不等同于验证二进制。格式变化、字段冲突或下载失败会报错并保留原锁。
- 在 GitHub 仓库根目录放置本目录内容（包含隐藏的 .github 和 .gitignore，排除 work、.cache 及任何签名文件）。启用 Actions 并允许内置 GITHUB_TOKEN 写入默认分支。分支保护若禁止直接推送，提交会失败。无需提供个人令牌。
- 工作流每 6 小时检查一次，也可在默认分支手动触发。只提交 upstreams.json，拉取后运行 prepare 生成新工程。未部署到 GitHub 时可本地执行 python3 vio.py sync。工作流不运行上游构建脚本，不编译、签名、分发 HAP，也不会更新已安装的应用。

## 准备运行时并构建

需自行安装 DevEco Studio、HarmonyOS SDK/NDK 和原生编译工具。上游源码不附完整 Chromium 运行时。先审查上游脚本，再按目标平台单独构建。以下命令从 VIO 根目录执行，把路径换成真实的 Chromium src 和由该源码生成的输出目录。stage 校验 chrome/VERSION 后调用各端原有脚本，**会替换工程中的运行时资源**。它无法证明输出目录中的二进制来自该源码。

1. 手机按 phone/BUILDING.md 及 phone/docs/BUILDING_MACOS_CONTAINER.md 准备 Chromium、DEPS、补丁及 SDK。初始源码 revision 为 f043649a0ef1fd96e48d56ddbfc8a4a99aa2ca37。上游自托管脚本依赖既有构建树，不能直接在空白机器运行。完成原生构建后执行

   ```sh
   python3 vio.py stage --side phone --src /path/phone/src --out /path/phone/src/out/ohos_arm64
   ```

2. 平板和 PC 按 desktop/README.md 和配套 [chromium-ohos 初始匹配版本](https://github.com/nimmi114514/chromium-ohos/tree/f5f6f98dc19f7c5e54a2bc0c97eaa931e794a51e) 准备源码与补丁。该仓库独立维护，后续更新需选择对应版本。按其说明运行 python3 scripts/build_native.py --stage chrome --jobs 4 --keep-going 1 后执行

   ```sh
   python3 vio.py stage --side desktop --src /path/desktop/src --out /path/desktop/src/out/OHOS
   ```

3. 用 DevEco Studio 分别打开上表目录，配置各自签名并构建 release HAP。桌面 Profile 需允许 ohos.permission.ACCESS_FIDO2_ONLINEAUTH。按新包名重新配置 OAuth、平台服务及签名指纹。真机检查启动、地址栏、网页加载、下载、手机标签页、平板分屏、PC 多窗口和快捷方式。未完成这些验证前不应发布。

## 许可

保留手机上游 LICENSE、OPEN_SOURCE_NOTICES.md、SOURCE_OFFER.md 和 licenses 目录。桌面仓库未发现覆盖全仓的明确根许可证，部分文件另附许可。公开分发或商用前应确认授权及 Chromium、编解码器和第三方依赖义务。请勿把完整工作目录或签名材料上传到公开仓库。

## 单包预览版

独立的单内核预览包、签名限制和可选的 GitHub 自动预发布见 [RELEASE.md](RELEASE.md)。上述双工程构建说明不适用于此预览包。
