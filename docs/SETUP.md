# 本机环境（D:\AI，仓库外）

| 组件 | 路径 | 版本 |
|---|---|---|
| Git | `C:\Program Files\Git` | 2.56.1 |
| ComfyUI | `D:\AI\ComfyUI`（`.venv`） | master @ 77a66bf（2026-11-29），torch 2.14.1+cu130 |
| kohya sd-scripts | `D:\AI\kohya`（`.venv`） | @ 88ff6b5（2026-11-23），torch 2.11.0+cu128 |
| 上游参考 | `D:\AI\ai-chan-sheets` | 稀疏克隆，仅 Claude 娘 |

> ComfyUI 在 cu128 下启动会警告 Blackwell 性能差，已换 cu130 构建。

## 模型（`D:\AI\ComfyUI\models`）
- `diffusion_models/qwen_image_2.1_int8_convrot.safetensors`（7.3GB）
- `text_encoders/qwen3vl_8b_int8_convrot.safetensors`（9.4GB）
- `vae/qwen_image_2.1_vae_bf16.safetensors`（0.7GB）
- `loras/p_q_image_2.1_8_steps_v0.1_comfyui_bf16.safetensors`（加速 LoRA，8 步 cfg 1，暂未使用）
- `checkpoints/Illustrious-XL-v2.0.safetensors`（6.9GB，LoRA 底模）

来源：Hugging Face `Comfy-Org/Qwen-Image-2.1`（Qwen Research License）、`OnomaAIResearch/Illustrious-XL-v2.0`。

## 启动 ComfyUI
```powershell
cd D:\AI\ComfyUI
.\.venv\Scripts\python.exe main.py --listen 127.0.0.1 --port 8188
```
参考图需放到 `ComfyUI\input\claude\`：
```powershell
Copy-Item refs\claude\*.png D:\AI\ComfyUI\input\claude\
```

## 派生
```powershell
python -X utf8 scripts\derive.py              # 全部状态 × 4 seeds
python -X utf8 scripts\derive.py sleep -n 2   # 指定状态
```
状态与提示词在 `scripts/derive_states.json`。实测：首张含加载 82s，显存约 9GB，输出 768×1376 RGBA。
