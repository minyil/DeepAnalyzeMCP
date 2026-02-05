"""
DeepAnalyze MCP Server 互動測試腳本
用於在命令行中測試 stdio 模式的 MCP Server

使用方式：
    python interactive_test.py
"""

import json
import subprocess
import sys
from pathlib import Path


def send_mcp_request(process, method: str, params: dict = None):
    """發送 MCP 請求到 server"""
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params or {}
    }
    
    request_json = json.dumps(request) + "\n"
    print(f"\n📤 發送請求：{method}")
    print(f"參數：{json.dumps(params, indent=2, ensure_ascii=False)}")
    
    process.stdin.write(request_json)
    process.stdin.flush()
    
    # 讀取響應
    response_line = process.stdout.readline()
    if response_line:
        response = json.loads(response_line)
        print(f"\n📥 收到響應：")
        print(json.dumps(response, indent=2, ensure_ascii=False))
        return response
    return None


def main():
    print("=" * 60)
    print("🚀 DeepAnalyze MCP Server 互動測試")
    print("=" * 60)
    
    # 啟動 MCP Server
    server_path = Path(__file__).parent / "server.py"
    print(f"\n啟動 MCP Server: {server_path}")
    
    process = subprocess.Popen(
        [sys.executable, str(server_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )
    
    try:
        # 測試 1: 初始化
        print("\n" + "=" * 60)
        print("測試 1: 初始化 MCP Server")
        print("=" * 60)
        
        send_mcp_request(process, "initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "test-client",
                "version": "1.0.0"
            }
        })
        
        # 測試 2: 列出工具
        print("\n" + "=" * 60)
        print("測試 2: 列出所有可用工具")
        print("=" * 60)
        
        response = send_mcp_request(process, "tools/list", {})
        
        if response and "result" in response:
            tools = response["result"].get("tools", [])
            print(f"\n✅ 找到 {len(tools)} 個工具：")
            for tool in tools:
                print(f"  - {tool['name']}: {tool['description'][:50]}...")
        
        # 測試 3: 列出工作區檔案
        print("\n" + "=" * 60)
        print("測試 3: 列出工作區檔案")
        print("=" * 60)
        
        # 使用當前目錄作為測試
        test_workspace = str(Path.cwd())
        
        response = send_mcp_request(process, "tools/call", {
            "name": "list_workspace_files",
            "arguments": {
                "workspace_dir": test_workspace
            }
        })
        
        # 測試 4: 執行簡單的 Python 代碼
        print("\n" + "=" * 60)
        print("測試 4: 執行 Python 代碼")
        print("=" * 60)
        
        test_code = """
import sys
print(f"Python 版本: {sys.version}")
print(f"當前工作目錄: {__import__('os').getcwd()}")

# 簡單計算
result = sum(range(1, 11))
print(f"1 到 10 的總和: {result}")
"""
        
        response = send_mcp_request(process, "tools/call", {
            "name": "execute_python_code",
            "arguments": {
                "code": test_code,
                "workspace_dir": test_workspace,
                "timeout_sec": 30
            }
        })
        
        print("\n" + "=" * 60)
        print("✅ 測試完成！")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  測試被中斷")
    except Exception as e:
        print(f"\n\n❌ 錯誤: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 關閉 server
        process.terminate()
        process.wait(timeout=5)
        print("\n👋 MCP Server 已關閉")


if __name__ == "__main__":
    main()
