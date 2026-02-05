"""
DeepAnalyze Core Module
封裝 DeepAnalyzeVLLM 類別，提供代碼生成與執行功能
"""

import re
import io
import os
import sys
import traceback
import contextlib
import subprocess
import tempfile
import json
from pathlib import Path
from typing import Optional
import requests


def load_config(config_path: str = None) -> dict:
    """讀取配置文件
    
    Args:
        config_path: 配置文件路徑，如果為 None 則使用預設路徑
        
    Returns:
        配置字典
    """
    if config_path is None:
        # 使用當前文件所在目錄的 config.json
        config_path = Path(__file__).parent / "config.json"
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        # 如果配置文件不存在，返回預設配置
        return {
            "api_url": "http://192.168.71.22:1234/v1/chat/completions",
            "model_name": "deepseek-ai/DeepSeek-R1",
            "max_rounds": 30,
            "default_temperature": 0.1,
            "default_max_tokens": 32768
        }
    except Exception as e:
        print(f"警告：讀取配置文件失敗 ({e})，使用預設配置", file=sys.stderr)
        return {
            "api_url": "http://192.168.71.22:1234/v1/chat/completions",
            "model_name": "deepseek-ai/DeepSeek-R1",
            "max_rounds": 30,
            "default_temperature": 0.1,
            "default_max_tokens": 32768
        }


