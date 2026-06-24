# Bill Splitter

A Streamlit app for splitting restaurant receipts. Read the items off a
receipt photo, assign them to people, add shared items, and get a per-person
total with tax and tip handled automatically.

The headline feature is a **FREE manual-paste mode** that needs no API key and
no optional dependencies. Paid API modes are available if you want fully
automated receipt reading.

## Quick Start

```bash
pip install streamlit pillow
streamlit run bill_splitter_v2.py
```

`bill_splitter_v2.py` is the primary app. (Windows users can double-click
`run.bat`, which launches the same app.)

## Receipt-Reading Modes

The app offers three ways to get items off a receipt. You pick one with the
radio buttons at the top.

| Mode | Cost | API key | Extra dependencies |
| --- | --- | --- | --- |
| **FREE - Manual (paste JSON)** | Free | None | None (streamlit + pillow only) |
| **Claude API** | ~$0.01/receipt | Yes (Anthropic) | `anthropic` |
| **GPT-4 Vision API** | ~$0.01/receipt | Yes (OpenAI) | `openai` |

### FREE - Manual (recommended)

No API key, no extra packages. You upload your receipt to the free
[Claude.ai](https://claude.ai) or [ChatGPT](https://chat.openai.com) web
interface, paste the prompt the app gives you, and paste the JSON response back
into the app. See [FREE_MODE_GUIDE.md](FREE_MODE_GUIDE.md) for step-by-step
instructions.

### Claude API / GPT-4 Vision API (optional)

These read the receipt automatically from inside the app. They require an API
key (entered in the app) and the matching Python package installed. Each call
costs roughly $0.01 per receipt. If the package isn't installed, the app tells
you which one to `pip install`.

## Installation

**Minimal (FREE mode only):**

```bash
pip install streamlit pillow
```

**Full (enables the API modes):**

```bash
pip install -r requirements.txt
```

## Using the App

1. Choose a receipt-reading mode and set your **Tax %** and **Tip %**.
2. Upload your receipt image (PNG, JPG, JPEG, or WEBP).
3. Load items into the pool (paste JSON in FREE mode, or click the read button
   in an API mode). Items with a quantity greater than 1 are split into
   individual unit-priced entries.
4. Assign each item to a person by clicking that person's button. You can also
   add items manually.
5. Add any **Shared Items** that should be split evenly among everyone.
6. Read the **Final Breakdown** for each person's total.

## Tax & Tip Behavior

- Tip is calculated on the **subtotal only**, before tax (not on the tax-inclusive total).
- Shared items are split **evenly** among all people.
- Each person's total is `(their items + their share of shared items) + tax + tip`.

## Project Layout

| File | Purpose |
| --- | --- |
| `bill_splitter_v2.py` | **Primary app.** FREE manual-paste mode plus optional Claude / GPT-4 Vision API modes. |
| `bill_splitter.py` | **Deprecated v1**, kept for reference. Uses local Ollama models and OpenCV image enhancement. Not recommended. |
| `receipt_utils.py` | Pure helper functions (JSON extraction, quantity splitting, price filling) shared by both front-ends. |
| `test_receipt_utils.py` | Unit tests for `receipt_utils.py`. |
| `requirements.txt` | Full dependency set (core + optional API/OCR backends + testing). |
| `requirements_simple.txt` | Minimal dependency set for FREE mode. |
| `run.bat` | Windows launcher for `bill_splitter_v2.py`. |
| `FREE_MODE_GUIDE.md` | Walkthrough of the no-API-key FREE mode. |

## Testing

```bash
pytest
```
