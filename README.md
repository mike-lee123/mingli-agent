# 命理合參 Agent

排紫微斗數、八字、六爻，並用 Claude 對照解讀。命盤與卦象由程式計算，AI 只負責解說。傳統命理僅供參考。

## 部署到 Streamlit Community Cloud
1. 把這個資料夾的**全部內容**上傳到 GitHub（包含 `vendor`、`.streamlit` 資料夾與 `packages.txt`）。
2. 到 https://share.streamlit.io 按 Create app，Main file path 填 `app.py`。
3. 命盤、流年、AI 提示詞都不用金鑰。要在網站上直接問 AI，可在左側填自己的金鑰，或在 App settings → Secrets 設定：

```toml
ANTHROPIC_API_KEY = "你的金鑰"
AGENT_PIN = "自己取的長密碼"
```

兩個都要設。網站是公開的，只有輸入正確 AI 密碼的人能用擁有者的金鑰；15 分鐘內錯 5 次會鎖 15 分鐘。

## 隱私
出生資料與金鑰只存在該次瀏覽，不寫入檔案。使用 AI 提問時，出生時間與命盤會送到 Anthropic。

## 來源
- 紫微排盤：`vendor/ziwei_ni.cjs` 由 [Renhuai123/ziwei-doushu](https://github.com/Renhuai123/ziwei-doushu)（MIT）合併而成，授權見 `vendor/LICENSE-ziwei-doushu.txt`。
- 農曆與節氣：[lunar-python](https://github.com/6tail/lunar-python)（MIT）。
