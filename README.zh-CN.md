# Sunfield

[English](README.md) | 简体中文

面向 AI Agent 与 Python 的云端无头 Blender 5.2 GPU 沙箱，支持 Streamable HTTP 远程 MCP、持久化场景会话与 Cycles OptiX 按秒计费渲染。

[![Strange-Metal/sunfield-sdk MCP server](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk/badges/score.svg)](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk)

![同一个 Sunfield 持久化 Blender 5.2 会话生成的两张 Cycles OptiX 渲染图：80 毫秒内从胡桃木桌面切换至北欧板岩混凝土](assets/midnight-rangefinder-pair.jpg)

*同一持久化 Blender 5.2 会话输出的两张 1280×1600 Cycles OptiX 渲染图（[`examples/midnight_rangefinder.py`](examples/midnight_rangefinder.py)）：构建场景 130 ms，切换材质与布光 80 ms，全程 43 秒，实付 $0.0155。*

## 核心能力

- **隔离式云端 RTX GPU 沙箱**：Blender 5.2.5 LTS 无头持久进程，零外网访问、独立内存/CPU 限额、崩溃自动回滚。
- **状态持久化与快速反馈**：`bpy` 代码在多次 `exec()` 间保持内存状态（热往返 2.4 ms），支持 Cycles 持久化 OptiX BVH 缓存，以及多视角 RGB / 深度 / 法线 / 线框 / 语义分割与 `BVHTree` 碰撞检测。
- **场景分支与多引擎导出**：支持 `fork()` 并行探索多套方案，内置 225 套预挂载 CC0 Poly Haven HDRI / PBR 材质 / 3D 模型，直接导出 `.blend`、`.glb`、Unreal `.fbx` 与 Isaac Sim `.usdz`。
- **按活跃 GPU 秒计费 + 费用上限**：交互沙箱 `$0.72/小时`（`$0.00020/秒`），Cycles Standard `$1.08/小时`（`$0.00030/秒`），**会话空闲 `$0.00`**，所有渲染受 `max_cost_usd` 硬上限保护。新账号注册即送 **$1.00 免费算力**（无需绑卡）。

## 远程 MCP 接入（零本地安装）

### 一键复制给任意 Coding Agent

直接粘贴到 Claude Code、Cursor、Codex、Antigravity (agy)、OpenCode、VS Code、Zed、Cline、Pi 或 ChatGPT：

```text
Read and follow https://sunfield.dev/quickstart.txt to connect Sunfield Cloud Blender and verify a test render.
```

### Claude Code

```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```

浏览器自动完成 OAuth 2.1 授权，立即启用全部 19 个 MCP 工具。

### Cursor / Antigravity (agy) / VS Code / Zed / OpenCode / Codex

```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

全部 10 款客户端配置见 [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server) 或 [`llms-install.md`](llms-install.md)。

### 本地 STDIO 桥接

```bash
export SUNFIELD_API_KEY="sunfield_sk_..."  # 在 https://sunfield.dev/login 获取
uvx sunfield-mcp
```

## Python SDK

```bash
uv add sunfield
export SUNFIELD_API_KEY="sunfield_sk_..."
```

```python
import os
from sunfield import Sunfield

with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
    with sf.sessions.create(preset="studio") as s:
        s.stage_assets(["hdri.brown_photostudio_02"])
        s.exec(
            "load_hdri('assets/hdri.brown_photostudio_02/brown_photostudio_02_2k.hdr', strength=1.2)\n"
            "bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0.45), major_radius=0.45, minor_radius=0.14)"
        )

        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth", "normals"])
        assert check.telemetry["collisions"] == []

        render = s.render(
            engine="cycles",
            samples=64,
            resolution=(1920, 1080),
            aov_passes=["rgb", "depth", "normals"],
            max_cost_usd=0.05,
        )
        render.save_all(sf, "./outputs/hero")
```

## 示例脚本

| 路径 | 说明 |
| :--- | :--- |
| [`examples/midnight_rangefinder.py`](examples/midnight_rangefinder.py) | 零上传持久化布光与材质切换（43 秒，$0.0155） |
| [`examples/sku_packshot_pipeline.py`](examples/sku_packshot_pipeline.py) | 20 套 2048px 电商配色图 + 48 帧 360° 旋转视频（$0.1658） |
| [`examples/alexandria_48bc/`](examples/alexandria_48bc/) | 240 帧 1080p24 Cycles 漫游短片，持久化 OptiX BVH（$1.31） |
| [`examples/reference_to_3d_pipeline.py`](examples/reference_to_3d_pipeline.py) | 相机 PnP 标定、网格清理与 Unreal `.fbx` / Isaac `.usdz` 导出 |
| [`examples/robotics_domain_rand.py`](examples/robotics_domain_rand.py) | `BVHTree` 碰撞过滤与 RGB / 深度 / 法线 / 分割真值输出 |
| [`skills/parametric-furniture-studio/`](skills/parametric-furniture-studio/) | 参数化家具建模 Skill + 梁挠度校核（$0.005） |

## SunfieldBench 基准测试

8 项确定性评测任务，覆盖空间贴地、碰撞检测、`fork()` 分支、多通道 AOV 输出与费用上限保护（RTX 3090 实测 `8/8 PASS`，耗时 33 秒，费用 $0.0026；源码见 [`sunfieldbench/`](sunfieldbench/)）。

```bash
uv run --with sunfield python -m sunfieldbench --list
uv run --with sunfield python -m sunfieldbench --run --out results.json
```

## 相关链接

- 中文主页：[sunfield.dev/zh](https://sunfield.dev/zh) · 英文官网：[sunfield.dev](https://sunfield.dev) · 在线演示：[sunfield.dev/play](https://sunfield.dev/play) · 定价：[sunfield.dev/pricing](https://sunfield.dev/pricing) · 竞品对比：[sunfield.dev/compare](https://sunfield.dev/compare) · MCP 文档：[sunfield.dev/mcp-server](https://sunfield.dev/mcp-server) · [`quickstart.txt`](https://sunfield.dev/quickstart.txt)

## 开源协议

MIT, Strange Metal, Inc.
