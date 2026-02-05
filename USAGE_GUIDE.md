# DeepAnalyze MCP Server 使用指南

## stdio 模式 MCP Server 簡介

DeepAnalyze MCP Server 使用 **stdio（標準輸入輸出）模式**，這是 MCP 協議的標準通信方式。它不是 HTTP 服務器，而是通過標準輸入輸出與 MCP 客戶端（如 Claude Desktop、VSCode、Cline 等）進行通信。

---

## 📋 配置方式

### 1. Claude Desktop 配置

Claude Desktop 是使用 MCP Server 最簡單的方式。

#### Windows 配置路徑

編輯文件：`%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "deepanalyze": {
      "command": "python",
      "args": ["C:\\code\\vscode\\agents\\DeepAnalyze\\mcp\\server.py"],
      "cwd": "C:\\code\\vscode\\agents\\DeepAnalyze\\mcp",
      "env": {
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

#### macOS/Linux 配置路徑

編輯文件：`~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "deepanalyze": {
      "command": "python3",
      "args": ["/path/to/DeepAnalyze/mcp/server.py"],
      "cwd": "/path/to/DeepAnalyze/mcp",
      "env": {
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

**配置後重啟 Claude Desktop**，您將在對話界面看到 🔌 圖標，表示 MCP Server 已連接。

---

### 2. VS Code（使用 Cline 擴展）

如果您使用 VS Code 的 Cline 擴展，需要在 Cline 設定中添加 MCP Server：

1. 打開 VS Code 設定（`Ctrl+,` 或 `Cmd+,`）
2. 搜索 "Cline"
3. 找到 "MCP Servers" 設定
4. 添加以下配置：

```json
{
  "deepanalyze": {
    "command": "python",
    "args": ["C:\\code\\vscode\\agents\\DeepAnalyze\\mcp\\server.py"],
    "cwd": "C:\\code\\vscode\\agents\\DeepAnalyze\\mcp"
  }
}
```

---

### 3. 其他 MCP 客戶端

任何支持 MCP 協議的客戶端都可以使用此 Server。只需按照該客戶端的配置方式添加上述配置即可。

---

## 🚀 使用場景與範例

### 場景 1：數據分析與可視化

**準備工作：**

1. 準備數據文件（如 `sales.csv`）放在工作目錄
2. 確保 DeepAnalyze API 服務正在運行

**在 Claude Desktop 中的對話：**

```
用戶：請使用 deepanalyze_generate 工具分析我的銷售數據

參數：
- prompt: "分析 sales.csv 中的銷售趨勢，按月份統計總銷售額，並生成折線圖"
- workspace: "C:/data/sales"
- model_name: "DeepAnalyze-8B"
- api_url: "http://192.168.71.22:1234/v1/chat/completions"
```

**DeepAnalyze 會自動：**

1. 讀取 sales.csv 文件
2. 生成數據處理代碼
3. 執行代碼並查看結果
4. 根據結果調整代碼（如有錯誤）
5. 生成可視化圖表
6. 重複迭代直到完成任務
7. 返回最終答案和生成的文件

---

### 場景 2：快速執行 Python 代碼

如果您只需要執行一段簡單的代碼而不需要多輪推理：

```
用戶：請使用 execute_python_code 工具執行以下代碼

參數：
- code: |
    import pandas as pd
    df = pd.read_csv('data.csv')
    print(df.describe())
    print("\n前5行數據：")
    print(df.head())
- workspace_dir: "C:/data/analysis"
```

---

### 場景 3：探索工作目錄

在分析前先查看可用的數據文件：

```
用戶：請使用 list_workspace_files 工具列出目錄中的文件

參數：
- workspace_dir: "C:/data/analysis"
```

返回：

```json
{
  "files": [
    {
      "name": "sales.csv",
      "size": "245.3KB",
      "path": "C:/data/analysis/sales.csv"
    },
    {
      "name": "products.csv",
      "size": "89.1KB",
      "path": "C:/data/analysis/products.csv"
    }
  ],
  "count": 2
}
```

---

### 場景 4：讀取文件內容

查看文件前幾行以了解數據結構：

```
用戶：請使用 read_file_content 工具讀取文件內容

參數：
- file_path: "C:/data/analysis/sales.csv"
- max_chars: 1000
```

---

## 🔧 工具詳細說明

### 1. deepanalyze_generate（推薦用於複雜分析）

**功能：** 多輪推理分析，自動生成和執行代碼

**參數：**

- `prompt` (必填)：分析請求描述
- `workspace` (必填)：工作目錄絕對路徑
- `model_name`：模型名稱，預設 "DeepAnalyze-8B"
- `api_url`：vLLM API URL，預設 "http://192.168.71.22:1234/v1/chat/completions"
- `temperature`：生成溫度，預設 0.5
- `max_tokens`：最大 token 數，預設 32768
- `max_rounds`：最大推理輪數，預設 30

**適用場景：**

- 複雜數據分析
- 需要多次迭代的任務
- 自動生成圖表報告
- 數據清洗與轉換

---

### 2. execute_python_code（快速執行）

**功能：** 在獨立子進程中安全執行 Python 代碼

**參數：**

- `code` (必填)：要執行的 Python 代碼
- `workspace_dir` (必填)：工作目錄絕對路徑
- `timeout_sec`：超時秒數，預設 120

**適用場景：**

- 快速數據查看
- 簡單計算
- 測試代碼片段

---

### 3. list_workspace_files（探索目錄）

**功能：** 列出工作目錄中的所有文件

**參數：**

- `workspace_dir` (必填)：工作目錄絕對路徑

**返回：**

- 文件列表（名稱、路徑、大小）
- 文件總數

---

### 4. read_file_content（讀取文件）

**功能：** 讀取文件內容

**參數：**

- `file_path` (必填)：文件絕對路徑
- `encoding`：文件編碼，預設 "utf-8"
- `max_chars`：最大讀取字元數，預設 10000，-1 為全部

---

## 💡 實際使用流程

### 完整數據分析工作流程

**步驟 1：探索數據**

```
用戶：請列出 C:/data/sales 目錄中的所有文件

Claude 使用 list_workspace_files 工具
```

**步驟 2：查看數據結構**

```
用戶：請讀取 sales.csv 的前 500 個字元

Claude 使用 read_file_content 工具
```

**步驟 3：執行分析**

```
用戶：請分析這個銷售數據，計算：
1. 月度銷售總額
2. 最暢銷的產品 Top 10
3. 生成銷售趨勢折線圖
4. 生成產品銷售柱狀圖

Claude 使用 deepanalyze_generate 工具
```

**步驟 4：調整與優化**

```
用戶：請把圖表的標題改為中文，並增加數據標籤

Claude 再次使用 deepanalyze_generate 或 execute_python_code 工具
```

---

## 🔍 故障排除

### 問題 1：Claude Desktop 看不到 MCP Server

**解決方案：**

1. 檢查配置文件路徑是否正確
2. 確保 JSON 格式正確（無多餘逗號）
3. 重啟 Claude Desktop
4. 查看 Claude Desktop 的日誌文件

### 問題 2：執行失敗或超時

**解決方案：**

1. 增加 `timeout_sec` 參數
2. 檢查數據文件是否存在且可讀取
3. 確保 DeepAnalyze API 服務正在運行
4. 檢查 `api_url` 是否正確

### 問題 3：中文亂碼

**解決方案：**

1. 確保配置中有 `"PYTHONIOENCODING": "utf-8"`
2. 在代碼中指定編碼：`pd.read_csv('file.csv', encoding='utf-8')`

### 問題 4：找不到數據文件

**解決方案：**

1. 使用絕對路徑
2. 確保 `workspace` 或 `workspace_dir` 參數正確
3. 使用 `list_workspace_files` 確認文件存在

---

## 📚 與 HTTP Server 的區別

我也創建了 `http_server.py`，這兩種模式的區別：

| 特性         | stdio 模式 (server.py) | HTTP 模式 (http_server.py) |
| ------------ | ---------------------- | -------------------------- |
| **通信方式** | 標準輸入輸出           | HTTP REST API              |
| **適用場景** | MCP 客戶端集成         | 直接 API 調用              |
| **使用方式** | 配置到 Claude/VSCode   | curl/Postman 測試          |
| **推薦用途** | 生產環境               | 測試開發                   |

**推薦使用 stdio 模式（server.py）** 進行實際的數據分析工作，因為：

1. 與 AI 助手無縫集成
2. 更好的對話體驗
3. 自動管理工具調用

---

## 🎯 最佳實踐

1. **使用絕對路徑**：避免路徑問題
2. **先探索後分析**：使用 `list_workspace_files` 和 `read_file_content`
3. **合理設置超時**：大數據集需要更長時間
4. **迭代優化**：使用 `deepanalyze_generate` 自動調整
5. **保存結果**：將圖表和報告保存到工作目錄

---

## 📖 更多資源

- MCP 協議文檔：https://modelcontextprotocol.io
- DeepAnalyze 主文檔：../README.md
- 範例分析：../example/

如有問題，請參考 `test_server.py` 中的測試用例。
