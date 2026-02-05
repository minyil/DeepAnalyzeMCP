"""
DeepAnalyze HTTP Server
提供基於 HTTP REST API 的 DeepAnalyze 服務
用於測試和直接調用

Usage:
    python http_server.py
    
然後可以通過 HTTP 請求調用工具
"""

import os
import sys
import json
import asyncio
from pathlib import Path
from typing import Optional

from aiohttp import web
import aiohttp

from deepanalyze_core import (
    DeepAnalyzeVLLM,
    execute_code_safe,
    extract_code_from_response,
    extract_answer_from_response,
    collect_workspace_files,
    format_file_info_for_prompt,
)


# ==================== HTTP 處理器 ====================

async def handle_health_check(request):
    """健康檢查端點"""
    return web.json_response({
        "status": "ok",
        "service": "DeepAnalyze HTTP Server",
        "version": "1.0.0"
    })


async def handle_list_tools(request):
    """列出所有可用工具"""
    tools = [
        {
            "name": "deepanalyze_generate",
            "description": "使用 DeepAnalyze 進行多輪推理分析",
            "parameters": {
                "prompt": "分析請求",
                "workspace": "工作目錄的絕對路徑",
                "model_name": "模型名稱（預設：DeepAnalyze-8B）",
                "api_url": "vLLM API URL",
                "temperature": "生成溫度（預設：0.5）",
                "max_tokens": "最大生成 token 數（預設：32768）",
                "max_rounds": "最大推理輪數（預設：30）"
            }
        },
        {
            "name": "execute_python_code",
            "description": "在指定工作目錄中安全執行 Python 程式碼",
            "parameters": {
                "code": "要執行的 Python 程式碼",
                "workspace_dir": "工作目錄的絕對路徑",
                "timeout_sec": "執行超時秒數（預設：120）"
            }
        },
        {
            "name": "list_workspace_files",
            "description": "列出指定工作目錄中的所有檔案資訊",
            "parameters": {
                "workspace_dir": "工作目錄的絕對路徑"
            }
        },
        {
            "name": "read_file_content",
            "description": "讀取工作目錄中檔案的內容",
            "parameters": {
                "file_path": "檔案的絕對路徑",
                "encoding": "檔案編碼（預設：utf-8）",
                "max_chars": "最大讀取字元數（預設：10000）"
            }
        }
    ]
    return web.json_response({"tools": tools})


async def handle_deepanalyze_generate(request):
    """處理 deepanalyze_generate 工具調用"""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            {"error": "Invalid JSON"},
            status=400
        )
    
    # 讀取配置
    from deepanalyze_core import load_config
    config = load_config()
    
    prompt = data.get("prompt")
    workspace = data.get("workspace")
    model_name = data.get("model_name", config.get("model_name", "DeepAnalyze-8B"))
    api_url = data.get("api_url", config.get("api_url", "http://192.168.71.22:1234/v1/chat/completions"))
    temperature = data.get("temperature", config.get("default_temperature", 0.5))
    max_tokens = data.get("max_tokens", config.get("default_max_tokens", 32768))
    max_rounds = data.get("max_rounds", config.get("max_rounds", 30))
    
    if not prompt or not workspace:
        return web.json_response(
            {"error": "缺少必要參數 (prompt, workspace)"},
            status=400
        )
    
    if not os.path.isdir(workspace):
        return web.json_response(
            {"error": f"工作目錄不存在: {workspace}"},
            status=400
        )
    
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
        
        # 執行生成
        result = analyzer.generate(
            prompt=full_prompt,
            workspace=workspace,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        reasoning = result.get("reasoning", "")
        
        # 提取最終答案
        answer = extract_answer_from_response(reasoning)
        
        # 收集產生的檔案
        new_files = collect_workspace_files(workspace)
        
        return web.json_response({
            "success": True,
            "reasoning": reasoning,
            "answer": answer,
            "files_generated": len(new_files),
            "workspace": workspace
        })
        
    except Exception as e:
        return web.json_response(
            {"error": f"執行失敗: {str(e)}"},
            status=500
        )


async def handle_execute_python_code(request):
    """處理 execute_python_code 工具調用"""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            {"error": "Invalid JSON"},
            status=400
        )
    
    code = data.get("code")
    workspace_dir = data.get("workspace_dir")
    timeout_sec = data.get("timeout_sec", 120)
    
    if not code or not workspace_dir:
        return web.json_response(
            {"error": "缺少必要參數 (code, workspace_dir)"},
            status=400
        )
    
    if not os.path.isdir(workspace_dir):
        return web.json_response(
            {"error": f"工作目錄不存在: {workspace_dir}"},
            status=400
        )
    
    try:
        output = execute_code_safe(code, workspace_dir, timeout_sec)
        return web.json_response({
            "success": True,
            "output": output,
            "workspace_dir": workspace_dir
        })
    except Exception as e:
        return web.json_response(
            {"error": f"執行失敗: {str(e)}"},
            status=500
        )


