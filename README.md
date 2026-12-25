# Tachimanga 个人定制中文图源仓库

面向 iOS **Tachimanga** 的个人定制仓库：从 Keiyoushi 上游精简筛选出实测可用的 **日漫 / 国漫主力源（20 个）** 与 **同人 / 18+ 主力源（11 个）**，保留 Keiyoushi 官方签名指纹与 GitHub Release 下载链接，剔除死链与无关语种。

完整插件清单见 [SOURCES.md](./SOURCES.md)，白名单配置见 [sources.json](./sources.json)。

---

## 一、上传到 GitHub 获取你自己的仓库链接

1. 在 GitHub 新建一个 **Public（公开）** 仓库（例如命名为 `tachimanga-repo`）。
2. 将本文件夹内的全部文件上传 / 推送到该仓库的 `main` 分支：
   ```bash
   git init -b main
   git add .
   git commit -m "init custom tachimanga repo"
   git remote add origin https://github.com/<你的GitHub用户名>/<仓库名>.git
   git push -u origin main
   ```
3. 推送完成后，你自己的专属仓库链接就是：
   ```text
   https://raw.githubusercontent.com/<你的GitHub用户名>/<仓库名>/main/index.pb
   ```
   > 仓库已自带 `.github/workflows/sync.yml`。推送后在 GitHub 仓库的 **Actions** 页确认工作流已启用，之后每天北京时间 `10:15` 会自动从 Keiyoushi 拉取最新插件版本并更新 `index.pb`（修改 `sources.json` 推送时也会自动重新生成）。

---

## 二、在 iOS Tachimanga 中配置（推荐 2 条链接搭配）

1. 如果之前加过完整版 Keiyoushi 仓库，**请先删除原版 Keiyoushi 仓库**（因为定制仓保留了相同签名指纹，部分客户端会按指纹去重）。
2. 打开 Tachimanga → **浏览（Browse）** → **插件（Extensions）** → **扩展仓库** → **添加仓库（By URL）**，添加以下 2 条链接：
   - **你的定制精简仓（日漫/国漫 + 同人/18+，共 31 个源）**：
     ```text
     https://raw.githubusercontent.com/<你的GitHub用户名>/<仓库名>/main/index.pb
     ```
   - **TheNano 中文精品仓（含拷贝漫画 v1.6.90 主力版，共 5 个源全有效）**：
     ```text
     https://raw.githubusercontent.com/LittleSurvival/copymanga-copy20/repo/index.min.json
     ```
3. 返回插件列表下拉刷新，即可只看到这 36 个筛选过的可用源（同人/18+ 源需在 Tachimanga 设置中开启显示 NSFW）。

---

## 三、本地增删图源与手动更新

1. 编辑 `sources.json` 增删包名（`pkg`）。
2. 本地运行：
   ```bash
   python build_repo.py --check
   ```
3. 重新推送到 GitHub（或直接编辑网页上的 `sources.json` 提交，Actions 会自动重新生成 `index.pb`）。
