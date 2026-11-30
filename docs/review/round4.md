# Round 4 审图（循环视频 + Electron 桌宠）

## 视频循环（`scripts/clip.py`，Wan 2.2 I2V 14B fp8 + lightx2v 4 步，首尾同一关键帧）
640², 80 帧 @16fps（5 秒），绿底生成 → 抠像 + 去绿溢色 → 透明 VP9 WebM。每段约 2–4 分钟。

| 状态 | 结果 | 备注 |
|---|---|---|
| idle | ✅ 歪头、眨眼、单眼 wink、头发摆动 | 首尾帧差 6.7/255，循环无跳变 |
| think | ✅ 视线在书页上移动、眨眼 | |
| talk | ✅ 张合口型 + 手势 | |
| happy | ✅ 眯眼笑、小幅弹跳 | app 里关掉了程序化 hop，避免双重弹跳 |
| shy | ✅ 书挡脸 → 放下露出笑脸 → 再挡上 | |
| pout | ✅ 抱臂、闭眼"哼"、转头 | |
| sad | ✅ 闭眼抽泣、泪光 | |
| sleep | ⚠️ 打瞌睡点头；中间有一下半睁眼 | 像被吵醒又睡过去，接受 |

抠像：角色设计里没有绿色，所以对全图做 G≤max(R,B) 的去溢色是安全的；深色底上 2× 放大检查头发边缘干净。

## Electron 桌宠（`app/`）
- 自动截图测试（CLAUDE_PET_SNAP）：idle 视频、walk、sleep、happy、talk 都在窗口里正确对齐脚底
- 修掉的 bug：Windows 分数缩放下反复 `setPosition()` 会让窗口宽度漂移，散步时人物被横向压扁 → 改用 `setBounds()` 固定尺寸
- 高 DPI：canvas 按 devicePixelRatio 放大，避免糊
- walk / drag / 跌落仍用 sprite + 程序动画（视频不适合与窗口平移、钟摆物理叠加）

## dsh-desktop-pet 导出
`dsh-pet/claude-chan/`：1536×1872、8×9 格 192×208，9 行全部填充、无越界。
waving 暂用"抬手说话"两帧代替（专门的挥手帧还没做）。
