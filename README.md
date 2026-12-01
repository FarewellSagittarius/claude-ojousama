# claude-ojousama

基于 [ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets) 的 **Claude 娘（橘发与菊花纹）** 设定集，
在本地 GPU 上生成一套风格一致的桌宠素材（待机 / 眨眼 / 说话 / 睡觉 / 被拖拽 …）。

> 非官方同人项目，非商用。角色设定 © ZipZipPipe（胖次狐），详见 [LICENSE](LICENSE)。

## 流程

1. **参考素材**：`scripts/fetch_refs.ps1` 拉取上游 Claude 娘资料，切出 22 张独立参考图到 `refs/claude/`
2. **派生**：Qwen-Image-2.1（int8，多参考图编辑，原生 RGBA）按状态清单派生 20–40 张候选
3. **人工挑图** → 数据集
4. **角色 LoRA**：Illustrious XL v2.0 + kohya sd-scripts
5. **量产与动画**：LoRA 出各状态关键帧；可选 Wan 2.2 TI2V-5B（480P）做循环
6. **打包**：统一画布与落脚锚点，透明 PNG → sprite sheet，放 `assets/`

详细方案与取舍见 [docs/PLAN.md](docs/PLAN.md)，进度见 [docs/PROGRESS.md](docs/PROGRESS.md)。

## 桌宠程序（app/）

Electron 透明置顶窗口，点击透明区域会穿透到下面的窗口。
- 状态：待机 / 散步（沿任务栏走，到屏幕边缘掉头）/ 看书 / 说话 / 开心 / 害羞 / 鼓腮 / 委屈 / 睡觉（3 分钟没人理会自己睡着）
- 交互：左键点她 → 开心或害羞；拖住头可以拎起来（钟摆摇晃），松手会掉到任务栏上压扁回弹，摔得重会鼓腮；睡着时点她会被吵醒鼓腮；右键或托盘菜单手动切换状态
- 动画：每个状态是一段从自己关键帧出发又回到关键帧的无缝循环视频（`assets/clips/<state>.webm`），状态之间播放从 A 关键帧到 B 关键帧的过渡视频（`assets/clips/trans/`，经 idle 中转），角色始终连贯；拖拽/跌落用 sprite + 60fps 程序动画。预览：`assets/preview_transitions.gif`
- 走路：不是原地踏步再平移窗口，而是她在镜头固定的画面里真的走过去（`scripts/world.py`），桌宠是全屏透明覆盖层、按片段的世界坐标摆放，脚不会滑。预览：`assets/preview_world_walk_left.gif`

启动：`powershell -ExecutionPolicy Bypass -File app\start.ps1`
（Electron 装在仓库外 `D:\AI\electron-runtime`，避免 node_modules 被 OneDrive 同步；别处使用可在 app/ 里 `npm install` 后 `npm start`）

另有 `dsh-pet/claude-chan/`（`scripts/export_dsh_pet.py` 生成）：[dsh-desktop-pet](https://github.com/sereinmono/dsh-desktop-pet) 的 Codex-pet 格式精灵表。

## 目录

| 路径 | 内容 | 入库 |
|---|---|---|
| `scripts/` | 参考图拉取、切图、批处理脚本 | ✅ |
| `workflows/` | ComfyUI 工作流 JSON | ✅ |
| `assets/` | 最终桌宠素材 | ✅ |
| `docs/` | 方案与进度 | ✅ |
| `refs/` | 上游参考切图（脚本可重建） | ❌ |
| `dataset/` `outputs/` `lora/` | 训练集、中间产出、模型 | ❌ |

ComfyUI、kohya 和所有模型权重装在仓库外（默认 `D:\AI`，可用环境变量 `CLAUDE_PET_AI_ROOT` 改）。

## 环境

- Windows 11 · RTX 5090 Laptop 24GB · 64GB RAM
- Python 3.12 · PyTorch cu128 · ComfyUI

### Claude Code 状态联动

像 dsh-pet 一样盯着 Claude Code：托盘菜单 →「连接 Claude Code」，会把几个钩子写进 `~/.claude/settings.json`
（先备份为 `settings.json.before-claude-ojousama`，只增删自己的条目），之后新开的 Claude Code 会话生效。
也可以命令行：`node app/hooks-install.js install | uninstall | status`。

| Claude 在做什么 | 她的反应 |
|---|---|
| 收到你的指令、正在调用工具 | 看书，灰色气泡显示「项目 · 读取 xx / 运行 xx」 |
| 需要你确认权限 / 回答问题 | 朝你说话，橙色闪动气泡 + Windows 通知 |
| 这一轮做完 | 开心一下，绿色气泡显示回复开头（超过 45 秒的任务另发静音通知） |
| 停下来等你回复 | 蓝色气泡 |

**Cowork（桌面 app）**：Cowork 不跑你本机的钩子。桌宠改为只读地跟踪桌面 app 本地 Cowork 会话的日志
（`%APPDATA%\Claude\local-agent-mode-sessions\…\audit.jsonl`），反应同上（托盘菜单可关）。
在云端运行的 Cowork 会话不在本机留日志，这条路看不到；要覆盖它们只能走桌面 app 的 Hardware Buddy 蓝牙接口（需要一块外接蓝牙板）。

点气泡或点她表示已看到。用的是 Claude Code 的 HTTP 钩子（需要 2.1 以上版本）：Claude Code 直接把事件 POST 到
`127.0.0.1:47233`，不另起任何进程；桌宠只回空响应，不会影响 Claude 的决定；桌宠没开时 POST 失败也不会卡住 Claude Code。
所有内容只在本机。
