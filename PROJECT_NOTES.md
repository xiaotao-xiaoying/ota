# STM32 OTA 学习记录

## 当前目标

一起理解并调试 STM32 串口 OTA 下载代码。

## 工作区文件

- `ota_send_app.py`：完整 PC 端 OTA 下载脚本，负责读取 `app.bin`，通过串口发送给 bootloader。
- `ota_write_halfword_test.py`：早期测试脚本，只测试向 `0x08004000` 写入一个半字 `0x1234`。
- `ota_write_block_test.py`：早期块写入测试脚本，发送固定测试数据。
- `crc16_test.py`：CRC16 自测脚本，用 `b"123456789"` 验证 CRC 结果是否为 `0x29B1`。

## 串口协议

默认串口参数：

- 端口：`COM5`
- 波特率：`115200`
- APP 起始地址：`0x08004000`
- 每块发送大小：`128` 字节

命令字：

- `0xA5`：`HELLO`，握手
- `0xA1`：`ERASE_APP`，擦除 APP 区
- `0xA2`：`WRITE_HALFWORD`，写半字，旧测试用
- `0xA3`：`WRITE_BLOCK`，写一块数据
- `0xA4`：`BOOT_APP`，跳转运行 APP

bootloader 正常返回：

- `0x79`：`ACK`

## `WRITE_BLOCK` 数据包格式

PC 发送：

```text
A3 + address + length + payload + crc16
```

字段说明：

- `A3`：1 字节，命令字
- `address`：4 字节，小端格式，例如 `0x08004000` 发成 `00 40 00 08`
- `length`：2 字节，小端格式，例如 `128` 发成 `80 00`
- `payload`：真正要写入 Flash 的数据
- `crc16`：2 字节，小端格式

CRC16 的计算范围是：

```text
address + length + payload
```

不包含最前面的命令字 `A3`。

## 已经讲过的位置

已经讲过：

- `import struct/sys/time/Path/serial` 的作用
- `PORT`、`BAUDRATE`、`APP_ADDR`、`BLOCK_SIZE` 的含义
- `CMD_HELLO`、`CMD_ERASE_APP`、`CMD_WRITE_BLOCK`、`CMD_BOOT_APP`、`RSP_ACK`
- `crc16_ccitt(data)` 的作用：给数据包算 CRC16
- `expect_ack(ser, action)` 的作用：等待单片机返回 `0x79`
- `send_cmd(ser, cmd, action)` 的作用：发送单字节命令并等待 ACK
- `write_block(ser, address, payload)` 的作用：组包并发送一块数据

重点已经讲到 `write_block()`：

```python
body = struct.pack("<I", address)
body += struct.pack("<H", len(payload))
body += payload
crc = crc16_ccitt(body)

packet = bytes([CMD_WRITE_BLOCK])
packet += body
packet += struct.pack("<H", crc)
```

下一次继续时，建议从 `ota_send_app.py` 的 `main()` 开始讲：

```python
def main():
    port = sys.argv[1] if len(sys.argv) >= 2 else PORT
    bin_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path(DEFAULT_BIN)
```

然后继续看：

- 如何选择串口号和 bin 文件路径
- 如何读取 `app.bin`
- 为什么奇数字节长度要补 `0xFF`
- 如何打开串口
- 如何握手、擦除、循环发送每一块
- 最后为什么发送 `BOOT_APP`

## 当前注意点

`ota_send_app.py` 里的 `DEFAULT_BIN` 路径显示为乱码，可能是中文路径编码问题：

```python
DEFAULT_BIN = (
    r"C:\Users\35548\Desktop\瀛︿範\02_app_0x08004000"
    r"\2-1STM32宸ョ▼妯℃澘\Objects\app.bin"
)
```

运行脚本时建议手动传入正确的 bin 路径：

```powershell
python ota_send_app.py COM5 "C:\实际路径\app.bin"
```

另外，`ota_write_block_test.py` 还是旧格式，没有发送 CRC。如果 bootloader 已经要求 CRC 校验，这个测试脚本需要同步更新。

## 2026-07-07 进度

已经继续查看并跑通 Keil 工程相关流程：

- bootloader 工程：`C:\Users\35548\Desktop\学习\03_bootloader_jump\2-1STM32工程模板`
- APP 工程：`C:\Users\35548\Desktop\学习\02_app_0x08004000\2-1STM32工程模板`
- APP 实际 scatter 文件 `Objects\project.sct` 已确认链接到 `0x08004000`，大小 `0x0000C000`。
- APP 工程 After Build 会用 `fromelf.exe` 生成 `Objects\app.bin`。
- Python OTA 已跑通，`HELLO`、`ERASE_APP`、全部 `WRITE_BLOCK`、`BOOT_APP` 都返回 ACK。

bootloader 已加入上电自动跳 APP 逻辑：

```c
#define BOOT_WAIT_COUNT  2000000U
```

在 `main()` 初始化 LED 和 USART 后，先等待一小段时间：

```c
while ((USART_GetFlagStatus(USART1, USART_FLAG_RXNE) == RESET) && (wait_count < BOOT_WAIT_COUNT))
{
    wait_count++;
}

if ((USART_GetFlagStatus(USART1, USART_FLAG_RXNE) == RESET) && App_Is_Valid())
{
    Jump_To_App();
}
```

效果：

- 上电后如果串口马上有 OTA 命令，则继续留在 bootloader。
- 如果等待期间没有串口命令，且 APP 有效，则自动跳转到 `0x08004000` 运行 APP。

