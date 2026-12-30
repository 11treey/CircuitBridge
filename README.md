## DeepSeek 图片识别实测
默认模型 deepseek-flash。Windows 安装 pywin32 后双击 UpdateDeepSeek.cmd 保存或更换个人凭据。也可以设置 DEEPSEEK_API_KEY，环境变量优先。只有默认官方地址使用该凭据。Studio 选择「模型识别」会在确认后上传图片。命令行测试会直接发送两张样图并产生 API 费用。

    python check_deepseek.py timer pinlist

2026-12-30 两例的器件库名称及按脚号排序的网络与本地参考一致，详见 *.deepseek.json。首次引脚表要求复核，补充显式脚号规则后通过。首次 timer 输出保存在 timer.build-input.json，已用于实际工程回读。比对不包含坐标、旋转或电路性能。模型输出可能随版本变化。

## Studio / 本地界面
在 Windows 安装带 tkinter 的 Python、嘉立创专业版和下列依赖，双击 Studio.cmd。工程默认写入 Documents/LCEDA-Pro/projects 下的新 CB_ 目录。

    python -m pip install numpy pillow opencv-python rapidocr-onnxruntime==1.2.3
    python -m unittest

打开 network.png 选「阻容走线」，timer.png 选「555 识别」，pinlist.png 选「引脚表」。最后一种输入为合成的按列排列的型号和脚号表，网络名转大写，不表示实际可用电路。新增 1N4148、LED_0603-R、SS8050、LM358P。需人工核对同名器件的封装和极性。

选中列表项，在右侧 JSON 修改 nets（脚号从 1 开始）、center 或 rotation，切换器件前点「应用纠错」。RC 模式以 5 单位网格近似恢复路径，修改后确认切换为网络短线。其他模式使用短线。点「生成工程」后检查状态栏。回读只验证生成结果对输入数据的一致性。

可选「模型识别」会在确认后发送图片。配置环境变量 VISION_URL 为兼容聊天补全的完整 HTTPS 地址或本机 HTTP 地址，VISION_MODEL 为支持图片的模型名，VISION_KEY 为可选密钥。自定义端点只做过模拟测试。未知型号、缺失引脚及模型返回的不确定项会阻止导入。

# CircuitBridge AI · 引脚级网表核对原型
#嘉立创EDA AI生态热身赛

Python 3.10+，核对模块仅用标准库。在本目录运行。第一个文件是人工确认的参考，第二个是待检查结果。

    python bridge.py 555-ref.json 555-bad.json
    python bridge.py typec-ref.json typec-bad.json
    python bridge.py stm32-ref.json stm32-bad.json

命令按顺序应报告 C1.1 缺失及两对漏连、两对漏连和两对多连、R1 从 10k 变为 1k。发现差异返回 1。运行 python examples.py 会重建六个模拟文件并执行断言，请另存个人数据。视频用 pip install pillow numpy imageio-ffmpeg 后运行 python promo.py 生成在上级目录。

## 目标验收表
|范围|验收依据|进度|
|---|---|---|
|局部网表核对|三类故障、顺序变化和重复引脚|模拟测试通过|
|图片与 PDF 解析|输出带原图位置的位号、引脚和待确认项|待开发|
|EDA 重建|555、Type-C、STM32 三个真实工程均可打开编辑并导出网表|待验证|
|人工修正|定位原图、确认修改后重新独立回读|待开发|
|模型兼容|同一版本、同一输入记录厂商、模型版本、命令及结果|尚未实测|

兼容旧预测格式的子集。components 以位号为键，nets 下的 hyperGraph 使用位号.引脚列表或括号逗号串。需预先合并同名电源网络，裸位号须人工补足端点。忽略网络名称，按端点对比较，属性逐字比较。两侧都缺失的字段无法核验。差异数量是端点对数量，并非物理断线数。大网络的比较开销随引脚数平方增长。

下一步先在编辑器运行 lceda-pro doctor 确认 connected，再使用独立的 555 测试工程验证导出格式，建立真实回读适配器。保留人工参考、识别结果和工程回读三份数据，分别检查识别偏差与生成偏差。禁止用同一预测结果充当独立真值。

## 图片重建第一版（更新）
Windows 嘉立创专业版 4.1.140，lceda-pro 在 PATH 中，默认离线工程目录 Documents/LCEDA-Pro/projects。运行

    python -m pip install pillow numpy
    python reconstruct.py sample.png

限定黑线白底、无文字、单行水平串联、矩形电阻和双平行板电容、两端留出引线，1 至 7 个器件。以 sample.png 为比例参考。算法使用列投影，复杂图可能误判。使用离线库 Res_0603 和 CC0805KKX7R0BB104，阻容值固定为 10K 和 100nF，非 OCR 结果。仅供重建测试。

程序创建独立 CB_ 随机名称目录，原生放置、保存、重开，输出 review.json，校验每脚网络和导线计数。样例预期 R1.2 接 C1.1，C1.2 接 R2.1。PASS 只表示识别序列与回读连接一致。迁移时复制整个工程文件夹。

## 二维阻容识别
    python -m pip install opencv-python numpy pillow
    python -m unittest test_graph
    python graph.py network.png
    python graph.py network.png --build

第三条输出 graph.json 和 review.png，绿圈表示合并，红圈表示跨线。第四条另建嘉立创工程并核对每个引脚。样图含三个矩形电阻和三个双板电容，六个网络。去掉上方交叉圆点应多一个网络。
仅测试白底黑线、无标注、正交、与样图相近的像素尺度。轮廓与形态学分析可能漏掉陌生符号。位号自动分配，参数沿用第一版默认值。工程将元件水平放置，采用同名短线连接。不能用回读一致性代替人工审核图片。仅在样图大小和间距下验证布局。

