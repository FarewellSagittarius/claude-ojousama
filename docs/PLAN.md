# 方案（2026-11-30）

## 硬件约束
RTX 5090 Laptop：24GB 显存，功耗墙远低于桌面版（实际算力约桌面版一半多）。
长时间出图/训练需插电 + 性能模式。系统内存 64GB，可承受文本编码器卸载。

## 模型选型

| 环节 | 选择 | 理由 | 备选 |
|---|---|---|---|
| 派生 | Qwen-Image-2.1 int8（7B DiT + Qwen3-VL 8B，int8 约 16GiB） | 最多 10 张参考图、原生 RGBA、24GB 可放下 | Qwen-Image-Edit-2511（Apache 2.0，20B，需 GGUF） |
| LoRA 底模 | Illustrious XL v2.0（SDXL） | 动漫角色 LoRA 生态最大、24GB 训练宽裕 | Anima-Base（更新、更小，生态较小） |
| 训练器 | kohya sd-scripts | SDXL 角色 LoRA 最成熟 | OneTrainer |
| 动画（可选） | Wan 2.2 TI2V-5B @480P | 开放权重中最新；A14B 在 24GB 不现实 | 只画关键帧 |
| 抠图 | Qwen-Image-2.1 直出 RGBA；不够干净时 BiRefNet | | |

未采用：FLUX.2 [dev]（32B，24GB 笔记本过重）；Wan 3.0（仅 API）。

## 许可证注意
- 上游素材 CC BY-NC-SA 4.0：本仓库衍生物须同许可、署名、非商用。
- **Qwen-Image-2.1 为 Qwen Research License（仅研究/评估）**。若素材要用于公司内部正式部署或分发，
  派生步骤改用 Apache 2.0 的 Qwen-Image-Edit-2511。

## 桌宠状态清单（初版）
idle（待机呼吸）· blink（眨眼）· talk（说话）· think（思考/翻书）· happy · shy · pout（鼓腮）·
sleep（打瞌睡）· drag（被拖拽悬空）· fall/land（落地）

## 素材规范（待定，依桌宠渲染方式而定）
- 逐帧 sprite：统一画布（如 512×768）、同一落脚锚点、透明 PNG
- Live2D/Spine：需拆部件图层（可试 Qwen-Image-Layered）
