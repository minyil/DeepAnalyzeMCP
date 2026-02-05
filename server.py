"""
DeepAnalyze MCP Server
提供 DeepAnalyze 智能分析功能的 MCP 介面

Usage:
    python server.py
    
或配置在 MCP 設定中使用
"""

import os
import sys
import re
import json
import asyncio
from pathlib import Path
from typing import Optional

import httpx
from mcp.server import Server
from mcp.types import Tool, TextContent

from deepanalyze_core import (
    DeepAnalyzeVLLM,
    execute_code_safe,
    extract_code_from_response,
    extract_answer_from_response,
    collect_workspace_files,
    format_file_info_for_prompt,
    load_config,
)


# ==================== MCP Server 設定 ====================

app = Server("deepanalyze-mcp-server")


# ==================== 工具定義 ====================

@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出所有可用的 MCP 工具"""
    # 加載配置以獲取預設值
    config = load_config()
    
    return [
        # 工具 1: 完整的多輪推理分析
        Tool(
            name="deepanalyze_generate",
            description="""使用 DeepAnalyze 進行多輪推理分析。

功能：
- 自動與 DeepAnalyze 模型進行多輪對話
- 自動執行模型產生的 Python 程式碼
- 將執行結果回傳給模型繼續推理
- 重複此過程直到獲得最終答案

適用場景：
- 複雜數據分析任務
- 需要迭代推理的問題
- 生成圖表和報告
- 數據清洗與轉換

注意：此工具會在指定的 workspace 中執行程式碼""",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "分析請求（例如：請分析 data.csv 中的銷售趨勢並生成圖表）"
                    },
                    "workspace": {
                        "type": "string",
                        "description": "工作目錄的絕對路徑（包含資料檔案的目錄）"
                    },
                    "model_name": {
                        "type": "string",
                        "description": "模型名稱",
                        "default": config.get("model_name", "DeepAnalyze-8B")
                    },
                    "api_url": {
                        "type": "string",
                        "description": "vLLM API URL",
                        "default": config.get("api_url", "http://192.168.71.22:1234/v1/chat/completions")
                    },
                    "temperature": {
                        "type": "number",
                        "description": "生成溫度 0.0-1.0（預設：0.5）",
                        "default": config.get("default_temperature", 0.1)
                    },
                    "max_tokens": {
                        "type": "integer",
                        "description": "最大生成 token 數（預設：32768）",
                        "default": config.get("default_max_tokens", 32768)
                    },
                    "max_rounds": {
                        "type": "integer",
                        "description": "最大推理輪數（預設：30）",
                        "default": config.get("max_rounds", 30)
                    }
                },
                "required": ["prompt", "workspace"]
            }
        ),
        
        # 工具 2: 單次代碼執行
        Tool(
            name="execute_python_code",
            description="""在指定工作目錄中安全執行 Python 程式碼。

功能：
- 在獨立子程序中執行程式碼（不影響主程序）
- 自動捕獲 stdout 和 stderr
- 支援超時保護
- 適合執行數據處理腳本

注意：
- 程式碼會在指定的 workspace_dir 中執行
- 執行後會自動清理臨時檔案""",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要執行的 Python 程式碼"
                    },
                    "workspace_dir": {
                        "type": "string",
                        "description": "工作目錄的絕對路徑"
                    },
                    "timeout_sec": {
                        "type": "integer",
                        "description": "執行超時秒數（預設：120）",
                        "default": 120
                    }
                },
                "required": ["code", "workspace_dir"]
            }
        ),
        
        # 工具 3: 列出工作區檔案
        Tool(
            name="list_workspace_files",
            description="""列出指定工作目錄中的所有檔案資訊。

功能：
- 掃描工作目錄中的檔案
- 返回檔案名稱、路徑和大小
- 適合在分析前了解可用的資料檔案""",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_dir": {
                        "type": "string",
                        "description": "工作目錄的絕對路徑"
                    }
                },
                "required": ["workspace_dir"]
            }
        ),
        
        # 工具 4: 異步多輪分析（使用 httpx）
        Tool(
            name="deepanalyze_async",
            description="""異步版本的 DeepAnalyze 多輪推理分析。