class DeepAnalyzeVLLM:
    """
    DeepAnalyzeVLLM provides functionality to generate and execute code
    using a vLLM API with multi-round reasoning.
    """

    def __init__(
        self,
        model_name: str = None,
        api_url: str = None,
        max_rounds: int = None,
        config_path: str = None,
    ):
        # 讀取配置文件
        config = load_config(config_path)
        
        # 使用提供的參數覆蓋配置，否則使用配置文件中的值
        self.model_name = model_name or config.get("model_name", "deepseek-ai/DeepSeek-R1")
        self.api_url = api_url or config.get("api_url", "http://192.168.71.22:1234/v1/chat/completions")
        self.max_rounds = max_rounds or config.get("max_rounds", 30)

    def execute_code(self, code_str: str) -> str:
        """
        Executes Python code and captures stdout and stderr outputs.
        Returns the output or formatted error message.
        """
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        # 準備執行環境，包含必要的內建函數
        exec_globals = {
            '__builtins__': __builtins__,
            '__name__': '__main__',
        }
        
        # 添加 matplotlib 後端設置到代碼前面（如果代碼使用 matplotlib）
        if 'matplotlib' in code_str or 'plt' in code_str:
            matplotlib_setup = """
import matplotlib
matplotlib.use('Agg')
"""
            code_str = matplotlib_setup + code_str

        try:
            with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(
                stderr_capture
            ):
                exec(code_str, exec_globals)
            output = stdout_capture.getvalue()
            if stderr_capture.getvalue():
                output += stderr_capture.getvalue()
            return output if output else "[No output]"
        except Exception as exec_error:
            code_lines = code_str.splitlines()
            tb_lines = traceback.format_exc().splitlines()
            error_line = None

            # Attempt to extract line number from traceback
            for line in tb_lines:
                if 'File "<string>", line' in line:
                    try:
                        line_num = int(line.split(", line ")[1].split(",")[0])
                        error_line = line_num
                        break
                    except (IndexError, ValueError):
                        continue

            # Build formatted error message
            error_message = "Traceback (most recent call last):\n"
            if error_line and 1 <= error_line <= len(code_lines):
                error_message += f'  File "<string>", line {error_line}, in <module>\n'
                error_message += f"    {code_lines[error_line - 1].strip()}\n"
            error_message += f"{type(exec_error).__name__}: {str(exec_error)}"
            if stderr_capture.getvalue():
                error_message += f"\n{stderr_capture.getvalue()}"
            return f"[Error]:\n{error_message.strip()}"

    def generate(
        self,
        prompt: str,
        workspace: str,
        temperature: float = 0.1,
        max_tokens: int = 32768,
        top_p: float = None,
        top_k: int = None,
    ) -> dict:
        """
        Generates content using vLLM API and executes any <Code> blocks found.
        Returns a dictionary containing the full reasoning process.
        """
        original_cwd = os.getcwd()
        os.chdir(workspace)
        reasoning = ""
        messages = [{"role": "user", "content": prompt}]
        response_message = []

        try:
            for round_idx in range(self.max_rounds):
                print(f"\n{'='*60}", file=sys.stderr)
                print(f"🔄 第 {round_idx + 1} 輪推理", file=sys.stderr)
                print(f"{'='*60}", file=sys.stderr)
                
                payload = {
                    "model": self.model_name,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "add_generation_prompt": False,
                    "stop": ["</Code>"],
                }
                if top_p is not None:
                    payload["top_p"] = top_p
                if top_k is not None:
                    payload["top_k"] = top_k

                # Call vLLM API
                print(f"📡 正在調用 LLM API...", file=sys.stderr)
                response = requests.post(
                    self.api_url,
                    headers={"Content-Type": "application/json"},
                    json=payload,
                )
                response.raise_for_status()
                response_data = response.json()

                ans = response_data["choices"][0]["message"]["content"]
                # 檢查是否因為 stop token 而停止 (支援 stop_reason 和 finish_reason)
                choice = response_data["choices"][0]
                finish_reason = choice.get("stop_reason") or choice.get("finish_reason")
                
                print(f"\n📥 LLM 回應:", file=sys.stderr)
                print(f"   finish_reason: {finish_reason}", file=sys.stderr)
                print(f"   內容長度: {len(ans)} 字元", file=sys.stderr)
                print(f"\n{'-'*60}", file=sys.stderr)
                print(ans, file=sys.stderr)
                print(f"{'-'*60}", file=sys.stderr)
                
                if finish_reason in ("stop", "</Code>") and "</Code>" not in ans:
                    ans += "</Code>"
                    print(f"✅ 已自動添加 </Code> 結束標記", file=sys.stderr)

                response_message.append(ans)

                # Check for <Code> block
                code_match = re.search(r"<Code>(.*?)</Code>", ans, re.DOTALL)
                if not code_match or "<Answer>" in ans:
                    if "<Answer>" in ans:
                        print(f"\n✅ 找到 <Answer> 標記，推理結束", file=sys.stderr)
                    else:
                        print(f"\n✅ 沒有找到 <Code> 區塊，推理結束", file=sys.stderr)
                    break

                print(f"\n🔍 找到 <Code> 區塊，準備執行代碼...", file=sys.stderr)
                code_content = code_match.group(1).strip()
                md_match = re.search(r"```(?:python)?(.*?)```", code_content, re.DOTALL)
                code_str = md_match.group(1).strip() if md_match else code_content

                # 使用 execute_code_safe 在子進程中執行代碼
                # 這樣可以正確處理 matplotlib 圖片保存
                print(f"⚙️  執行代碼中...", file=sys.stderr)
                exe_output = execute_code_safe(code_str, workspace, timeout_sec=120)
                print(f"\n📤 執行輸出:", file=sys.stderr)
                print(f"{'-'*60}", file=sys.stderr)
                print(exe_output, file=sys.stderr)
                print(f"{'-'*60}", file=sys.stderr)
                
                exe_str = f"\n<Execute>\n```\n{exe_output}\n```\n</Execute>\n" # minyi
                response_message.append(f"<Execute>\n{exe_output}\n</Execute>")

                # Append messages for next round
                messages.append({"role": "assistant", "content": ans})
                #Minyi messages.append({"role": "execute", "content": exe_output})
                messages.append({"role": "assistant", "content": exe_str})

            reasoning = "\n".join(response_message)

        except Exception:
            reasoning = "\n".join(response_message)

        # 檢查是否有最終答案，如果有則保存到 answer.json
        answer_match = re.search(r"<Answer>(.*?)</Answer>", reasoning, re.DOTALL)
        if answer_match:
            answer_content = answer_match.group(1).strip()
            answer_file = os.path.join(workspace, "answer.json")
            try:
                import json
                with open(answer_file, "w", encoding="utf-8") as f:
                    json.dump({"answer": answer_content}, f, ensure_ascii=False, indent=2)
                print(f"\n💾 答案已保存到: {answer_file}", file=sys.stderr)
            except Exception as e:
                print(f"\n⚠️  保存答案失敗: {e}", file=sys.stderr)

        os.chdir(original_cwd)
        return {"reasoning": reasoning}


