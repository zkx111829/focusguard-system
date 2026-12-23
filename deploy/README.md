# FocusGuard 部署

当前公网 HTTPS 地址记录在 `current_url.txt`。

## 生产服务

- Waitress 生产服务器运行在本机 `0.0.0.0:5003`
- 启动命令：`.\deploy\start_server.ps1`
- 日志：`server.stdout.log`、`server.stderr.log`
- 进程号：`server.pid`

## 公网隧道

- 使用 SSH 将公网 HTTPS 443 转发到本机 5003
- 启动命令：`.\deploy\start_tunnel.ps1`
- 日志：`tunnel.stdout.log`、`tunnel.stderr.log`
- 进程号：`tunnel.pid`

临时隧道地址会在重连或服务轮换后变化。需要固定域名时，应使用 Cloudflare Named Tunnel、自有域名或部署到云服务器。

公网页面使用访问者自己电脑的浏览器摄像头；宿主机备用摄像头接口只允许本机和私有局域网调用。
