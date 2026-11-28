# 错误账本

> 规则：只记「想超过 10 分钟」的问题。三栏都要填，尤其是「原因」。
> 面试问「你遇到最难的问题」时，翻这里。

| 日期 | 现象（报错原文） | 原因 | 下次怎么避免 |
|---|---|---|---|
| 11.28 | `ModuleNotFoundError: No module named 'distutils'` | Python 3.12 移除了 distutils，而旧版 pip 20.3.4 内部还在 import 它 | 项目统一用 Python 3.13，不用系统默认解释器 |

