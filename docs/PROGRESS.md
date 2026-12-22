# 进度

## 2026-11-30
- [x] 建立项目文件夹（OneDrive `claude/claude-ojousama`（原名 claude-ojousama，2026-12-01 改名））与 GitHub 仓库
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
- [x] 用户授权自动推进：Claude 审图决策（见 docs/AUTOPILOT.md）
- [x] Round 1：40 张派生审图，选定 8 个关键帧，blink 作废改用编辑，drag 重跑（docs/review/round1.md）
- [x] `scripts/anim.py`：关键帧局部编辑出眨眼/闭嘴帧 + pout/sad 表情修正，只贴回头部差异区域
- [x] `scripts/package.py`：**sprite v1** —— 9 状态 12 帧，512² 透明 PNG + sheet + manifest.json + preview.gif（docs/review/round2.md）
- [x] **sprite v2**：happy/sad/shy/pout 眨眼帧；walk 三帧（anim.py 新增下半身区域编辑）；10 状态 19 帧（docs/review/round3.md）
- [ ] 可选：LoRA（需要大量新姿势/换装时）、更多状态（挥手、吃东西等）
- [ ] 确定桌宠渲染方式（sprite / Live2D）→ 素材规范
- [ ] GitHub 推送（需在本机完成 GitHub 登录）

## 2026-11-30 夜 — 12-01
- [x] Electron 桌宠（app/）+ 8 段循环视频（Wan 2.2 首尾同帧）
- [x] 修切换闪暗（预乘插值淡化 + 视频首帧保持），探针复测无跌落
- [x] 走路改为左右侧身原地走循环（20 步完整模型，靴子色斑后处理）
- [x] 所有循环接缝缓入首帧（跳变 3–5× → 0.1–0.2×）
- [x] 20 段过渡动画：状态之间不再淡入淡出，角色始终连贯（docs/review/round5.md）
- [x] 走路滑步原理性解决：世界坐标走路片段（她在固定镜头里真的走过去）+ 全屏透明覆盖层 app，踩地脚在屏幕上原地不动（docs/review/round6.md）
- [x] Claude Code 状态联动：HTTP 钩子（Claude Code 直接 POST 到桌宠本机端口，不另起进程；CLI 已升到 2.1.333） → 工作中看书 + 灰气泡显示当前步骤、需要确认时朝你喊 + 橙色气泡 + 系统通知、完成时开心 + 绿色气泡显示回复开头（托盘菜单一键连接/断开）
- [x] Cowork 本地会话：只读跟踪 audit.jsonl（app/cowork-watch.js），与 Claude Code 钩子共用气泡；云端 Cowork 会话本机无日志，暂不支持
- [x] Round 7：嘴只在说话/大笑时动（--quality + 闭嘴提示，重做 6 个循环 + 9 段过渡）；新静息 idle（几乎不动、会眨眼）；说话必配气泡；行为改为静息为主、低频动作；散步原地往返、转身时吸收步幅残差（docs/review/round7.md）
- [x] 借鉴 Agent-Musume 第一批：静息小动作 5 个（扶头花、偷瞄、抬颌轻哼、伸懒腰、打盹惊醒），一次性片段 act_*
- [x] 项目改名 claude-pet → claude-ojousama（GitHub、文件夹、说明）
- [x] Agent-Musume 第二批：改文件时写字（新 write 状态）、完成点赞、出错捂脸、确认等太久再提醒、深夜劝睡
- [x] 眼睛返工：write↔idle、write→think、act_done、act_oops 出现眼皮错乱/一睁一闭，加 EYE_NEG 负面词各重生成 2 版，逐帧放大眼睛验收后全部选 v3；**教训：验收必须逐帧放大看眼睛，不能只看 8 帧缩略图**（D:\AI\eye_audit.py）
- [ ] Agent-Musume 第三批：饭点和节日
- [ ] 想法：happy 关键帧补上书；挥手；开机自启

