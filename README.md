# HWT BLOG — 暗黑极客空间

一个全栈博客网站 + 管理后端系统。前端使用 React + TypeScript + Tailwind CSS + Vite，后端使用 FastAPI + SQLite，管理端使用 PySide6，容器化使用 Podman/Docker。

---

## 项目结构

```
myblog/
├── frontend/                      # 前端 (React + Vite + Tailwind)
│   ├── src/
│   │   ├── components/            # Navbar, Sidebar, ArticleCard
│   │   ├── pages/                 # Home, ArticleList, ArticleDetail, Tool, My, About
│   │   ├── types/index.ts         # TypeScript 类型定义
│   │   ├── api/index.ts           # API 客户端
│   │   ├── App.tsx                # 主应用 + 页面路由
│   │   ├── main.tsx               # 入口
│   │   └── index.css              # Tailwind v4 + 暗黑极客主题 + Alibaba PuHuiTi 字体
│   ├── Dockerfile                 # 多阶段构建 (Node → Nginx)
│   └── nginx.conf                 # Nginx 配置 (含 API 反向代理)
├── backend/                       # 后端 (FastAPI + SQLite)
│   ├── app/
│   │   ├── main.py                # FastAPI 入口 + 自动 migration
│   │   ├── models.py              # SQLAlchemy 数据模型
│   │   ├── schemas.py             # Pydantic 校验 + UA 解析 (OS/浏览器)
│   │   ├── database.py            # SQLite 连接
│   │   ├── seed.py                # 种子数据 (10 文章 + 评论含 UA 信息)
│   │   └── routers/               # articles, comments, tools, media
│   ├── pyproject.toml             # uv 配置
│   └── Dockerfile
├── manager/                       # 管理后端系统 (PySide6)
│   ├── main.py                    # GUI 入口
│   ├── start.bat                  # 快速启动脚本 (双击运行)
│   ├── pyproject.toml             # uv 配置
│   └── app/
│       ├── db_manager.py          # 数据库 CRUD + 自动建表
│       ├── validation.py          # 表单校验规则
│       ├── main_window.py         # 主窗口 + 数据库选择器
│       └── widgets/
│           ├── article_tab.py     # 文章管理 (表单 + 表格 + 右键删除)
│           ├── tool_tab.py        # 工具管理
│           ├── media_tab.py       # 媒体管理 (音乐/照片/电影)
│           ├── db_selector.py     # SQLite 文件选择器
│           └── style.py           # 暗黑主题 QSS 样式
├── docker-compose.yml             # 容器一键部署
└── README.md
```

---

## 快速启动

### 方式一: 容器化部署

```bash
podman-compose up --build
# 或
docker compose up --build
```

访问 http://localhost:8080 或 https://localhost:8443（自签名证书）。

#### 更新前端

在部署机器的仓库根目录确认代码已更新、后端已启动，然后执行

```bash
podman-compose up -d --build --force-recreate --no-deps frontend
```

前端静态文件在构建时打包进 Nginx 镜像。`--build` 重新构建 `hwt-frontend:latest`，`--force-recreate` 用构建后的镜像替换前端容器，`--no-deps` 跳过后端。替换期间前端会短暂中断。无需手动删除镜像或容器。

如果页面仍然是旧版，在部署机器上比较下面两条命令输出的镜像 ID（忽略可选的 `sha256:` 前缀），再检查本机入口页引用的资源文件名。

```bash
podman image inspect hwt-frontend:latest --format '{{.Id}}'
podman container inspect hwt-frontend --format '{{.Image}}'
curl -fsS http://localhost:8080/ | grep -oE 'index-[[:alnum:]_-]+\.(js|css)'
```

如果 ID 不同，检查容器重建日志。如果本机入口页已引用新资源而公网仍返回旧文件，检查反向代理和浏览器缓存。

#### 同时更新前后端

```bash
podman-compose up -d --build --force-recreate
```

#### 数据库存储（Docker Volume）

后端 SQLite 数据库存放在 Docker 永久命名卷 `hwt-db-data` 中（挂载到容器内 `/app/data`），后端通过环境变量 `DB_DIR=/app/data` 从该卷读取数据库文件，不再依赖 `/mnt/z/github/db` 共享目录同步。

- 首次 `docker compose up` 时，如果卷为空，Docker 会把镜像内 `/app/data` 下的 `hwt_blog.db`（即构建时 `backend/data/hwt_blog.db`）自动复制进卷中。
- 卷的生命周期独立于容器：`docker compose down` 后数据仍在，删除/重建容器不会丢失数据库。
- 如需手动把现有数据库灌入卷中（例如服务器上没有该文件时）：

```bash
# 先把现有 backend/data/hwt_blog.db 放到服务器仓库对应位置，然后：
docker run --rm -v hwt-db-data:/app/data -v $(pwd)/backend/data:/seed:ro alpine sh -c "cp -n /seed/hwt_blog.db /app/data/ 2>/dev/null || true"

# 查看卷内文件
docker volume inspect hwt-db-data
```