## NE555P 标注图实验
    python -m pip install rapidocr-onnxruntime==1.2.3
    python labels.py timer.png
    python -m unittest
    python labels.py timer.png --build

timer_demo.py 用 Arial Bold 生成合成图。OCR 输出框和分数保存在 timer.ocr.json，低分需人工对照。限定左右双排编号、水平短引线、同排英文网络名、阻容上方标注的相近布局。仅匹配 NE555P 和四个 10K / 100nF 阻容。预期 5 个元件、16 脚、6 个网络。测试使用保存的 OCR 结果和人工参考。芯片以 Manufacturer Part 为准，库 Value 的 100kHz 不是仿真频率。没有模拟呼吸灯效果。
可选 python vision_review.py timer.png 将 PNG 发送至自行配置的 HTTPS 聊天补全地址 VISION_URL，另需 VISION_MODEL、VISION_KEY。保存响应并与图数据逐项比较。只用模拟响应检查过比较逻辑，未验证任何厂商。


## 三栏工作室

启动 Studio.cmd 后显示本地阻容示例。上传原图，通过「更多工具」导入或保存复核 JSON。模块名按已识别的器件及网络推断，可以手动改名。点击器件查看详情，修改 JSON 后应用纠错。绿色表示人工确认，黄色表示待复核，红色标出有位置记录的未匹配项。没有坐标的异常请查看复核详情。

点击 CLI 状态可重新检查命令响应。选中红色冲突项或普通器件，查询官方库后点击「替换为所选候选」。工作室按料号、型号、封装获取官方引脚，按物理脚号预填网络。请逐脚检查，手填未保存的网络，留意未映射的旧引脚。替换后仍需人工确认。新增料号随复核 JSON 保存，不写入全局器件库。「网络检查」列出草稿网络、单端连接和未连接占位，不含电气规则检查。单区重新识别会替换整个列表，请先保存需要保留的结果。

## 分区识别

「智能识别」结合原图局部检测与模型转录。安装 onnxruntime 后，CB_DETECTOR 可指向本人有权使用的 stage8 ONNX 或包含 models/pcb_det_stage8.onnx 的 ZIP。默认依次查找用户桌面与 Desktop 下的 最终作品.zip。权重仅在本机加载，未随仓库发布。无法加载时继续使用模型并提示。整图「模型识别」仍可用作对照。

每区使用类别和距离匹配检测框，密集等数量竖向电阻行按横坐标排序。仅在 TF-15x15 正向符号、八行绿色引线和红色连接点条件吻合时追踪下拉线到对应脚号。脚号对应的网络名称仍来自模型。网络冲突时隔离器件。命令行分区 JSON 中 raw_parts 保存校正前的全图坐标，evidence 保存检测框及连线证据。

打开彩色原理图，通过左侧功能模块或双击画布选择单区，点击「全图」恢复。点击「智能识别」后确认请求次数，每个框单独发送到配置的模型，结果替换列表。适合黑色矩形框分栏的彩色图纸。未检出多个区域时回退到整图。选单区生成的是局部草稿。请核对跨区同名网络、未识别器件和脚号。独立 NC_ 占位网不能代替未连接标记。

参考 [PCBnet 项目说明](https://github.com/ECNUACRush/PCBnet) 中的引脚连接和局部约束思路。本实现采用 OpenCV 轮廓分区、放大转录、坐标映射、重复位号隔离及器件库脚号核对，未使用其未公开源码或训练权重。大于 12 个器件的短线草稿会扩大间距，可能超出默认图框，请缩放至全部图元。

命令行运行 `python regions.py 输入.png 输出目录` 会逐区调用模型并保存各区 JSON。请使用新的输出目录。

## 官方器件匹配

「智能识别」和「更多工具 → 整图模型识别」会在转录后自动核验。请确保 lceda-pro 在 PATH 中，客户端支持 lib_Symbol.getGeometry，且可访问官方库。每次识别复用一个独立的半离线会话，按料号去重查询。库检索只使用料号或器件名称，识别图片仍由配置的视觉模型处理。

已收录料号会核对型号、封装、官方脚号及脚名。模型提供 pin_names 时还会对比图内脚名。唯一脚名可还原为脚号，冲突项隔离。未收录型号只提示候选。查询不可用时保留本地候选并提示未核验。点击「复核详情」查看结果。符号一致不代表图片上的实际封装、接线或极性正确。导入旧 JSON 不触发在线查询。

Studio 的「器件匹配」会通过本机嘉立创EDA专业版 CLI 实时调用 `eda.lib_Device.search`，展示器件名称、供应商料号、封装和符号候选。结果仍需核对型号、封装、极性和引脚后再生成工程。
在嘉立创专业版用 lib_Device.search 检索、放置候选并通过 getAllPins 读取引脚，整理为 catalog.json。python matcher.py 用 13 个料号的 85 条名称、数值、料号及合成 OCR 变体训练字符 1–3 元组岭回归排序器。近似结果仅提示，精确匹配才可进入草稿。阻容按值选择的封装仅供复核。缺少的 LCD 接口保留待确认。
运行 python catalog_check.py 会新建半离线测试工程，对 10 个器件的 92 个引脚分别赋予唯一网络，然后重开核对。测试不代表实际电路。USB 请按 catalog.json 原始脚号传入 nets 字典，界面内部列表顺序与该记录一致。新增器件走 Studio 模型识别入口。网络、极性、封装及未连接脚仍需人工核验。
