# Receipt Splitter

A polished web app for splitting restaurant receipts. **Upload a photo of a
receipt and the app reads the line items for you with AI** (Google Gemini) —
no manual data entry, no "paste JSON from ChatGPT" step. Then assign items to
people, mark shared items, add tax and tip, and get an exact per-person total.

> The previous Streamlit version (and its "paste JSON" flow) is now **legacy**.
> The primary app is the Next.js web app in [`web/`](web/).

## Primary app: `web/` (Next.js + Gemini)

### What it does

1. **Upload** a receipt image (drag-drop or click).
2. The server calls **Gemini** (`gemini-2.5-flash`) to extract every line item
   (name, quantity, unit price) plus subtotal / tax / tip / total.
3. Review/edit the parsed **items table**, add **people**, and assign each item
   to a person or mark it **Shared** (split equally).
4. Enter **tax** and **tip** (with quick 15/18/20% tip buttons).
5. Read the **per-person breakdown** — items + proportional tax + tip, with the
   totals always reconciling to the receipt grand total.

### Setup

```bash
cd web
npm install
cp .env.local.example .env.local   # then put your real key in it
```

Set your Gemini key in `web/.env.local`:

```
GEMINI_API_KEY=AIza...
```

The key is read **server-side only** (in the `/api/parse` route) and is never
exposed to the browser. `.env.local` is gitignored. If no key is set, the UI
shows a clear "set GEMINI_API_KEY" message and parsing is disabled gracefully.

### Run

```bash
cd web
npm run dev          # http://localhost:3000
# or pick a port:  npx next dev -p 4812
```

### Test

```bash
cd web
npm test             # pure split-math unit tests (Vitest)
```

### How Gemini is wired

`web/src/lib/gemini.ts` uses the `@google/genai` SDK, sends the uploaded image
as an inline base64 part with a structured `responseSchema`, and validates the
JSON response with Zod. This mirrors the document-extraction pattern used by the
sibling TaxAssistant app. The split math lives in `web/src/lib/split.ts` and is
fully unit-tested (`web/src/lib/split.test.ts`).

### Tax & tip behavior

- Tax and tip are split **proportionally** to each person's items subtotal.
- Shared items are split **evenly** among everyone.
- Per-person totals are penny-reconciled so they always sum to the grand total.

## Legacy: Python / Streamlit

The original Streamlit app still lives in this repo for reference:
`bill_splitter_v2.py` (primary legacy app), `bill_splitter.py` (v1), and the
pure helpers in `receipt_utils.py` with tests in `test_receipt_utils.py`.

```bash
pip install streamlit pillow
streamlit run bill_splitter_v2.py
pytest                       # runs the Python helper tests
```

That version relied on either a manual paste-JSON flow or per-call API keys
entered in the UI; the new web app supersedes it.