## 2026-12-02
- [x] 新生成流程（灰底 + BiRefNet 抠图 + 颜色锁 + 生成时统一头身），验收流程整理成 docs/ACCEPTANCE.md
- [x] 重做批次 retake1 验收：站立静息 idle 换成 r1（80 帧眨 3 次，旧版发梢有橄榄绿色边），看书 think 换成 r1（眨眼干净，接缝 0.92）；过渡 idle↔walk_right、idle→write 换新版；衔接处身高误差 ≤0.3 %、头宽误差 ≤2.7 %；散步探针 4/4 回到原位
- [x] 走路 4 个候选全部退回（两版原地踏步、一版中途变成橙色剪影、一版接缝误差 13.98），保留旧版；当晚 00:30 起用固定步幅模式（world.py --match）重做（D:\AI\run_retake2.ps1，log outputs/retake2.log）
- [x] 在气泡里批准 / 拒绝：Claude Code 走 PermissionRequest 钩子，Claude Desktop 经 M5StickC PLUS2 Hardware Buddy 的 USB 串口转发（hardware/README.md，固件补丁同时修了配对瞬间内存不足崩溃）
- [x] QA 工具：scripts/qa/overview.py（8 帧全身总览 + 首中尾颜色）、scripts/qa/eye_zoom.py（指定帧眼睛放大）
- [x] （12-09 已修：两个视频轮流播，探针 0 次 STALL，循环周期 5.01 s）已知 P2：站立循环每次回到开头几乎都会 STALL 一帧（保留上一帧，轻微停顿），以后考虑双缓冲视频
- [ ] 走路改用姿态控制（Wan2.2 Fun Control + SDPose）作为下一个备选

