"""
Test script to verify Google Gemini API connectivity.
"""

from __future__ import annotations

import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
from dotenv import load_dotenv

load_dotenv()

def test_gemini():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        print("❌ 未检测到有效的 GEMINI_API_KEY！")
        print("💡 请先在项目根目录的 .env 文件中填入从 https://aistudio.google.com/ 获取的 Key。")
        return False

    from processor import extract_interaction_text, get_gemini_model_chain, make_gemini_client

    preferred_model = os.getenv("GEMINI_MODEL", "auto")
    models_to_try = get_gemini_model_chain()

    print(f"🔑 正在使用 API Key 测试连接 Google Gemini v1 Interactions API (优先: {preferred_model} -> 实际链路: {models_to_try})...")

    try:
        client = make_gemini_client(api_key, timeout_ms=20000)

        last_error = None
        for m in models_to_try:
            try:
                print(f"  👉 正在尝试调用模型: {m} ...")
                interaction = client.interactions.create(
                    model=m,
                    input="用中文简短回答一句话：你是谁，你能帮AI资讯雷达网站做什么？",
                    store=False,
                    timeout=20.0,
                )
                txt = extract_interaction_text(interaction)
                if txt:
                    print(f"\n✅ Gemini Interactions API 响应成功 (成功模型: {m})：")
                    print("-" * 40)
                    print(txt)
                    print("-" * 40)
                    return True
            except Exception as e:
                print(f"     ⚠️ 模型 {m} 暂时不可用: {str(e)[:90]}")
                last_error = e
                continue

        print(f"\n❌ 所有候选模型连接均失败: {last_error}")
        return False
    except Exception as e:
        print(f"\n❌ 初始化客户端失败: {e}")
        return False

if __name__ == "__main__":
    test_gemini()