### 方式二: 本地开发

#### 后端

```bash
cd backend
uv sync
uv run python -m app.seed            # 首次：填充种子数据
uv run uvicorn app.main:app --reload  # http://localhost:8000
```

#### 前端

```bash
cd frontend
npm install
npm run dev            # http://localhost:5173 (自动代理 /api → localhost:8000)
```

#### 管理后端 (桌面 GUI)

```bash
cd manager
uv sync
uv run main.py         # 或双击 start.bat
```

默认连接 `http://192.168.31.229:8000`（后端 REST API，内部地址），可在连接框修改，或用环境变量 `HWT_API_BASE` 覆盖；文章的增删查、工具的增删查、媒体的增删查均通过该 API 完成，不再直接读写本地 SQLite 文件。

---

## 导航页面

| 页面    | 路由       | 说明                             |
|---------|------------|----------------------------------|
| HOME    | `/` | 综合主页，时间轴展示最新文章 |
| ARTICLE | `/articles`、`/articles/page/2` | 每页 50 篇，支持分类和搜索 |
| 文章正文 | `/articles/{id}` | 独立文章、目录、评论及相邻文章 |
| FOCUS   | `/focus`、`/focus/archive` | 默认最近七天，日期归档提供全部历史报告 |
| 关注报告 | `/focus/{id}` | 在新标签页中打开独立 HTML 报告 |
| TOOL    | `/tools` | 自研工具分享 |
| MY      | `/my` | 音乐 / 照片 / 电影 |
| ABOUT   | `/about` | 彩蛋页面，终端启动动画 |

### 公开网页与搜索引擎

首次上线此版本时需要同时重建前后端。前端容器启动时将 Vite 构建的 `index.html` 写入独立的 `hwt-web-shell` 卷。后端只读挂载该卷，通过 `HWT_INDEX_HTML` 定位模板。Nginx 代理公开网页并直接提供带哈希的脚本、样式和媒体。以后只更新前端时，模板会随新容器自动刷新。

首页发布请运行 `npm run build`，它在 Vite 构建后执行 `scripts/prerender.mjs`，将同一套 React 首页、文章卡片和标签模板写入入口文件。FastAPI 每次请求用数据库里的最新文章填充模板，访客和搜索引擎收到相同的首页 HTML。浏览器通过 CSS 选择桌面或手机布局，React 用 `hydrateRoot` 复用已有内容并启动动画。前端构建完成后再运行后端测试，可以一并验证生产模板、文章链接和搜索引擎元数据。

直接访问文章、列表或归档时，FastAPI 从数据库生成 HTML。React 启动后接管界面，普通站内链接无刷新切换。旧的 `/#focus` 在浏览器中转到 `/focus`，旧报告的 GET 请求从 `/api/focus/{id}` 永久重定向到 `/focus/{id}`。管理端的发布和删除接口保持不变。

`HWT_SITE_URL` 默认使用 `https://hwthuiwentong.com`，用于规范网址、分享信息和站点地图。发布或删除内容后，`/sitemap.xml` 会自动更新，`/robots.txt` 指向该地图。站长平台可提交 `https://hwthuiwentong.com/sitemap.xml`。

本地开发先启动 FastAPI 再启动 Vite，通过 5173 端口验证网页。后端测试在 `backend` 目录运行 `uv run python -m unittest discover -s tests`，前端在 `frontend` 目录运行 `node --test tests/*.test.mjs` 和 `npm run build`。

---

## 功能特性

### 前端

| 特性 | 说明 |
|------|------|
| 暗黑极客风格 | CRT 扫描线、霓虹绿 accent、monospace 全局字体、terminal-card 悬停发光 |
| Alibaba PuHuiTi 字体 | 首页标题使用阿里巴巴普惠体 Bold |
| 时间轴文章流 | 每个卡片带 timeline dot 连接线 |
| Markdown 渲染 | 文章正文使用 `marked` 库渲染，支持代码块高亮、表格、引用等 |
| 评论元数据 | 每条评论显示 IP 地址、操作系统 (🪟/🍎/🐧)、浏览器 (🌐) |
| 分类过滤 + 搜索 | ARTICLE 页面支持按分类切换和全文关键词搜索 |
| 响应式布局 | 桌面导航栏 + 移动端汉堡菜单 |

### 后端

| 特性 | 说明 |
|------|------|
| RESTful API | articles / comments / tools / media / site-info / health |
| 自动 migration | 启动时自动 ALTER TABLE 添加新列、修复 NULL 值 |
| UA 解析 | 从 User-Agent 提取操作系统和浏览器信息 |
| 评论捕获 | 自动记录评论者 IP (支持 X-Forwarded-For) |
| 浏览量统计 | 全站访客与访问次数、文章阅读量、每篇社会关注汇报的浏览次数分别统计 |

### 管理后端 (桌面 GUI)

