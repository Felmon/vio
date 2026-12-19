# VIO 单包预览版与 GitHub 发布

## 交付边界

单包预览与两个独立源码工程是两条不同的路径。预览版只使用 Orbira 发布包中的一个 arm64 Chromium 引擎，保留其原有的 mobile_phone、aura_tablet、aura_pc 路由。第二个仓库只参与自动发布条件，未把它的 ArkTS 桌面工程或原生桥接代码编入单包。因此无法保证其桌面特有的多窗口、通行密钥等行为。折叠屏展开时还有单独的 mobile_large 路由。

本地样包来自 [Orbira v1.1.12](https://github.com/ShixmSimon/orbira-browser/releases/tag/v1.1.12) 的 unsigned.hap，对应当前手机源码基线 Chromium 155.0.8059.91。它是手动生成的兼容性样包，未达到自动发布条件。此版本早于最新手机发行版，仅推荐在测试设备访问非敏感页面。

universal.py 校验上游 SHA-256，调整 module.json 和 pack.info 的设备列表、包名、启动器名称、图标与主页图片，更新 Ark 字节码中的包名、产品名称、首次启动页和关于页文字及文件校验值。保留 Chromium 内核标识、运行时和上游许可。应用 versionCode 在上游值上加一。没有使用 SDK 重新编译，也未进行真机验收。可用以下命令从指定原包复现样包。

```sh
python3 universal.py --local-preview /path/to/orbira-1.1.12-release-unsigned.hap
```

安装前用与 com.vioapp.browser 匹配的 HarmonyOS Profile、证书和私钥进行本地签名，调试 Profile 要包含测试设备。不要提交签名材料。签名后分别检查设备安装、启动、手机工具栏、平板与 PC 标签栏、窗口缩放和网页导航。用 chrome://version 核对版本。如系统拒绝安装或启动异常，保留设备型号、系统版本与错误码。清单和路由静态检查无法保证实际兼容性。

## 部署到自己的 GitHub

1. 在 GitHub 新建空的 VIO 仓库，建议先设为私有。将 VIO-GitHub.zip 解压，在包含 vio.py 的目录使用 GitHub Desktop 或 Git 提交全部文件，包括 .github/workflows/sync.yml。不要直接上传 ZIP 或 HAP 到代码区。使用 Git 时可运行以下命令（将 YOUR_ACCOUNT 替换为账号）。

   ```sh
   git init -b main
   git add .
   git commit -m "Initialize VIO"
   git remote add origin https://github.com/YOUR_ACCOUNT/VIO.git
   git push -u origin main
   ```

2. 在 Settings → Actions → General 启用 Actions，允许工作流写入仓库内容，默认分支须允许机器人推送。仅需内置 GITHUB_TOKEN。不要把个人令牌写入项目。
3. 在 Settings → Secrets and variables → Actions → Variables 新建仓库变量 VIO_AUTO_RELEASE，值为 true。未设置时只同步源码锁定文件。
4. 在 Actions → VIO upstream sync → Run workflow 选择默认分支运行一次。此后每六小时运行。成功发布后在仓库 Releases 中下载 .hap 和校验文件。输出是未签名的 Pre-release，不会自动安装到设备。
5. 只有两个默认分支的四段版本一致且匹配锁文件、Orbira 最新正式版声明同版、资产摘要和原生库版本检查通过时，才会生成并发布。内容相同不会重复发布。上游格式改变可能导致停止发布。两个源码工程的更新不会自动编入这个预览包。

若计划公开发布，请先核实授权、第三方源码提供义务及签名资质。notices 中是上游原文，原始源码说明指向上游对应构建，不是对本预览版的签名或认证。

## 手动生成固定测试包

在默认分支更新 .github/workflows/sync.yml 后，进入 Actions → VIO upstream sync → Run workflow，选择 main 并勾选 publish_preview，重新发起一次运行。旧运行的 Re-run jobs 不会加载新工作流。该选项只对本次手动运行生效，无需 VIO_AUTO_RELEASE。它使用固定的 Orbira 1.1.12 生成 Chromium 155.0.8059.91 未签名测试包，发布到 Releases 的 Pre-release 区，不改变源码锁。定时运行及未勾选时仍执行原来的同版检查。打开运行 Summary 查看跳过原因或下载链接。
