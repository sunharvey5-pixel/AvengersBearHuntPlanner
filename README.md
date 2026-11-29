# AvengersBearHuntPlanner

为 Kingshot 联盟制作的猎熊计划工具：填写兵力、英雄和出征条件，生成分兵方案，并通过试算比较兵力与属性变化。

界面支持中文、英语、西班牙语、印尼语、德语和俄语，提供方案复制与成员反馈入口。

## 本地开发

需要 Python 3.14；服务端只使用 Python 标准库。

```bash
cd calculator
python3 server.py
```

打开 `http://127.0.0.1:8787/`。这种启动方式供本地开发使用，不包含隔离部署。

## Mac 隔离部署与联盟试用

需要 Docker CLI、Colima、Caddy 和 cloudflared。项目提供以下双击脚本：

- `启动计算器.command`：在专用虚拟机及受限容器中启动计算器。
- `开启公网试用.command`：通过只放行成员功能的网关建立临时公网隧道。
- `查看公网试用.command`、`关闭公网试用.command`：查看或关闭当前试用入口。
- `查看管理后台.command`：打开仅供本机管理员使用的后台。
- `备份计算器数据.command`、`停止计算器.command`：备份数据或停止服务。

详细配置、运行限制和安全边界见 [运行说明](calculator/README.md)。

## 测试

跨语言与前后端一致性测试还需要 Node.js；网关集成测试需要 Caddy。

```bash
cd calculator
python3 -m unittest discover -s tests
```

当前包含 76 项测试，覆盖分兵、属性换算、六语言、输入解析、保存口令和安全边界。

## 数据与配置

`calculator/alliance.json`、`calculator/heroes.json`、`calculator/stats.json` 为项目配置。自开英雄远征技能的建模范围及其他限制见运行说明，结果用于估算和计划安排。

成员资料、意见、数据库、管理口令、日志、临时网址及本机部署状态均保留在本地，并由 `.gitignore` 排除，不提交到仓库。