Keil 命令行已验证 bootloader 编译通过：

```text
0 Error(s), 0 Warning(s)
```

下一步建议：

- 用 Keil/ST-Link 下载新的 bootloader 到板子。
- 复位板子，不运行 Python，观察是否会自动跳到 APP。
- 需要 OTA 时，在上电等待窗口内运行 Python，或适当增大 `BOOT_WAIT_COUNT`。

## 2026-07-07 Python 自动等待 bootloader

`ota_send_app.py` 已改为自动等待 bootloader 握手，不再需要“复位后立刻按回车”。

新增配置：

```python
HELLO_TIMEOUT = 10.0
HELLO_RETRY_INTERVAL = 0.1
```

新增函数：

```python
wait_for_hello(ser)
```

现在运行方式：

```powershell
python ota_send_app.py COM5 "C:\Users\35548\Desktop\学习\02_app_0x08004000\2-1STM32工程模板\Objects\app.bin"
```

看到提示后再按板子复位键：

```text
waiting for bootloader: press reset within 10s
```

脚本会每 0.1 秒发送一次 `A5`，直到 bootloader 回复 `79`。收到 `HELLO: ACK` 后，脚本自动继续 `ERASE_APP`、`WRITE_BLOCK`、`BOOT_APP`。

## 2026-07-07 Agent 学习入口

新增教学脚本：

```text
ota_agent.py
```

这是一个不接大模型的最小 Agent，用来学习 Agent 的基本结构：

```text
observe() -> decide() -> act()
```

它会先观察：

- `ota_send_app.py` 是否存在
- `app.bin` 路径是否传入
- `app.bin` 是否存在
- `app.bin` 是否为空

然后决策：

- 缺文件就停止并提示下一步
- 检查通过但没有 `--run`，只 dry-run，不擦写板子
- 加了 `--run` 才会调用 `ota_send_app.py` 真正执行 OTA

dry-run 示例：

```powershell
python ota_agent.py COM5 "C:\Users\35548\Desktop\学习\02_app_0x08004000\2-1STM32工程模板\Objects\app.bin"
```

实际执行 OTA：

```powershell
python ota_agent.py COM5 "C:\Users\35548\Desktop\学习\02_app_0x08004000\2-1STM32工程模板\Objects\app.bin" --run
```

## 下次如何继续

下次打开对话后，可以直接说：

```text
先读 PROJECT_NOTES.md，然后继续带我看代码
```

这样就能从当前学习进度继续。

## 快速恢复上下文

当前学习主题：STM32F103 串口 OTA / IAP。

当前环境：
- 开发环境：Keil MDK + STM32F10x 标准库
- LED：PC13
- 串口：USART1，PA9 = TX，PA10 = RX
- USB-TTL：COM5，115200
- Bootloader 地址：`0x08000000`
- App 地址：`0x08004000`

已经跑通：
- 基础 LED 闪烁
- App 从 `0x08004000` 运行
- Bootloader 跳转 App
- Python 通过串口发送 `app.bin`
- `A5` 握手、`A1` 擦除、`A3` 分包写入、`A4` 跳转 App
- `A3` 数据包已经加入 CRC16 校验

当前学习重点：
- 先理解 bootloader 代码，不急着加新功能。
- 已经讲过 `USART1_SendByte()`、`USART1_ReadByte()`、`Flash_Erase_App()`、`Flash_Write_HalfWord()`、`Flash_Write_Block()`。
- 已经讲过 `main()` 里收到 `0xA3` 后如何读取地址、长度、数据和 CRC。
- 下一步继续讲 `App_Is_Valid()`。

建议下一句直接说：

```text
继续讲 App_Is_Valid()
```

## 2026-07-07 代码理解进度：Flash_Write_Block 和 A3

`Flash_Write_Block()` 的作用：

```text
把 Python 发来的一包数据，写进 STM32 的 App Flash 区。
```

它和 `Flash_Write_HalfWord()` 的关系：

```text
Flash_Write_HalfWord()：一次写 2 字节
Flash_Write_Block()：循环很多次，每次写 2 字节，最后写完一整包
```

需要记住的重点：
- 写入地址不能小于 `APP_ADDR`，否则可能写坏 bootloader。
- 写入地址加长度不能超过 `APP_ADDR + APP_SIZE`，否则会越过 App 区。
- STM32F103 写 Flash 常用 halfword，也就是 2 字节，所以地址要是偶数。
- 如果最后只剩 1 个字节，会补 `0xFF`，因为 Flash 擦除后的空白值就是 `0xFF`。
- 真正写入 Flash 的函数是 `FLASH_ProgramHalfWord(addr + i, halfword)`。

`0xA3` 是协议命令字，不是 GPIO 端口。含义是：

```text
我要写一包数据到 Flash。
```

当前 `A3` 数据包格式：

```text
A3 + 地址4字节 + 长度2字节 + 数据N字节 + CRC2字节
```

`main()` 里处理 `0xA3` 的流程：

```text
1. 读取地址 address
2. 读取长度 length
3. 判断 length 是否超过 WRITE_BLOCK_MAX
4. 读取真正的数据 payload
5. 读取 Python 发来的 CRC
6. STM32 自己重新计算 CRC
7. CRC 正确才调用 Flash_Write_Block()
8. 写入成功返回 ACK，失败返回 NACK
```

CRC 当前计算范围：

```text
地址 + 长度 + 数据
```

不包含最前面的命令字 `A3`。
