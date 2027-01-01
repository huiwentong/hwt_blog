# 项目部署

实际部署主机为 `192.168.31.229`，以 `huiwentong` 用户运行 Podman。本机已有项目专用受限 SSH 密钥。后续优先使用下面的 PowerShell 命令，无需重复询问密码。不要将密码或私钥写入仓库。

```powershell
ssh.exe -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=10 -i "$HOME\.ssh\hwt_blog_deploy" huiwentong@192.168.31.229 deploy
```

先核对目标提交已推送，再执行上面的 `deploy`。服务器会按下方顺序部署。部署后将命令末尾的 `deploy` 换成 `verify`，核对提交、容器、后端及前端代理健康接口和首页资源。仅查状态时替换为 `"podman ps"`，容器异常时替换为 `diagnose`。该密钥仅支持这四种操作。

- 远程工作目录为 `/home/huiwentong/github/hwt_blog`。
- Compose 文件为 `/home/huiwentong/github/hwt_blog/docker-compose.yml`。
- 仅检查运行状态时，在远程主机执行 `podman ps`。

更新部署时，先确认待部署的提交已推送到远程仓库。登录服务器后按以下顺序执行，拉取失败时停止部署。

```bash
cd /home/huiwentong/github/hwt_blog &&
git pull --ff-only &&
podman-compose -f docker-compose.yml up -d --build --force-recreate &&
podman ps
```

确认 `hwt-backend` 和 `hwt-frontend` 均在运行。若容器缺失或退出，使用 `podman ps -a` 和 `podman logs <容器名>` 排查。