## 2026-12-03
- [x] 睡觉重做（用户：头部大小不对劲）：旧的睡醒站起头先放大 15 % 再缩小 13 %。换上新流程的睡觉循环（s1，头大小每帧稳定）、睡醒站起（s2，先揉眼睛再站起）、坐下睡着（s3）
- [x] 走路换新：向左 p1（304 px/40 帧，loop_err 9.22）、向右 p2（318 px/64 帧，loop_err 7.23），每周期位移差 4.6 %，散步 4/4 回原位；两个方向速度不同（7.6 vs 5.0 px/帧，P2）
- [x] tone.py：循环内部改成逐帧色调曲线对齐第 0 帧（新睡觉循环黑色部分中段发灰 16→48）；所有片段重新统一
- [x] pet.js：过渡播放中换了目标时，从该过渡的终点重新接过渡（不再直接跳）；循环重新开始的计数也看 currentTime（两步散步时会往回闪一个步幅）
- [x] QA：face_size --curve、head_strip、screen_side、feet_strip（看脚有没有打滑）、figjump（屏幕上逐帧位置）、overview @范围
- [x] （12-09 已修：向左 0.81 倍速、向右 1.24 倍速播放，屏幕实测 53.5 / 53.3–54.5 px/s；脚跟着媒体时间走，不打滑）走路以后改姿态控制，统一左右速度- [x] 说话（62cff23）、开心（新流程）换上；眨眼改成自然频率（scripts/blinks.py：站着 15 次/分、说话 14、看书 7，太长的眨眼不用）；过渡首尾按整条色调曲线对齐相邻循环（接上循环时不再暗一下）
- 12-03 晚：shy 循环 d1、shy__idle d1 装入；idle__shy d1 退回（f4–12 瞳孔消失），保留旧的，明早看 d2。眨眼编辑改为贴睁眼（不再剪帧），idle/talk/think/shy 重建：每分钟 12/15/6/12 次，cutcheck 无新增跳变，屏幕实测站立头发 0.5 秒内最大摆动 0.9，切换窗口除旧 idle__shy（缓慢 4.7）外都在 ±3 内。
- 12-03 21:30 用户否决眨眼事后编辑。idle/talk/think/shy 暂时退回未编辑原片（眨得偏多，idle 原片自带一次半眨）；改为生成时定眨眼次数（提示词变体 + blink_count.py 验收 + pet.js 每循环随机挑 take）。D:\AI\run_day4.ps1 00:30 起：idle#1/#2/#0、talk#1/#2、think#0/#1、shy#1/#2，每个最多 3 个种子，然后 pout/sad。
- 12-03 21:50 用户：5 秒眨一次就好，过渡也交给我。blink_audit：42 条里 21 条不合格（所有静息循环、9 条过渡、act_flower/hmph）。D:\AI\run_redo.ps1（日志 outputs\redo.log，take 在 basic\<名>_x<k>）：8 个循环 #1 → 11 条过渡 → 7 个 act，每条至多 3 个种子直到过 blink_count；18:00–00:30 和周末 9:00–18:00 不用 GPU。
- 12-03 22:05 保留素材体检：交接处大小差 <1%、头 <2.3%（走路转头）；片内头大小只有要重做的和走路过渡超 5%，逐帧看是转头不是变大；交接亮度差 ≤2.1；走路/睡觉循环头发亮度与站立差 ≤2。保留的都不用重做。本周末白天也跑。
- 12-04 08:20 第一轮夜跑 7 条自动 0 过：睁开度阈值把干净眨眼（睫毛粗，闭眼也 0.6–0.72）判成半眨，已取消自动判半眨，改人眼看 eye_zoom；模型常眨两次或闭眼几帧，#1 提示词加强。idle 换成 idle_x3（1 次 4 帧干净眨眼，h 558–559，头同旧）。屏幕：站立 0.5 s 内最大摆动 0.82，切换窗口均为缓变（旧 idle__shy 5.3 待重做）。run_redo2.ps1 已排（循环最多 6 种子、过渡 5）。
- 12-04 16:40 说话 6 个种子都没有恰好眨一次（多为两次）；x4 看似不眨实为 ^^ 闭眼笑 3 秒——检测基准改为 max(中位数, 关键帧首尾)。新规则：一条眨一次，或「不眨 + 眨两次」两条配对随机播（平均 5 秒一次）。run_redo3.ps1 接手。
- 12-04 17:35 用户同意说话时眨两次（真人说话本来就眨得多）。talk 换成 talk_x6（两次干净眨眼 f6-8、f52-54，相隔 2.9 秒），已统一亮度。
- 12-04 23:15 用户提前放出 GPU（D:\AI\gpu_free_until.txt 可临时解除 18:00–00:30 限制）。看书换成 think_x2（一次干净眨眼），已统一亮度。
- 12-05 08:05 写字换成 write_x2（一次干净眨眼），已统一亮度。害羞 6 条：两条眨两次（干净），其余都是 ^^ 闭眼笑 1–2 秒。
- 12-05 09:05 用户同意害羞保留现有 d1（每 5 秒两次干净眨眼）。害羞新生成 7 条都是 ^^ 闭眼笑，blink_class 会漏判这种闭眼，每条必须整片逐帧看。下一个：开心。
- 12-05 16:35 开心换成 happy_x4（蹦跳时两次干净的 ^^ 笑眼，接缝干净），已统一亮度。^^ 笑眼 / 撅嘴闭眼哼 / 流泪闭眼算表情不算眨眼；撅嘴、难过各最多 4 条人工挑。
- 12-05 20:00 隐藏/显示：托盘图标左键切换，托盘和她身上的右键菜单第一项。隐藏时窗口和动画都停；有批准请求时自动出来，处理完再藏回去（实测：假请求进来 5 秒内出现，回应后隐藏）。测试开关 CLAUDE_PET_PROBE=hide。
- 12-05 21:55 撅嘴换成 pout_x4（短促闭眼哼约 0.7 秒，其余睁眼斜瞪，一次干净眨眼）。21:26 电脑重启，队列/ComfyUI/桌宠已手动拉起；下一步难过（00:30 起）。
- 12-05 22:30 用户：除待机/看书/睡觉外整个人尺寸都变了，不行。原因：12-01 的状态关键帧头比待机大 9–22%（derive 公共提示词「大头小身」），KF_SCALE 为对齐头把整个人缩小 4–13%。修正：说话/开心/害羞/鼓腮/委屈/写字的关键帧改为以待机关键帧为底图的 Qwen 编辑（高度、头宽都在待机 ±0.5% 内，scripts/kf_matte.py、qa/kf_proportions.py、qa/kf_candidates.py），KF_SCALE 只留 sleep。旧关键帧在 outputs/frames_v2_bak。这些状态的循环和过渡全部重做：D:\\AI\\run_redo4.ps1（每状态循环 3 条 + 两向过渡各 2 条，take 名 _k<n>）。
- 12-06 13:45 说话一套（新关键帧）装好：循环 talk_k3（接缝过渡缩到 2 帧去掉嘴部重影，SEAM_K talk=2）、idle__talk_k1、talk__idle_k2。整个人大小与待机一致（交接处高度 0.998–1.000）。发现 bug：tone.py 的过渡备份名是 trans__<名>.webm，漏挪会让 tone.py 用旧过渡覆盖新的；install_take.py（副本 scripts/qa/install_take.py）现在自动挪走三种备份。
- 12-06 17:30 开心一套（新关键帧）装好：happy_k1、idle__happy_k1、happy__idle_k1，大小与待机一致。剩写字/害羞/鼓腮/委屈（run_redo4 继续，00:30 起）。
- 12-07 16:35 害羞一套（新关键帧）装好：shy_k1、idle__shy_k1、shy__idle_k1，大小与待机一致。写字等 idle__write 和看书↔写字新过渡（run_redo4 尾 + run_redo5）一起装。队列改为无窗口启动（D:\\AI\\start_hidden.ps1），之前两次停都是可见命令行窗口被 ^C。
- 12-08 08:15 撅嘴、难过两套（新关键帧）装好：pout_k1 + idle__pout_k1 + pout__idle_k1；sad_k3 + idle__sad_k1 + sad__idle_k1，整体尺寸与待机一致。剩写字一套（等 run_redo6 的 think__write）和 act_* 动作。
- 12-08 09:35 写字一套（新关键帧）装好：write_k3 + idle__write_k4 + write__idle_k2 + think__write_k5 + write__think_k2。全部状态重做完成；下一步 7 个 act_*。
- 12-08 13:50 act_* 第一轮：点赞、害羞挡脸、伸懒腰、打瞌睡（k1）装好。整理花饰、偷看先留着备选，哼重做；等 k2。
- 12-08 14:00 整理花饰 act_flower_k2 装好（全程睁眼）。剩偷看、哼。
- 12-08 15:55 哼 act_hmph_k3、偷看 act_peek_k1 装好。素材全部重做完成；最终验收：所有接头身高 0.997–1.008，整轮屏幕实测亮度窗口最大 4.1，站姿各状态与待机同大（思考 +1.6% 为用户认可）。
- 12-09 00:30 说话重做（用户：斗鸡眼、表情不像正常人）：新关键帧 talk_p2_00002，talk_n3 + idle__talk_n2 + talk__idle_n1（临时，退出过渡再出种子）。
- 12-09 07:40 退出说话过渡换成 talk__idle_n5（一次干净的双眼快眨）。说话一套定版。
- 12-09 14:05 按新标准全量复查；思考进出过渡换成 idle__think_n2、think__idle_n2（旧的有慢闭眼）。说话眨眼版 n4–n7 都不合格（笑、wink），保留不眨眼的 talk_n3。
- 12-09 14:55 P2 两项代码修好：循环双缓冲（不再每圈卡一帧）；左右走路播放速度对齐。
- 12-09 17:30 按时间出现的动作（第三批）首批装好：早茶 act_tea、晚饭 act_dinner、元旦 act_newyear。圣诞（礼物凭空出现）、冬至（多眨一下）、午饭（便当凭空出现+眨眼）等第二轮。
- 12-10 07:50 开心→待机过渡换成 happy__idle_h3（用户：表情奇怪，自然回到待机）。圣诞 act_xmas_t2 装上（礼物从身后拿出）。电脑 00:33 被 Windows 更新重启，06:34 恢复队列。