與 deepanalyze_generate 功能相同，但使用異步 HTTP 客戶端，
適合需要更好並發性能的場景。

功能：
- 異步與 DeepAnalyze 模型對話
- 自動執行程式碼並回饋結果
- 支援中文 matplotlib 圖表
- 追蹤對話歷史和產生的檔案""",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "分析請求"
                    },
                    "workspace_dir": {
                        "type": "string",
                        "description": "工作目錄的絕對路徑"
                    },
                    "model_base_url": {
                        "type": "string",
                        "description": "模型服務器基礎 URL（例如：http://192.168.71.22:1234）"
                    },
                    "model_name": {
                        "type": "string",
                        "description": "模型名稱",
                        "default": "DeepAnalyze-8B"
                    },
                    "temperature": {
                        "type": "number",
                        "description": "生成溫度",
                        "default": 0.1
                    },
                    "max_iterations": {
                        "type": "integer",
                        "description": "最大迭代次數",
                        "default": 15
                    },
                    "timeout_sec": {
                        "type": "integer",
                        "description": "程式碼執行超時秒數",
                        "default": 120
                    }
                },
                "required": ["prompt", "workspace_dir", "model_base_url"]
            }
        ),
        
        # 工具 5: 讀取檔案內容
        Tool(
            name="read_file_content",
            description="""讀取工作目錄中檔案的內容。

功能：
- 讀取文字檔案內容
- 支援指定編碼
- 可限制讀取的最大字元數

適用於：
- 預覽 CSV 檔案
- 檢查設定檔
- 讀取分析結果""",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "檔案的絕對路徑"
                    },
                    "encoding": {
                        "type": "string",
                        "description": "檔案編碼（預設：utf-8）",
                        "default": "utf-8"
                    },
                    "max_chars": {
                        "type": "integer",
                        "description": "最大讀取字元數（預設：10000，-1 為全部）",
                        "default": 10000
                    }
                },
                "required": ["file_path"]
            }
        )
    ]


# ==================== 工具實現 ====================

async def handle_deepanalyze_generate(arguments: dict) -> str:
    """處理 deepanalyze_generate 工具調用"""
    prompt = arguments.get("prompt")
    workspace = arguments.get("workspace")
    model_name = arguments.get("model_name", "DeepAnalyze-8B")
    config = load_config()
    api_url = arguments.get("api_url", config.get("api_url", "http://192.168.71.22:1234/v1/chat/completions"))
    temperature = arguments.get("temperature", 0.1)
    max_tokens = arguments.get("max_tokens", 32768)
    max_rounds = arguments.get("max_rounds", 30)
    
    if not prompt or not workspace:
        return "❌ 錯誤：缺少必要參數 (prompt, workspace)"
    
    if not os.path.isdir(workspace):
        return f"❌ 錯誤：工作目錄不存在: {workspace}"
    
    try:
        # 收集工作區檔案資訊並加入 prompt
        files = collect_workspace_files(workspace)
        file_info = format_file_info_for_prompt(files)
        full_prompt = f"# Instruction\n{prompt}\n\n{file_info}" if file_info else prompt
        
        # 建立 DeepAnalyzeVLLM 實例
        analyzer = DeepAnalyzeVLLM(
            model_name=model_name,
            api_url=api_url,
            max_rounds=max_rounds
        )
        
        # 使用 run_in_executor 將同步的 generate 操作放到線程池中
        # 避免阻塞事件循環導致 MCP 響應超時
        def run_generate():
            return analyzer.generate(
                prompt=full_prompt,
                workspace=workspace,
                temperature=temperature,
                max_tokens=max_tokens
            )
        
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, run_generate)
        
        reasoning = result.get("reasoning", "")
        
        # 提取最終答案
        answer = extract_answer_from_response(reasoning)
        
        # 收集產生的檔案
        new_files = collect_workspace_files(workspace)
        
        response = f"""✅ DeepAnalyze 分析完成！

📊 推理過程：
{reasoning[:2000]}{"..." if len(reasoning) > 2000 else ""}

"""
        if answer:
            response += f"""📋 最終答案：
{answer}

"""
        
        response += f"""📁 工作目錄檔案：
