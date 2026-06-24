# 邓州水务 - Home Assistant 集成

邓州市水利水资源开发有限公司智能水表数据接入 Home Assistant，支持微信扫码登录。

## 安装

### HACS 安装（推荐）

1. 确保已安装 [HACS](https://hacs.xyz/)
2. HACS → 集成 → 右上角菜单 → 添加自定义仓库
3. 填入仓库：`https://github.com/hxnets/ha-dengzhou-water`
4. 搜索"邓州水务"并安装

### 手动安装

将 `custom_components/dengzhou_water/` 复制到 HA 的 `config/custom_components/` 目录。

## 配置

1. 重启 Home Assistant
2. 设置 → 设备与服务 → 添加集成 → 搜索"邓州水务"
3. 使用微信扫描二维码登录
4. 选择账户和刷新间隔（默认每7天）

## 传感器

| 传感器 | 说明 | 单位 |
|--------|------|------|
| 账户余额 | 当前账户余额 | ¥ |
| 违约金 | 违约金金额 | ¥ |
| 当前用量 | 当前用量 | m³ |
| 累计用量 | 累计总用量 | m³ |
| 户名 | 用户名称 | - |
| 用水地址 | 用水地址 | - |
| 户号 | 水表户号 | - |
| 集成状态 | 连接状态 | - |
| 最后更新时间 | 数据更新时间 | - |

## 故障排除

- **数据不更新**：检查网络、重启 HA Core
- **登录过期**：集成会通知，重新配置即可
- **问题反馈**：[https://github.com/hxnets/ha-dengzhou-water/issues](https://github.com/hxnets/ha-dengzhou-water/issues)