async def handle_list_workspace_files(request):
    """處理 list_workspace_files 工具調用"""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            {"error": "Invalid JSON"},
            status=400
        )
    
    workspace_dir = data.get("workspace_dir")
    
    if not workspace_dir:
        return web.json_response(
            {"error": "缺少必要參數 (workspace_dir)"},
            status=400
        )
    
    if not os.path.isdir(workspace_dir):
        return web.json_response(
            {"error": f"工作目錄不存在: {workspace_dir}"},
            status=400
        )
    
    try:
        files = collect_workspace_files(workspace_dir)
        return web.json_response({
            "success": True,
            "files": files,
            "count": len(files),
            "workspace_dir": workspace_dir
        })
    except Exception as e:
        return web.json_response(
            {"error": f"列出檔案失敗: {str(e)}"},
            status=500
        )


async def handle_read_file_content(request):
    """處理 read_file_content 工具調用"""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            {"error": "Invalid JSON"},
            status=400
        )
    
    file_path = data.get("file_path")
    encoding = data.get("encoding", "utf-8")
    max_chars = data.get("max_chars", 10000)
    
    if not file_path:
        return web.json_response(
            {"error": "缺少必要參數 (file_path)"},
            status=400
        )
    
    if not os.path.isfile(file_path):
        return web.json_response(
            {"error": f"檔案不存在: {file_path}"},
            status=400
        )
    
    try:
        with open(file_path, "r", encoding=encoding) as f:
            if max_chars > 0:
                content = f.read(max_chars)
                truncated = len(content) == max_chars
            else:
                content = f.read()
                truncated = False
        
        return web.json_response({
            "success": True,
            "content": content,
            "file_path": file_path,
            "truncated": truncated,
            "size_bytes": os.path.getsize(file_path)
        })
    except Exception as e:
        return web.json_response(
            {"error": f"讀取檔案失敗: {str(e)}"},
            status=500
        )


# ==================== 應用程序設定 ====================

async def create_app():
    """創建 web 應用程序"""
    app = web.Application()
    
    # 添加路由
    app.router.add_get('/health', handle_health_check)
    app.router.add_get('/v1/tools/list', handle_list_tools)
    app.router.add_post('/v1/tools/deepanalyze_generate', handle_deepanalyze_generate)
    app.router.add_post('/v1/tools/execute_python_code', handle_execute_python_code)
    app.router.add_post('/v1/tools/list_workspace_files', handle_list_workspace_files)
    app.router.add_post('/v1/tools/read_file_content', handle_read_file_content)
    
    return app


# ==================== 主程序入口 ====================

async def main():
    """啟動 HTTP 服務器"""
    app = await create_app()
    
    host = '0.0.0.0'
    port = 8000
    
    print("=" * 60)
    print("🚀 DeepAnalyze HTTP Server 正在啟動...")
    print("=" * 60)
    print(f"📍 監聽地址: http://{host}:{port}")
    print(f"🔗 健康檢查: http://localhost:{port}/health")
    print(f"📋 工具列表: http://localhost:{port}/v1/tools/list")
    print("=" * 60)
    print("\n可用的 API 端點:")
    print("  GET  /health")
    print("  GET  /v1/tools/list")
    print("  POST /v1/tools/deepanalyze_generate")
    print("  POST /v1/tools/execute_python_code")
    print("  POST /v1/tools/list_workspace_files")
    print("  POST /v1/tools/read_file_content")
    print("=" * 60)
    print("\n按 Ctrl+C 停止服務器\n")
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    
    # 保持服務器運行
    try:
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        print("\n\n👋 正在關閉服務器...")
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n服務器已停止")