def execute_code_safe(code_str: str, workspace_dir: str, timeout_sec: int = 120, keep_temp: bool = False) -> str:
    """
    在獨立子程序中執行 Python 程式碼，帶超時保護
    比 exec() 更安全，不會影響主程序狀態
    
    Args:
        code_str: 要執行的 Python 程式碼
        workspace_dir: 工作目錄
        timeout_sec: 執行超時秒數
        keep_temp: 是否保留臨時文件（用於調試，預設 False）
    """
    import time
    start_time = time.time()
    
    exec_cwd = os.path.abspath(workspace_dir)
    os.makedirs(exec_cwd, exist_ok=True)
    tmp_path = None
    
    print(f"[execute_code_safe] 開始執行", file=sys.stderr)
    print(f"[execute_code_safe] workspace_dir: {exec_cwd}", file=sys.stderr)
    print(f"[execute_code_safe] sys.executable: {sys.executable}", file=sys.stderr)
    print(f"[execute_code_safe] 代碼長度: {len(code_str)} 字元", file=sys.stderr)
    
    # 如果代碼使用 matplotlib，在開頭添加後端設置
    if 'matplotlib' in code_str or 'plt.' in code_str or 'plt,' in code_str or 'import plt' in code_str or 'seaborn' in code_str or 'sns.' in code_str:
        matplotlib_setup = """import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
"""
        # 只有在代碼開頭沒有設置 matplotlib.use 時才添加
        if 'matplotlib.use' not in code_str:
            code_str = matplotlib_setup + code_str
    
    try:
        fd, tmp_path = tempfile.mkstemp(suffix=".py", dir=exec_cwd, prefix="deepanalyze_")
        os.close(fd)
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(code_str)
        
        print(f"[execute_code_safe] 臨時檔案已創建: {tmp_path}", file=sys.stderr)
        print(f"[execute_code_safe] 檔案存在: {os.path.exists(tmp_path)}", file=sys.stderr)
        print(f"[execute_code_safe] 檔案大小: {os.path.getsize(tmp_path)} bytes", file=sys.stderr)

        child_env = os.environ.copy()
        child_env["MPLBACKEND"] = "Agg"  # 強制設置，而不是 setdefault
        child_env.setdefault("QT_QPA_PLATFORM", "offscreen")
        child_env.pop("DISPLAY", None)
        
        cmd = [sys.executable, tmp_path]
        print(f"[execute_code_safe] 執行命令: {cmd}", file=sys.stderr)
        print(f"[execute_code_safe] 開始 subprocess.run...", file=sys.stderr)

        # 明確設置 stdin=DEVNULL，避免 subprocess 等待輸入
        # 這在 MCP stdio 模式下特別重要，因為 stdin 被 MCP 協議佔用
        completed = subprocess.run(
            cmd,
            cwd=exec_cwd,
            stdin=subprocess.DEVNULL,  # 防止 subprocess 等待輸入
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_sec,
            env=child_env,
        )
        
        elapsed = time.time() - start_time
        print(f"[execute_code_safe] subprocess 完成，耗時: {elapsed:.2f}s", file=sys.stderr)
        print(f"[execute_code_safe] returncode: {completed.returncode}", file=sys.stderr)
        print(f"[execute_code_safe] stdout 長度: {len(completed.stdout or '')}", file=sys.stderr)
        print(f"[execute_code_safe] stderr 長度: {len(completed.stderr or '')}", file=sys.stderr)
        
        output = (completed.stdout or "") + (completed.stderr or "")
        
        # 如果保留臨時文件，在輸出中註明文件位置
        if keep_temp and tmp_path:
            output += f"\n[Debug] 臨時文件保留在: {tmp_path}"
        
        return output if output else "[No output]"
    except subprocess.TimeoutExpired as e:
        elapsed = time.time() - start_time
        print(f"[execute_code_safe] TIMEOUT! 耗時: {elapsed:.2f}s", file=sys.stderr)
        if keep_temp and tmp_path:
            return f"[Timeout]: execution exceeded {timeout_sec} seconds\n[Debug] 臨時文件保留在: {tmp_path}"
        return f"[Timeout]: execution exceeded {timeout_sec} seconds"
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"[execute_code_safe] ERROR: {e}, 耗時: {elapsed:.2f}s", file=sys.stderr)
        if keep_temp and tmp_path:
            return f"[Error]: {str(e)}\n[Debug] 臨時文件保留在: {tmp_path}"
        return f"[Error]: {str(e)}"
    finally:
        # 只有在不需要保留臨時文件時才刪除
        if not keep_temp:
            try:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass


def extract_code_from_response(response: str) -> Optional[str]:
    """從 <Code>...</Code> 區塊提取 Python 程式碼"""
    code_match = re.search(r"<Code>(.*?)</Code>", response, re.DOTALL)
    if not code_match:
        return None
    code_content = code_match.group(1).strip()
    md_match = re.search(r"```(?:python)?(.*?)```", code_content, re.DOTALL)
    return md_match.group(1).strip() if md_match else code_content


def extract_answer_from_response(response: str) -> Optional[str]:
    """從 <Answer>...</Answer> 區塊提取答案"""
    answer_match = re.search(r"<Answer>(.*?)</Answer>", response, re.DOTALL)
    if not answer_match:
        return None
    return answer_match.group(1).strip()


def collect_workspace_files(directory: str) -> list[dict]:
    """收集工作區檔案資訊"""
    files_info = []
    dir_path = Path(directory)
    if not dir_path.exists():
        return files_info

    for file_path in sorted(dir_path.iterdir()):
        if file_path.is_file():
            size_bytes = file_path.stat().st_size
            size_kb = size_bytes / 1024
            files_info.append({
                "name": file_path.name,
                "path": str(file_path),
                "size": f"{size_kb:.1f}KB",
                "size_bytes": size_bytes
            })
    return files_info


def format_file_info_for_prompt(files: list[dict]) -> str:
    """格式化檔案資訊為 prompt 格式"""
    if not files:
        return ""
    
    result = "# Data\n"
    for idx, f in enumerate(files, 1):
        result += f"File {idx}:\n"
        result += f"  name: {f['name']}\n"
        result += f"  size: {f['size']}\n\n"
    return result
