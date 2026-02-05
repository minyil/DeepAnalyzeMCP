"""
簡單的 MCP Server 使用範例
演示如何通過編程方式調用 DeepAnalyze MCP Server
"""

import asyncio
import sys
from pathlib import Path

# 導入 MCP Server 的處理函數
sys.path.insert(0, str(Path(__file__).parent))

from deepanalyze_core import (
    DeepAnalyzeVLLM,
    execute_code_safe,
    collect_workspace_files,
    extract_answer_from_response,
)


def demo_1_generate():
    """示例 1: 測試 DeepAnalyze Generate 多輪推理功能"""
    print("=" * 60)
    print("示例 1: DeepAnalyze Generate 多輪推理")
    print("=" * 60)
    
    # 使用目標數據所在的目錄作為工作目錄
    workspace = Path("C:/code/vscode/opencode/testing")
    print(f"工作目錄: {workspace}\n")
    
    # 檢查數據文件是否存在
    data_file = workspace / "diabetes.csv"
    if not data_file.exists():
        print(f"❌ 錯誤: 數據文件不存在: {data_file}")
        return
    else:
        print(f"✅ 找到數據文件: {data_file}\n")
    
    # 使用 DeepAnalyze Generate 進行多輪推理
    print("🤖 啟動 DeepAnalyze 多輪推理分析...")
    print("-" * 60)
    
    # 使用配置文件（會自動讀取 config.json）
    analyzer = DeepAnalyzeVLLM(
        model_name="DeepAnalyze-8B",
        max_rounds=10
    )
    prompt = """資料分析任務：
請讀取 diabetes.csv 文件，計算各欄位之間的相關係數，並繪製熱力圖，
用隨機森林建立分類模型，並解釋模型內容，把圖檔存在當前目錄內，把分析內容用json格式存在當前目錄"""
#    prompt = """資料分析任務：
#請讀取 diabetes.csv 文件，計算各欄位之間的相關係數，並繪製熱力圖。
#
#要求：
#1. 使用 pandas 讀取 diabetes.csv
#2. 計算相關係數矩陣
#3. 使用 seaborn 繪製熱力圖，要求：
#   - 顯示數值標籤（annot=True）
#   - 使用適合的顏色方案（如 RdYlBu_r）
#   - 圖表大小至少 10x8 英寸
#4. 保存為 diabetes_heatmap.png（在當前目錄）
#
#請使用 Python 代碼完成。"""
    
    print(f"📝 分析請求:\n{prompt}\n")
    print("⏳ 執行中（這可能需要一些時間）...\n")
    
    try:
        result = analyzer.generate(
            prompt=prompt,
            workspace=str(workspace),
            temperature=0.5,
            max_tokens=4096
        )
        
        reasoning = result.get("reasoning", "")
        answer = extract_answer_from_response(reasoning)
        
        print("-" * 60)
        print("📊 推理過程:")
        print("-" * 60)
        # 顯示完整推理過程
        print(reasoning)
        
        if answer:
            print("\n" + "-" * 60)
            print("📋 最終答案:")
            print("-" * 60)
            print(answer)
        
        # 檢查生成的文件
        print("\n" + "-" * 60)
        print("📁 生成的檔案:")
        print("-" * 60)
        files = collect_workspace_files(str(workspace))
        for f in files:
            if f['name'].endswith('.png') or f['name'] == 'diabetes.csv':
                print(f"  📄 {f['name']:30s} {f['size']:>10s}")
        
        # 特別檢查熱力圖
        heatmap_file = workspace / "diabetes_heatmap.png"
        if heatmap_file.exists():
            size = heatmap_file.stat().st_size
            print(f"\n✅ 熱力圖已生成: {heatmap_file}")
            print(f"   檔案大小: {size:,} bytes ({size/1024:.1f} KB)")
        else:
            print(f"\n⚠️  熱力圖未找到: {heatmap_file}")
            print("   這可能是因為 exec() 執行環境的問題")
        
        print("\n✅ Generate 功能測試完成！\n")
        
    except Exception as e:
        print(f"\n❌ 錯誤: {e}")
        import traceback
        traceback.print_exc()
        from deepanalyze_core import load_config
        config = load_config()
        print("💡 提示: 請確保 DeepAnalyze API 服務正在運行")
        print(f"   API URL: {config.get('api_url', 'http://192.168.71.22:1234/v1/chat/completions')}")
        print("\n⚠️  跳過此測試，繼續下一個示例...\n")


def demo_2_execute_code():
    """示例 2: 執行 Python 代碼"""
    print("=" * 60)
    print("示例 2: 執行 Python 代碼")
    print("=" * 60)
    
    workspace = Path.cwd()
    
    code = """
import pandas as pd
import numpy as np

# 創建示例數據
data = {
    '日期': pd.date_range('2024-01-01', periods=5),
    '銷售額': [1200, 1500, 1800, 1600, 2000],
    '訪客數': [120, 150, 180, 160, 200]
}

df = pd.DataFrame(data)

print("銷售數據摘要：")
print(df)
print(f"\\n總銷售額: {df['銷售額'].sum()}")
print(f"平均銷售額: {df['銷售額'].mean():.2f}")
print(f"最高銷售額: {df['銷售額'].max()}")
"""
    
    print("執行代碼：")
    print("-" * 60)
    print(code)
    print("-" * 60)
    
    print("\n執行結果：")
    print("-" * 60)
    output = execute_code_safe(code, str(workspace), timeout_sec=30)
    print(output)
    print("-" * 60)
    
    print("\n✅ 完成！\n")


