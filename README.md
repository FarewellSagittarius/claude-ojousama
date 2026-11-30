# claude-pet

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
