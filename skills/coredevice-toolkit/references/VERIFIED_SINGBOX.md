# CDTK 手机独立运行：实测可用能力

## 已验证结论（2026-11-14）
环境：Minis/iSH Alpine aarch64、iPhone（iOS 27.0.1）、pymobiledevice3 11.55.0、Node 22、pmd-pytcp、cryptography。
链路：sing-box 本机回环 `10.7.0.1` → RemotePairing 验证 → TLS-PSK → 用户态隧道 → RSD → 系统服务。
以下能力均在**手机单机、不连 Mac、不越狱**状态下实测通过；断开 Mac 隧道并拔线后再次验证成功。
其余功能仍在探索中，暂不纳入本手册。

## 已验证可用功能
| 能力 | 命令入口 | 实测说明 |
|---|---|---|
| 电池诊断 | `cdtk-diag battery` | 循环次数、设计/实际容量、电量、充放电状态；手机独立运行 |
| 应用清单 | `cdtk-install list` | 列出全部已装应用及 bundle ID 与元数据 |
| 主屏布局备份 | `cdtk-springboard backup` | 备份多页图标 + Dock 布局为 JSON |
| 主屏布局修改/还原 | `cdtk-springboard apply <file> -y` | 按 JSON 重排图标；可用备份文件一键还原 |
| 进程清单 | `cdtk-ctrl procs --apps-only` | 列出后台运行的应用及 PID |
| 启动应用 | `cdtk-ctrl launch <bundleID>` | 拉起指定应用到前台 |
| 崩溃日志 | `cdtk-crash list` / `cdtk-crash pull` | 列出崩溃日志并导出 `.ips` 到本地分析 |

## 日常使用
保持手机 sing-box 开启且加载包含回环的配置。解锁手机，使用既有本地凭据，不重新配对、不运行全套安装。

```sh
CDTK_HOST=10.7.0.1 \
CDTK_PAIRING_FILE=/var/minis/workspace/cdtk/pairing.plist \
timeout 65 python3 /var/minis/skills/coredevice-toolkit/scripts/cdtk-diag battery
```

容量比值不是系统健康百分比；适配器标称功率不等于实时功率。报告可能包含设备序列号，分享前脱敏。

## 已验证的配置要点
TUN 中：
```json
{"loopback_address":"10.7.0.1","route_address":"10.7.0.1/32"}
```
这是现有 TUN 对象的字段摘录，不是可单独导入的完整配置。sing-box 1.12+ 官方 `loopback_address` 把 TCP 连接目标映射到源地址，不是统一转到 127.0.0.1。
官方参考：https://sing-box.sagernet.org/configuration/inbound/tun/#loopback_address
实际 `10.7.0.1:49152` 返回有效 RPPairing 响应头。只建 TCP、遇 RST 都不能证明协议或认证成功；`10.7.0.1:7891` 不通也不能否定回环。
HTTP/SOCKS 代理 `127.0.0.1:7891` 与本开发者回环是两种功能，不可混淆。

## 初次配对与迁移
1. Mac USB 接手机、解锁、访达信任；依提示开启开发者模式。
2. Homebrew/pipx 安装 pymobiledevice3。
3. 本次成功命令（在 Mac 上运行）：
```sh
sudo "$(command -v pymobiledevice3)" remote start-tunnel \
  --connection-type usb --no-native --protocol tcp
```
4. 生成 `remote_设备标识.plist`；本次位置为 Mac 用户的 `~/.pymobiledevice3/`。其他版本可能采用 XDG 目录，勿盲目固定。
5. 本次记录有 private_key、public_key（各32字节）、peer_alt_irk、remote_unlock_host_key，但缺 CDTK 所需 identifier。
6. 在原配对 Mac、主机名未变时，根据 11.55.0 源码，以 `str(uuid.uuid3(uuid.NAMESPACE_DNS, platform.node())).upper()` 恢复主机标识并添加 identifier；若记录有明确 host_identifier 应优先使用。不要使用手机 UDID 或在 iPhone 上重新生成 Mac 标识。升级后须重新核对上游生成逻辑。
7. 导入兼容副本至手机私有路径；目录700、文件600。勿公开、勿提交仓库或放云同步目录，不在聊天中粘贴密钥。
8. 先诊断，再关闭 Mac 隧道并拔线复测，才可宣称单机成功。
传统 `/var/db/lockdown` 记录与 RemotePairing 记录不是同种格式；SideStore 不能直接从 App Store 安装。

## 排错和安全
- 当前若认证失败，先核对 host、配对记录及标识，不生成随机凭据重试。
- 先区分 TCP、协议回应、配对验证、隧道、服务请求各层，按实际失败层排查。
- iSH 不支持常规内核 TUN；本方案使用 pmd-pytcp 用户态栈和 Node TLS-PSK 桥接。
- cryptography 优先 Alpine 原生包；pip 下载可能很慢，不能将依赖缺失误判为网络握手失败。
- 不输出配对记录、PSK、完整代理配置或环境变量中的密钥。
- 本次凭据曾粘贴聊天，视为有暴露风险；建议后续撤销旧配对并重新生成，删除本地副本不等于撤销设备信任。
- 不承诺重启、系统升级、VPN 切换后永远可用；异常时重新运行只读诊断验证。
