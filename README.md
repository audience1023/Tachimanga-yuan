# Tachimanga 个人定制中文图源仓库（极简 7 源版）

面向 iOS **Tachimanga** 的个人定制仓库：从 Keiyoushi 上游精简筛选出 **4 个日漫主力源**（按冷门暗黑/青年日漫收录度与追更速度实测筛选）+ **3 个同人 / 18+ 顶流源**，保留 Keiyoushi 官方签名指纹与 GitHub Release 下载链接。

完整插件清单见 [SOURCES.md](./SOURCES.md)，白名单配置见 [sources.json](./sources.json)。

---

## 一、在 iOS Tachimanga 中使用

1. 如果之前加过完整版 Keiyoushi 仓库，**请先删除原版 Keiyoushi 仓库**（定制仓保留相同签名指纹，防止去重冲突）。
2. 打开 Tachimanga → **浏览（Browse）** → **插件（Extensions）** → **扩展仓库** → **添加仓库（By URL）**，填入你的专属链接：
   ```text
   https://raw.githubusercontent.com/audience1023/Tachimanga-yuan/main/index.pb
   ```
3. 返回插件页下拉刷新即可只看到这 7 个精选源（同人/18+ 源需在 Tachimanga 设置中开启显示 NSFW）。

---

## 二、自动同步与增删图源

- 本仓库已配置 `.github/workflows/sync.yml`，每天北京时间 `10:15` 会自动从 Keiyoushi 拉取最新插件版本并更新 `index.pb`。
- 如需增删图源，直接编辑 [sources.json](./sources.json) 并提交，GitHub Actions 会自动重新生成 `index.pb`（或在本地运行 `python build_repo.py --check`）。
