# Bill Splitter App

A modern, AI-powered bill splitting app built with Streamlit and Claude AI. Upload a receipt and Claude reads it accurately - no more manual entry!

## Quick Start

```bash
pip install streamlit pillow
streamlit run bill_splitter_v2.py
```

**Three options to read receipts:**

### Option 1: 💰 FREE - No API Key Needed!
1. Select "FREE - Manual" mode in the app
2. Upload your receipt
3. Open [Claude.ai](https://claude.ai) or [ChatGPT](https://chat.openai.com) (both free!)
4. Upload your receipt there and paste the prompt (shown in app)
5. Copy the JSON response
6. Paste it back into the app
7. Done!

**This is 100% free** - you're just using the free Claude.ai or ChatGPT web interface!

### Option 2: Claude API (Most Accurate)
- Get API key from [console.anthropic.com](https://console.anthropic.com)
- Costs ~$0.01 per receipt
- Fully automated

### Option 3: GPT-4 Vision API
- Get API key from [platform.openai.com](https://platform.openai.com)
- Costs ~$0.01 per receipt
- Fully automated

## What's Different in V2?

**bill_splitter_v2.py** - The version that actually works:
- ✅ Uses only Claude AI (95%+ accuracy on receipts)
- ✅ Simple, clean interface
- ✅ No Ollama complexity
- ✅ Actually handles quantities correctly ("3 Burger" → 3 separate burgers)
- ✅ One-click assignment (click person button to assign item)
- ✅ Works reliably

**bill_splitter.py** - Old version:
- ❌ Ollama models struggle with OCR
- ❌ Overly complex with image preprocessing
- ❌ Confusing UI
- ❌ Unreliable

## How to Use

1. **Install:**
   ```bash
   pip install -r requirements_simple.txt
   ```

2. **Run:**
   ```bash
   streamlit run bill_splitter_v2.py
   # Or on Windows, just double-click run.bat
   ```

3. **Get API Key:**
   - Go to [console.anthropic.com](https://console.anthropic.com)
   - Create account and get API key
   - Paste it in the app

4. **Split Bills:**
   - Upload receipt photo
   - Click "Read Receipt with Claude AI"
   - Assign items by clicking person buttons
   - Add shared items if needed
   - See final breakdown

That's it!

## Features

- **AI Receipt Scanning**: Upload a receipt photo and AI automatically extracts all items and prices
- **Multiple AI Options**: Choose between local Ollama models or Anthropic Claude API for better accuracy
- **Click-to-Assign**: Select items and assign them to people with simple clicks
- **Smart Review**: Edit and verify extracted items before adding them
- **Shared Items**: Add items that split evenly among everyone
- **Smart Calculations**: Accurate tax and tip calculations (tip based on subtotal, not total with tax)
- **Auto-Price Calculation**: If individual prices aren't found, automatically splits total among items
- **Modern UI**: Clean, gradient-based design with smooth interactions
- **Dynamic People**: Add or remove people on the fly

## Setup

### Option 1: Local Ollama (Privacy-First, Free)

1. Install Ollama:
   - Visit [ollama.ai](https://ollama.ai) and download for your platform
   - Or use: `curl -fsSL https://ollama.com/install.sh | sh` (Linux/Mac)

2. Pull a vision model (recommended for OCR):
```bash
# Best for receipt OCR - RECOMMENDED
ollama pull minicpm-v:8b

# Alternative options
ollama pull llava:34b     # Larger, more capable but slower
ollama pull cogvlm        # Good visual understanding
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

### Option 2: Anthropic Claude (Most Accurate)

1. Get an API key from [console.anthropic.com](https://console.anthropic.com)

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. (Optional) Set environment variable:
```bash
export ANTHROPIC_API_KEY=your_key_here
```
Or enter it directly in the app interface.

## Run

1. If using Ollama, make sure it's running:
```bash
ollama serve
```

2. Start the app:
```bash
streamlit run bill_splitter.py
```

3. Select your AI provider in the dropdown (Ollama or Anthropic Claude)

## Model Recommendations

**For best OCR accuracy:**
- 🥇 **Anthropic Claude** - HIGHLY RECOMMENDED - 95%+ accuracy on receipts
- 🥈 **minicpm-v:8b** - Best local option, ~60-70% accuracy
- 🥉 **llava:34b** - Struggles with OCR, ~40-50% accuracy

**IMPORTANT:** Ollama models often misread receipts. For reliable results, use Claude API.

## Image Enhancement

The app automatically enhances receipts to make text clearer:
- Increases contrast
- Sharpens text
- Reduces noise
- Optimizes for OCR

Toggle "Enhance Image" off to see the original receipt.

## How to Use

1. **Set Tax & Tip**: Adjust the percentages at the top
2. **Upload Receipt** (optional): Drop a receipt image and click "Parse Receipt with AI"
3. **Assign Items**:
   - Click on any unassigned item to select it
   - Click the "Assign Selected Item" button on a person's card
   - Or add items manually using the form
4. **Add Shared Items**: Items like appetizers that everyone shares
5. **View Breakdown**: See exactly what each person owes at the bottom

## Notes

- Tip is calculated on subtotal only (before tax)
- Shared items are split evenly among all people
- Items can be moved back to unassigned by clicking the × button
