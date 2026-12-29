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
