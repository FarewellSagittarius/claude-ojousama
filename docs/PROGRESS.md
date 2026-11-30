# 进度

## 2026-11-30
- [x] 建立项目文件夹（OneDrive `claude/claude-pet`）与 GitHub 仓库
- [x] 本机安装 Git 2.56.1
- [x] 稀疏拉取上游 `11_Claude娘_Anthropic`（约 110MB，放在仓库外 `D:\AI\ai-chan-sheets`）
- [x] `scripts/extract_refs.py`：从 4 张原像素分区切片切出 22 张独立参考图，边缘校验通过
- [x] 安装 ComfyUI（torch cu130）与 kohya sd-scripts（见 docs/SETUP.md）
- [x] 下载 Qwen-Image-2.1 int8 + Qwen3-VL 8B int8 + VAE、Illustrious XL v2.0
- [x] `scripts/derive.py` + `derive_states.json`：10 个状态的多参考图派生；
      试跑 idle 一张：768×1376 真 RGBA，脸/发型/服装与设定一致；
      发现腰部黑色束腰+金链被画丢，已在通用提示词里补上
- [x] 改为 Q 版（约 2.5 头身）；两阶段：先出 6 个正面基准候选，选定 #3（眼神最"大小姐"、缩小后轮廓清楚）
      → 去背景后存为 `assets/reference/chibi_base.png`，之后所有状态都以它为 image_1 固定头身比与 1024² 画布
- [x] `--cutout`：Q 版提示词偶尔出白底，用 Qwen-Image-2.1 去背景补成 RGBA，边缘干净（深色底下无白边）
- [x] 正常头身的 9 张试跑图移到 `outputs/derive_normal/`（不再使用）
- [ ] 全量派生（10 状态 × 4 seeds，`scripts/run_batch.ps1`，后台低功耗运行）→ 人工挑图
- [ ] 数据集打标 → Illustrious LoRA 训练
- [ ] 确定桌宠渲染方式（sprite / Live2D）→ 素材规范
- [ ] GitHub 推送（需在本机完成 GitHub 登录）
