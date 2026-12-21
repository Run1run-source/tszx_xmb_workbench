# 项目书规范共享存储设置

管理员后台与干事工作台是两个独立运行的 Streamlit 应用。请将规范文件放进同一个 Supabase 私有 Storage bucket；不要依赖应用本地 knowledge_base 目录。

## 1. 创建私有文件柜

1. 注册/登录 Supabase 并创建一个 project。
2. 在 Project Settings / API 页面找到 Project URL 和 secret API key（只用于服务端，不能公开）。
3. 打开 Storage，创建 bucket，名称写 `review-knowledge`，保持 Private（不要设成 Public）。

## 2. 更新代码并推送 GitHub

将此部署包中的 `knowledge_storage.py`、更新后的 `app.py`、`admin.py` 和 `requirements.txt` 提交到 GitHub 根目录。不要提交 `.streamlit/secrets.toml` 或真实密钥。Streamlit Cloud 会据 `requirements.txt` 安装 `supabase` 包。

## 3. 给干事工作台配置 Secrets

Streamlit Cloud → 干事工作台应用 → Settings → Secrets，粘贴：

```toml
[knowledge_storage]
url = "https://你的项目编号.supabase.co"
secret_key = "你的 Supabase secret key"
bucket = "review-knowledge"
```

保存后，应用会自动重新启动。

## 4. 部署独立管理员后台

在 Streamlit Cloud 新建应用，仍选同一个 GitHub 仓库，Branch 选 `main`，Main file path 填 `admin.py`。在这个管理员应用的 Settings → Secrets 里，粘贴与干事应用完全相同的 `[knowledge_storage]` 配置，并加上后台登录密码：

```toml
[workspace_admin]
password = "请换成仅管理员知道的强密码"

[knowledge_storage]
url = "https://你的项目编号.supabase.co"
secret_key = "你的 Supabase secret key"
bucket = "review-knowledge"
```

两个应用的 URL、secret key、bucket 三项必须完全一致。QQ Bot token 如需该管理员页面显示机器人状态，也可按原有配置另加 `[qq_bot]`；该 token 不要放 GitHub。

## 5. 上传资料并验证共享

1. 打开管理员 Streamlit 网址，使用后台密码登录。
2. 在“后台资料管理”上传规范/模板，点击“保存到共享资料库”。
3. 管理员页面显示文件名，说明上传成功。
4. 打开干事工作台的“项目书审阅”，看到“已自动加载管理员维护的……”和文件名，说明共享成功。

## 重要安全说明

- `secret_key` 是高权限服务端密钥，可读写该 Supabase 项目数据。只能放进 Streamlit Cloud Secrets 或被 Git 忽略的本地 secrets 文件；绝不能贴到聊天、GitHub、浏览器端代码或公开截图里。
- bucket 必须保持 Private。示例配置把 key 只用于 Python 服务端；不要放到 `script.js` 或 `index.html`。
- 如果 key 曾上传到公开仓库或截图，请立即在 Supabase 撤销/轮换该 key。
- 当前这套共享针对项目书规范文件。项目进度 JSON、QQ 群绑定 SQLite 仍是独立的本地文件存储，尚未迁移到共享数据库。
- 在完成该配置前，之前在 localhost 上传的资料仍在电脑本地；此方案完成后需从管理员云端页面重新上传一次。