"""
        for f in new_files:
            response += f"  - {f['name']} ({f['size']})\n"
        
        return response
        
    except Exception as e:
        return f"❌ 執行失敗：{str(e)}"


async def handle_execute_python_code(arguments: dict) -> str:
    """處理 execute_python_code 工具調用"""
    import sys
    print(f"[MCP] handle_execute_python_code 被調用", file=sys.stderr)
    
    code = arguments.get("code")
    workspace_dir = arguments.get("workspace_dir")
    timeout_sec = arguments.get("timeout_sec", 120)
    
    print(f"[MCP] workspace_dir: {workspace_dir}", file=sys.stderr)
    print(f"[MCP] timeout_sec: {timeout_sec}", file=sys.stderr)
    print(f"[MCP] code 長度: {len(code) if code else 0}", file=sys.stderr)
    
    if not code or not workspace_dir:
        return "❌ 錯誤：缺少必要參數 (code, workspace_dir)"
    
    if not os.path.isdir(workspace_dir):
        os.makedirs(workspace_dir, exist_ok=True)
    
    # 添加 matplotlib 中文支援
    matplotlib_setup = """
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
"""
    full_code = matplotlib_setup + "\n" + code
    
    # 使用 asyncio.to_thread 將阻塞操作放到線程池中執行
    # 避免阻塞事件循環導致 MCP 響應超時
    print(f"[MCP] 開始執行代碼 (run_in_executor)...", file=sys.stderr)
    
    loop = asyncio.get_event_loop()
    output = await loop.run_in_executor(
        None,  # 使用默認線程池
        execute_code_safe,
        full_code,
        workspace_dir,
        timeout_sec
    )
    
    print(f"[MCP] 代碼執行完成，輸出長度: {len(output)}", file=sys.stderr)
    print(f"[MCP] 輸出內容: {output[:200]}...", file=sys.stderr)
    
    result = f"""📝 程式碼執行結果：

```
{output}
```

📁 工作目錄：{workspace_dir}
"""
    
    print(f"[MCP] 準備返回結果，長度: {len(result)}", file=sys.stderr)
    return result


async def handle_list_workspace_files(arguments: dict) -> str:
    """處理 list_workspace_files 工具調用"""
    workspace_dir = arguments.get("workspace_dir")
    
    if not workspace_dir:
        return "❌ 錯誤：缺少必要參數 (workspace_dir)"
    
    if not os.path.isdir(workspace_dir):
        return f"❌ 錯誤：目錄不存在: {workspace_dir}"
    
    files = collect_workspace_files(workspace_dir)
    
    if not files:
        return f"📁 目錄 {workspace_dir} 是空的"
    
    response = f"📁 工作目錄：{workspace_dir}\n\n"
    response += f"共 {len(files)} 個檔案：\n\n"
    
    for idx, f in enumerate(files, 1):
        response += f"{idx}. **{f['name']}**\n"
        response += f"   路徑: {f['path']}\n"
        response += f"   大小: {f['size']}\n\n"
    
    return response


async def handle_deepanalyze_async(arguments: dict) -> str:
    """處理 deepanalyze_async 工具調用（異步版本）"""
    prompt = arguments.get("prompt")
    workspace_dir = arguments.get("workspace_dir")
    model_base_url = arguments.get("model_base_url")
    model_name = arguments.get("model_name", "DeepAnalyze-8B")
    temperature = arguments.get("temperature", 0.1)
    max_iterations = arguments.get("max_iterations", 15)
    timeout_sec = arguments.get("timeout_sec", 120)
    
    if not prompt or not workspace_dir or not model_base_url:
        return "❌ 錯誤：缺少必要參數 (prompt, workspace_dir, model_base_url)"
    
    os.makedirs(workspace_dir, exist_ok=True)
    
    # 收集工作區檔案資訊
    files = collect_workspace_files(workspace_dir)
    file_info = format_file_info_for_prompt(files)
    
    instruction = f"# Instruction\n{prompt}"
    if file_info:
        instruction += f"\n\n{file_info}"
    
    messages = [{"role": "user", "content": instruction}]
    conversation_history = []
    answer_content = ""
    iteration = 0
    
    async with httpx.AsyncClient(timeout=300.0) as client:
        while iteration < max_iterations:
            iteration += 1
            
            try:
                response = await client.post(
                    f"{model_base_url}/v1/chat/completions",
                    json={
                        "model": model_name,
                        "messages": messages,
                        "temperature": temperature,
                        "stream": False,
                        "stop": ["</Code>"]
                    }
                )
                response.raise_for_status()
                result = response.json()
                reply = result["choices"][0]["message"]["content"]
                
                # 檢查是否因 stop token 而停止
                if result["choices"][0].get("stop_reason") == "</Code>":
                    reply += "</Code>"
                    
            except Exception as e:
                return f"❌ 模型呼叫失敗: {str(e)}"
            
            messages.append({"role": "assistant", "content": reply})
            conversation_history.append({
                "iteration": iteration,
                "role": "assistant",
                "content": reply[:500] + "..." if len(reply) > 500 else reply
            })
            
            # 提取並執行程式碼
            code = extract_code_from_response(reply)
            if code:
                # 添加 matplotlib 支援
                matplotlib_setup = """
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
"""
                full_code = matplotlib_setup + "\n" + code
                exec_output = execute_code_safe(full_code, workspace_dir, timeout_sec)
                
                execute_message = f"<Execute>\n```\n{exec_output}\n```\n</Execute>"
                messages.append({"role": "user", "content": execute_message})
                conversation_history.append({
                    "iteration": iteration,
                    # Minyi "role": "execute",
                    "role": "assistant",
                    "output": exec_output[:300] + "..." if len(exec_output) > 300 else exec_output
                })
                continue
            
            # 檢查是否有答案
            answer = extract_answer_from_response(reply)
            if answer or "<Answer>" in reply:
                answer_content = answer or reply
                break
            
            # 沒有 Code 也沒有 Answer，結束
            break
    
    # 收集產生的檔案
    new_files = collect_workspace_files(workspace_dir)
    
    response = f"""✅ DeepAnalyze 異步分析完成！