## 12-10 / 12-11：新的工作姿势 ponder、search；午饭动作；联动

- 关键帧 ponder_p_00003（托腮思考）、search_p_00002（放大镜查书），大小都在待机 ±1% 内
- 已装：ponder_g1、search_g1；过渡 idle__ponder_g1、ponder__idle_g1、ponder__think_g1、idle__search_g1、search__idle_g1、
  think__search_g2、search__think_g2；接头 0.995–1.004，屏幕实测头发亮度窗口 ≤4.9（进出 think，think 本身偏暗）
- 淘汰：ponder_g2（闭眼 11–18、57–65 帧）、search_g2（74–76 帧放大镜重影）、idle__ponder_g2（闭眼 11–13）、
  think__search_g1（眨眼 7–8）、search__think_g1（4–7 帧闭眼且不对称）
- act_lunch = t5（便当从身后拿出再收回，全程睁眼）
- 联动（app/renderer/claude.js）：提交问题到第一个工具之间 → ponder；Grep / Glob / WebSearch / WebFetch / ToolSearch → search；
  Edit 类 → write；其余（Bash、Read…）→ think；PreCompact 只换气泡文字「整理笔记中…」。假事件实测顺序正确
  （D:\AI\hooktest_poses.ps1）。hooks-install.js 的事件表加了 PreCompact：旧安装仍算已连接，托盘多一项「更新 Claude Code 联动」
