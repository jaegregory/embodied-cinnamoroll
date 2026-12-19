# Live Studio · R6 桌面管家

## 启动与验证

在 Ubuntu-24.04 的 WSL 终端执行下列命令。显式指定备用端口，保留原 8788 进程。

~~~bash
cd /mnt/d/Workspace/01_Projects/玩偶/sim/live_studio
source ~/venvs/cinnamoroll-sim/bin/activate
STUDIO_PORT=8789 python server.py
~~~

打开 [工作台](http://127.0.0.1:8789/) 和 [健康接口](http://127.0.0.1:8789/api/health)。新版应返回 r6_final.xml，mode 为 local 或 cloud。旧后端仍读取本页时会保留旧 X-Ray 并隐藏管家。单机使用，保持 127.0.0.1 监听和单进程。页面沿用原有 Three.js CDN，首次打开需要网络。

不配置密钥即可本地交互。试说「添加待办 买牛奶」「查看日程」「十秒后提醒我喝水」「明天下午三点半提醒我开会」「记住我喜欢无糖红茶」「我喜欢什么」「我回来了」「拍耳」「抬头」。每次回复包含口语文本和动作。提醒使用北京时间，仅支持一次性提醒，页面在线时每秒检查，离线到期会在下次连接补发，不提供系统级后台通知。

语音识别按键启动，识别文字先进入输入框，确认后发送。播报默认关闭。浏览器不支持识别或拒绝麦克风时仍可打字。浏览器的识别实现可能联网，本地 Mock 仅表示不调用云端语言模型。

## 可选云端

在启动服务的同一个 WSL 终端中配置。请将模型名替换成账户可用、支持工具调用的模型 ID。地址可填基础路径（含供应商所需的 /v1）或完整 /chat/completions 地址。服务按 Chat Completions 的 tools 和 tool_calls 协议调用。远端使用 HTTPS，回环地址可用 HTTP。

~~~bash
export LLM_BASE_URL=https://api.deepseek.com
export LLM_MODEL=deepseek-chat
read -rsp 'LLM API key: ' LLM_API_KEY; echo
export LLM_API_KEY
STUDIO_PORT=8789 python server.py
~~~

移除密钥后重启即可恢复本地模式。密钥不返回前端。首次云请求失败时用本地解析器，已执行工具后若第二次请求失败，优先显示真实工具结果，避免重复写入。

首次写入自动建立 ai_motion/butler_memory.json，保存待办、提醒、送达状态与事实，明文仅供本机个人使用。测试可用 BUTLER_MEMORY_PATH 指到临时位置。云模式会把消息、当前连接最近四轮对话以及模型请求的工具结果发给指定服务，不要录入凭据。启用前请确认服务可信。

## 物理与测试边界

- 服务端加载 sim/verify_r6_final/r6_final.xml，调用 rl/plush_env.py 的 r6_neck_ik。500 Hz 物理积分，目标 50 Hz 遥测。Track A、毛绒阻力、残差补偿、注视、摸头、拍手、待机、纯净录屏和 A/B 按钮保留。
- X-Ray 通过 /api/r6/parts 读取 XML 引用的 27 件机构网格，保留局部偏移、毫米到米换算及坐标变换，使用每帧刚体位置与四元数。20 mm 摇臂、62 mm 杆长在测试中由世界坐标计算。耳尖取网格外侧顶点。外层 GLB 保留原造型，透视模式按 225 mm 参考高度缩放。柔性蒙皮是视觉近似。
- 运行 python test_studio.py 进行五组离线测试。使用临时记忆、随机端口及模拟兼容接口，覆盖工具写入和重读、错误回退、动作与联动、逐顶点几何对照及真实 WebSocket 提醒。不会连接真实计费接口或操作 8788。浏览器手测可发送「十秒后提醒我喝水」，观察回复、动作、到时提醒及静音开关。