📊 執行統計：
- 迭代次數：{iteration}
- 工作目錄：{workspace_dir}

"""
    
    if answer_content:
        response += f"""📋 最終答案：
{answer_content}

"""
    
    response += f"""📁 工作區檔案（{len(new_files)} 個）：
"""
    for f in new_files:
        response += f"  - {f['name']} ({f['size']})\n"
    
    return response


async def handle_read_file_content(arguments: dict) -> str:
    """處理 read_file_content 工具調用"""
    file_path = arguments.get("file_path")
    encoding = arguments.get("encoding", "utf-8")
    max_chars = arguments.get("max_chars", 10000)
    
    if not file_path:
        return "❌ 錯誤：缺少必要參數 (file_path)"
    
    if not os.path.isfile(file_path):
        return f"❌ 錯誤：檔案不存在: {file_path}"
    
    try:
        with open(file_path, "r", encoding=encoding) as f:
            if max_chars > 0:
                content = f.read(max_chars)
                if len(content) == max_chars:
                    content += f"\n\n... (已截斷，檔案總大小: {os.path.getsize(file_path)} bytes)"
            else:
                content = f.read()
        
        return f"""📄 檔案內容：{file_path}

```
{content}
```
"""
    except Exception as e:
        return f"❌ 讀取檔案失敗：{str(e)}"


# ==================== 工具調用路由 ====================

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """處理工具呼叫"""
    
    handlers = {
        "deepanalyze_generate": handle_deepanalyze_generate,
        "execute_python_code": handle_execute_python_code,
        "list_workspace_files": handle_list_workspace_files,
        "deepanalyze_async": handle_deepanalyze_async,
        "read_file_content": handle_read_file_content,
    }
    
    handler = handlers.get(name)
    if not handler:
        return [TextContent(type="text", text=f"❌ 未知的工具: {name}")]
    
    result = await handler(arguments)
    return [TextContent(type="text", text=result)]


# ==================== 主程序入口 ====================

async def main():
    """啟動 MCP server（stdio 模式）"""
    from mcp.server.stdio import stdio_server
    
    print("🚀 DeepAnalyze MCP Server 啟動中...", file=sys.stderr)
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