- 循环变体：write_v2、think_v2 未采用；v3、v4 在出

## 12-11 下午：写字变体、两条过渡、变体无缝交接

- write~2 = write_v4（一次对称眨眼，11–12 帧）：第一条循环变体。clips.json 里 `"write~2": {..., "variant_of": "write"}`，
  文件 assets/clips/write~2.webm；`python scripts/tone.py write~2` 可直接处理
- 变体原来用普通 video，每次循环结束 startVideo() 会 seek，屏幕上每圈卡一帧（42 秒 11 次 STALL）。改成
  `LoopVideo(src, false)`：同一条再播用 swap()，换另一条用 resume()/park()，都从已解码的第 0 帧起播。复测 8 圈 0 次 STALL
- think__search = g4（不眨眼、无硬切）；write__idle = f6（一帧眨眼，接头 1.000）。f5 结尾头宽 0.985，不合格
- 未采用：write_v3（眨眼有灰色残影、不对称）、think_v3（闭眼 23–40 帧）、think_v4（闭眼 4–7 帧共 4 帧，超过 3 帧）
- 探针里的 STALL 要看时间：启动后第 1 秒内（视频还在加载）的不算，12-11 上午以为是循环卡顿，其实全是启动时的

## 12-14 ~ 12-15：看书重画后的写字过渡

- write~3 = write_v8（f22 一帧对称眨眼，f23 半眨）。v6 单眼眨、v7 ^^ 表情、v9 两次眨眼重新睁开不对称，未采用
- 失误：12-14 上午审的 think__write k1–k5、write__think k1–k2 其实是 12-08 旧关键帧的片子——队列碰到已存在的 tag 会跳过。
  改用新字母 m 重出（redo27/28）。以后换关键帧必须换 tag 字母
- think__write = m1（f22–23 闭、f24 半，对称眨眼；首末帧 ≤1px）；write__think = m2（f4 闭、f5 半）。
  未采用：think__write m2（f8–14 握笔的手变形）、m3（f24–28 眯眼+闭眼）、m4（f4/f30 有接近硬切的跳变）；
  write__think m1（f30–31 半闭带残影）、m3（f19 硬切）
- 重新写回 trans.json，路线恢复写字↔看书直接过渡，hooktest_poses 实测 write → write__think → think
## 12-15：走路重出，发边问题的真正原因

- 用户嫌走路发边差，原以为要重出。逐级对比 Wan 原始帧 → world.py 抠图后（12-13 起是 crop matte）→ tone 后：
  前两步都干净，坏在 tone 对 world 片子调用的 walk_edges.restore（12-13 为旧的整幅抠图写的）。
  它在新抠图上把描边削成锯齿、撕毛白色发带尾巴、切掉散发
- world.py 新片子 meta 带 `"matte": "crop"`；tone.py 对这类片子不跑 restore，只跑 `walk_edges.cool_hair`：
  Wan 会把发丝背光面画成青绿 / 灰 / 发黑斑，这一步把这些像素改成最近的橙色头发、保留明暗，透明度不动