| 特性 | 说明 |
|------|------|
| 数据库选择器 | 支持浏览 / 输入任意 .db 路径 |
| 文章管理 | 导入 Markdown、检查 SEO、发布并显示文章路径。红色错误会阻止提交，黄色建议不阻止提交 |
| 工具管理 | 添加 + 校验 (URL 格式检查) |
| 媒体管理 | 添加音乐/照片/电影 |
| 数据列表 | 实时显示最近记录，支持右键菜单删除 (二次确认) |
| 暗黑主题 | PySide6 QSS 样式，风格与前端一致 |

#### 文章发布前的 SEO 检查

直接粘贴 Markdown 或选择文件，点击「SEO 检查」即可在表单中预览整理结果。检查不会发布文章，也不会改写源文件。选择文件时仍会按原流程上传本地媒体。点击「提交文章」会按当前表单重新检查。

- 手填字段优先。导入支持 YAML 文件头中的 `title`、`summary` 或 `description`、`category` 或 `categories`、`tags`。缺少标题时依次尝试开头的一级标题、文件名。
- 主站用文章标题生成唯一的 H1。Manager 会去掉开头与标题相同的纯文字一级标题，将正文一级章节调整为二级，并保留代码示例。
- 摘要为空时从正文提取最多 160 字。较长的手填摘要完整保留，主站取前 160 字作为页面描述。建议发布前检查摘要、图片替代文字和媒体地址。

---

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/site-info` | 读取全站累计访客、访问次数、文章数、文章阅读量、评论数和分类 |
| POST | `/api/visits` | 记录一次主站页面访问，返回 204 |
| GET | `/api/articles` | 文章列表 (?page, ?limit, ?category) |
| GET | `/api/articles/:id` | 文章详情 (自动 +1 浏览) |
| GET/POST | `/api/articles/:id/comments` | 评论列表 / 新增评论 |
| GET | `/api/tools` | 工具列表 |
| GET | `/api/media` | 媒体列表 (?type=music\|photo\|movie) |

---

## 访问统计

首页首屏显示累计访客（`total_visitors`）和访问次数（`total_visits`）。打开、刷新主站或切换到另一个站内页面时记一次访问。直接打开社会关注汇报或本站托管的工具 H5 时，由后端计一次访问。列表轮询、切换日期、读取站点统计和健康检查均不计数。原有的 `total_views` 只表示博客文章阅读量。

同一浏览器通过有效期一年的第一方 Cookie `hwt_visitor` 去重，每次访问续期。统计表只保存随机标识的摘要和汇总数字，不记录 IP 或访问轨迹。更换设备或浏览器、清除或禁用 Cookie 可能重复计算访客。

全站计数及汇报浏览量从功能上线时开始累计。后端启动时自动建表，并为已有汇报补充初值为 0 的 `views` 字段。每次打开 `/focus/{id}` 时增加对应汇报的浏览次数，同日多篇按 ID 分开统计。旧地址跳转和 HEAD 请求不重复计数。数据保存在原有 SQLite 卷内。

## 社会关注（Focus）

访问 [社会关注](https://hwthuiwentong.com/focus) 按日期查看已发布的 H5。Manager 的「社会关注」标签页与「工具」共用文件扫描和 COS 上传流程。选择 HTML 后核对日期、媒体上传结果和可选副标题，再点击「提交社会关注」。同日可发布多篇，后提交的显示在前。列表中双击可打开网页。

公开读取使用 `GET /api/focus` 和 `GET /focus/{id}`。提交和删除需要发布凭据。默认生产站点的 Manager 从本地 `manager/.focus-token` 读取，不要提交该文件。其他环境可分别配置 Manager 的 `HWT_FOCUS_TOKEN` 和后端的 `HWT_FOCUS_TOKEN_SHA256`（令牌的 SHA-256 十六进制摘要）。

## 前端图片和视频发布

新增或替换前端图片、视频后，在仓库根目录使用 Manager 的本地 COS 配置发布资源。请先检查构建目录和 `frontend/src/assets` 中的图片、视频均可公开访问。

```powershell
npm --prefix frontend run build
manager\.venv\Scripts\python.exe manager\publish_frontend.py
npm --prefix frontend run build
```

首次构建生成 Vite 文件名。发布脚本按内容指纹上传到 COS 的 `frontend/` 目录，核验后更新 `frontend/cos-media.json`。将清单与源文件一并提交。再次构建时，生产页面使用清单中的 HTTPS 地址。开发模式和未同步的新文件仍使用本地路径。密钥仅供本地发布脚本使用。

## 技术栈

- **前端**: React 19, TypeScript 6, Tailwind CSS 4, Vite 8, marked
- **后端**: FastAPI, SQLAlchemy, SQLite, Pydantic, uvicorn
- **管理端**: PySide6 (Qt for Python)
- **容器**: Podman / Docker, Nginx
- **包管理**: npm (前端), uv (后端 + 管理端)
