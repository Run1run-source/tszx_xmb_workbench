# 统数志协项目部干事工作台 · GitHub 部署包

这个文件夹同时准备了两部分：

- **GitHub Pages 静态入口**：根目录的 `index.html`、`styles.css`、`script.js` 和 `assets/`。
- **Streamlit 后端代码**：根目录的 `app.py`、`admin.py`、各个 Python 模块、`requirements.txt`、`.streamlit/config.toml` 和 `knowledge_base/`（部署后从管理员后台上传资料）。

## 重要说明

GitHub Pages 只能发布静态网页文件，不能运行 Python、Streamlit、SQLite 服务，也不能直接运行 QQ 机器人。因此：

- GitHub Pages 上可以打开现在这个蓝色工作台**入口页**。
- QQ 群聊助手、DOCX 格式检查、项目进度保存等完整功能，需要把 `app.py` 部署到 Streamlit Community Cloud 或其他支持 Python 的服务器。
- NapCat / QQ Bot 仍需要单独运行在能连接 QQ 的电脑或服务器上。

## A. 发布 GitHub Pages 入口页

1. 在 GitHub 新建一个仓库。
2. 把这个文件夹里的所有内容上传到仓库根目录。
3. 打开仓库的 **Settings → Pages**。
4. 在 **Build and deployment** 中选择 **Deploy from a branch**。
5. 选择 `main` 分支和 `/ (root)` 文件夹，保存。
6. 等待 GitHub Pages 发布完成，打开它提供的网址。

## B. 部署完整 Streamlit 工作台

推荐把同一个仓库连接到 Streamlit Community Cloud：

1. 在 Streamlit Community Cloud 中选择这个 GitHub 仓库。
2. 主文件选择根目录的 `app.py`。
3. Python 依赖会读取根目录的 `requirements.txt`。
4. 在部署平台的 Secrets 设置中，参考 `.streamlit/secrets.toml.example` 添加管理员密码和 QQ Bot 配置。
5. 登录管理员后台，在“后台资料管理”里重新上传协会规范、模板和优秀案例。
6. 部署成功后，复制 Streamlit 的公开网址。
7. 打开 `script.js`，把这一行：

   ```javascript
   const WORKBENCH_URL = "";
   ```

   改成：

   ```javascript
   const WORKBENCH_URL = "https://你的工作台网址";
   ```

8. 再把修改后的 `script.js` 推送到 GitHub，GitHub Pages 首页按钮就会跳转到完整工作台。

## 安全提醒

不要把真实的 `.streamlit/secrets.toml` 上传到 GitHub。这个部署包只放了 `.streamlit/secrets.toml.example`，真实密码和 Token 要填写在部署平台的 Secrets 页面中。