- 新装：walk_left = w2（36 帧 / 318 px，落地脚滑动中位 0.6 px）；walk_right = w1（64 帧 / 304 px，1.4 px）；
  idle__walk_left = w2，walk_left__idle = w3，walk_right__walk_left = w1。pet.js RATE 0.70 / 1.30，屏幕速度不变
- 往左走脸那侧最外缘还有少量深色斑点（和旧版相当）
- 淘汰：walk_left w1（青绿发丝）；idle__walk_left w1（f22–24 一窜）、w3（末尾朝向来回闪）；walk_left__idle w1、w2
  （前 10 帧朝向来回闪）；idle__walk_right w1（先往左走）、w2（闭眼 4 帧）；walk_right__idle w1（f15–17 两眼不齐带残影）、
  w2（闭眼 f4–12）；walk_left__walk_right w1（f13–14 单眼眯）
- 还是旧的：idle__walk_right、walk_right__idle、walk_left__walk_right
- 新工具：D:\AI\walk_cmp.py、walk_zoom.py、raw_zoom(L).py、strip.py（全帧看朝向/窜动）、footslip.py（落地脚滑动）。
  world 片子的 track_x 步长交替大小 = 朝向来回闪；cutcheck 偶数帧连续超标也是同一个问题
## 12-15 晚：托盘「动作」「大小」，看书闪亮度

- 托盘的状态列表收进「动作」子菜单，加了写字 / 托腮思考 / 查书；「大小」子菜单 70–150%，存在
  %APPDATA%\claude-ojousama\settings.json，切换后页面重新加载（pet.js ZOOM：画布、S、FOOT、PIVOT、zz、气泡锚点一起缩放）
- 看书亮度不稳：think 原片很平，是调色造成的。palette.measure 的白色读数要 >100 个像素，think 的袖子正好卡在边上，
  80 帧里只有 5 帧读到（246），其余回落成目标值 237 → 这 5 帧所有浅色像素 −9，单帧变暗。另外 idle 的白色读数本身会跳
  （f7→f8 240.5→231.9，原片没变）。改法见 palette.py fill_materials / runmed；整身逐帧最大跳动 think 2.12→0.58、
  sleep 2.26→0.65、write 2.06→0.54；屏幕实测进出看书 / 写字头发亮度窗口 ≤2.0（以前 3–4.5）
## 12-16：写字视线朝书（新关键帧）

- 用户 12-15 晚：写字时眼睛没看书。原 write_p_00004 视线看屏幕（提示词写了 eyes on the page，Qwen 没照做）
- 以 write_p_00004 为图 1 只改视线（derive_states write_g），8 张里选 write_g_00004：两眼往左下看书页/笔尖。
  原图整体小 3.4%，等比放大 1.035、脚对齐 → 身高 0.999、头宽 1.000（旧写字头宽 0.955）。旧关键帧在 outputs/stale_bak/write_kf_pre_1216
- redo33 出 4 条循环 + 4 段过渡各 2 条。装：write = g1（f48–49 对称眨眼）、write~2 = g3（f14–15、f61–62 对称眨眼）；
  idle__write g1、write__idle g1、think__write g1（f12 半眯一帧）、write__think g1（f8–10 对称闭眼 3 帧）
- 淘汰：write g2（f6–7、f29–30、f52 单眼）、g4（f24–28 闭眼 5 帧）；idle__write g2（f21 头突然转）、write__idle g2（f28–31 闭眼带残影）、
  think__write g2（f21–22 跳）、write__think g2（f27 单眼眯）
- 旧 write~3（v8，旧关键帧）撤下，文件在 outputs/stale_bak/write3_oldkf_1216；第三条变体在补出
- hooktest：write → write__think → think 直接过渡；40 秒 write / write~2 都轮到。屏幕头发亮度：idle__write 窗口 3.4、write 2.9
  （低头后头发受光面变少，原来就有 3 左右）
- 写字第三条变体补出 g5–g8 全部不合格（g5 闭眼 f23–30；g6 单眼 f15、f53；g7 f35–37、f50–55 闭眼；g8 f5–9、f53–56 闭眼），
  按计划停止补出，写字只用 write、write~2 两条
## 12-21：点击回应、安静模式、写字第三条、往右走过渡