def demo_3_data_analysis_workflow():
    """示例 3: 完整的數據分析工作流程"""
    print("=" * 60)
    print("示例 3: 完整的數據分析工作流程")
    print("=" * 60)
    
    workspace = Path.cwd()
    
    # 步驟 1: 創建測試數據
    print("\n📊 步驟 1: 創建測試數據")
    create_data_code = """
import pandas as pd
import numpy as np

# 創建示例銷售數據
np.random.seed(42)
dates = pd.date_range('2024-01-01', periods=30)
sales = np.random.randint(1000, 3000, size=30)
products = np.random.choice(['產品A', '產品B', '產品C'], size=30)

df = pd.DataFrame({
    '日期': dates,
    '銷售額': sales,
    '產品': products
})

# 保存到 CSV
df.to_csv('test_sales.csv', index=False, encoding='utf-8-sig')
print("✅ 已創建 test_sales.csv")
print(f"共 {len(df)} 筆數據")
"""
    
    output = execute_code_safe(create_data_code, str(workspace))
    print(output)
    
    # 步驟 2: 分析數據
    print("\n📈 步驟 2: 分析數據")
    analyze_code = """
import pandas as pd

# 讀取數據
df = pd.read_csv('test_sales.csv', encoding='utf-8-sig')

print("數據概覽：")
print(df.head())

print("\\n統計摘要：")
print(df.describe())

print("\\n按產品統計：")
product_stats = df.groupby('產品')['銷售額'].agg(['count', 'mean', 'sum'])
print(product_stats)

print("\\n總銷售額:", df['銷售額'].sum())
"""
    
    output = execute_code_safe(analyze_code, str(workspace))
    print(output)
    
    # 步驟 3: 生成圖表
    print("\n📊 步驟 3: 生成圖表")
    plot_code = """
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # 使用非交互式後端

# 設置中文字體
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# 讀取數據
df = pd.read_csv('test_sales.csv', encoding='utf-8-sig')
df['日期'] = pd.to_datetime(df['日期'])

# 創建圖表
fig, axes = plt.subplots(2, 1, figsize=(12, 8))

# 圖表 1: 每日銷售趨勢
axes[0].plot(df['日期'], df['銷售額'], marker='o', linewidth=2)
axes[0].set_title('每日銷售趨勢', fontsize=14, fontweight='bold')
axes[0].set_xlabel('日期')
axes[0].set_ylabel('銷售額')
axes[0].grid(True, alpha=0.3)

# 圖表 2: 產品銷售對比
product_sales = df.groupby('產品')['銷售額'].sum()
axes[1].bar(product_sales.index, product_sales.values, color=['#FF6B6B', '#4ECDC4', '#45B7D1'])
axes[1].set_title('產品銷售額對比', fontsize=14, fontweight='bold')
axes[1].set_xlabel('產品')
axes[1].set_ylabel('總銷售額')
axes[1].grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig('sales_analysis.png', dpi=150, bbox_inches='tight')
print("✅ 已生成圖表: sales_analysis.png")
"""
    
    output = execute_code_safe(plot_code, str(workspace))
    print(output)
    
    # 步驟 4: 列出生成的檔案
    print("\n📁 步驟 4: 檢查生成的檔案")
    files = collect_workspace_files(str(workspace))
    
    generated_files = [f for f in files if f['name'] in ['test_sales.csv', 'sales_analysis.png']]
    
    if generated_files:
        print("✅ 已生成以下檔案：")
        for f in generated_files:
            print(f"  📄 {f['name']:30s} {f['size']:>10s}")
    
    print("\n✅ 完整工作流程完成！\n")


def main():
    """主函數"""
    print("\n" + "=" * 60)
    print("🚀 DeepAnalyze MCP Server 功能演示")
    print("=" * 60)
    print("\n這個腳本演示了 MCP Server 的核心功能：")
    print("1. DeepAnalyze Generate 多輪推理分析")
    print("2. 執行 Python 代碼")
    print("3. 完整的數據分析工作流程")
    print("\n" + "=" * 60 + "\n")
    
    try:
        # 運行示例
        demo_1_generate()
        input("按 Enter 繼續下一個示例...")
        
        demo_2_execute_code()
        input("按 Enter 繼續下一個示例...")
        
        demo_3_data_analysis_workflow()
        
        print("\n" + "=" * 60)
        print("🎉 所有示例完成！")
        print("=" * 60)
        
        print("\n💡 提示：")
        print("  - 在實際使用中，這些功能通過 MCP 協議調用")
        print("  - 配置到 Claude Desktop 後可以自然對話調用")
        print("  - 參考 USAGE_GUIDE.md 了解完整配置方法")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  演示被中斷")
    except Exception as e:
        print(f"\n\n❌ 錯誤: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