- 点她：开心 / 害羞 / 拿花 / 偷看 / 哼 轮换，不连着两次一样；小动作立刻淡入（playActNow，不等待机循环到头）。
  8 秒内戳 4 下 → 鼓腮，回待机后说一句（超过一分钟才轮到就不说）
- 托盘「安静 30 分钟 / 取消安静」：不自己做动作、不闲聊、不演饭点节日；Claude 姿势、气泡、批准照常；切换大小后保持
- 测试：CLAUDE_PET_PROBE=click（PowerShell 模拟鼠标点不到桌宠，原因没查）
- 写字第三条：write#1（要求眨一次眼）在半垂眼皮的关键帧上老是变成闭眼/单眼，改 write#0（不眨眼、眼皮保持关键帧那样）。
  h1 单眼 f37–38、f49–51 淘汰；write~3 = h2（f20–22、f44–46 两次对称闭眼）。40 秒写字三条都轮到
- 走路：idle__walk_right = w4（f5–10 往左挪 21 px 再起步，像重心转移，屏幕上约 12 px；f8–9 对称闭眼）、
  walk_right__idle = w4。淘汰：idle__walk_right w3（闭眼 f14–17）、walk_right__idle w3（f9–10 残影）、
  walk_left__walk_right w2（闭眼 f10–17）、w3（末帧 f31 残影）。walk_left__walk_right 仍是旧的
## 12-22：节日动作（節分、花見）、往右转身

- 节日动作不需要新关键帧：act 片子首尾都是待机关键帧（之前写错了）。日期在 pet.js TIMED：節分 2027-02-03、花見 03-27～04-05、
  七夕 07-07、赏月 2027-09-15；没有片子的不演也不说话
- 装：act_setsubun = t2（豆子木盒从书后拿出、放回，全程睁眼）、act_hanami = t3（樱花枝；f4 与 f27–29 对称闭眼）
- 淘汰：setsubun t1（f22–38 闭眼）、t3（盒子过大、残影）；hanami t1（花枝消失、头发残影）、t2（凭空出现、闭眼久）；
  tanabata t1（竹枝和彩带出入时变形，f3 手糊）、t2（纸条上有假字）、t3（闭眼、残影）；
  tsukimi t1（f3→f4 团子凭空出现，f10→12 托盘突变，两次闭眼 3 帧）、t2（残影）、t3（团子在盘上长出来）
- 七夕、赏月改成一个硬的小道具再出（act_tanabata#2 一张硬纸签、act_tsukimi#2 一盒团子）：round 38，u1/u2
- walk_left__walk_right = w5（最后一条旧抠图的过渡换掉；旧的转身中途书会消失两帧）。w5 在 f20→21 书换手，步子最大一格 10.0，旧的最大 12.1；
  淘汰 w4（f31 脸残影）、w6（朝向来回跳）
- 屏幕实测：头发亮度窗口 節分 1.3、花見 1.8；散步往返 4 次，切换处位移 0 px
- 测试：CLAUDE_PET_PROBE=lum:act_X,act_X 可以指定动作

### 12-22 傍晚：七夕、赏月装好；动作片尾重影的原因

- act 片子反复在 f40–45 出现重影，是 clip.py 的收尾叠化（最后 8 帧往第 0 帧淡入）造成的：那时她还在动，叠出两层轮廓。原始帧是干净的。
  改：动作片子只在已经停稳的尾帧里叠化（clip.settled，停稳 = 相邻帧差 <1.2；没停稳就不叠）
- D:\AI\reseam.py：用保存的原始帧和抠图重新编码，不占显卡
- 装：act_tanabata = u1（叠化 0 帧，换编码后叫 u1n）、act_tsukimi = u1（7 帧，u1n；f2–4、f32–34 对称闭眼）、act_hanami 换成 t3n（4 帧，原来 f42–43 有轻微重影）
- 淘汰：tanabata u2（裙子上有浮着的黑色碎叶）、tsukimi u2（盒子边缘糊、半闭眼）
- 其余 12 个已装动作看过最后 9 帧，都是停稳后才叠化，不用重做
- 屏幕头发亮度窗口：七夕 1.7、赏月 2.3、花見 1.8
