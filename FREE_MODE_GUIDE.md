# FREE Mode Guide - No API Key Needed!

## How to Use Bill Splitter 100% FREE

You don't need an API key! Just use Claude.ai or ChatGPT's free web interface.

### Step-by-Step:

1. **Run the app:**
   ```bash
   streamlit run bill_splitter_v2.py
   ```

2. **Select the "FREE - Manual (paste from Claude.ai or ChatGPT)" mode** at the top

3. **Upload your receipt** in the app

4. **Copy the prompt** shown in the app (it will look like this):
   ```
   Extract ALL food/drink items from this receipt.

   For each item, detect:
   - The EXACT item name (remove quantity indicators)
   - The TOTAL price for that line
   - The QUANTITY (look for "3 Burger", etc.)
   ...
   ```

5. **Open one of these (both are FREE):**
   - [Claude.ai](https://claude.ai) ← Recommended, more accurate
   - [ChatGPT](https://chat.openai.com)

6. **In Claude.ai or ChatGPT:**
   - Click the image upload button
   - Upload your receipt
   - Paste the prompt you copied
   - Hit send

7. **Copy the JSON response** (it will look like):
   ```json
   {
     "items": [
       {"name": "Masamune Burger", "price": 20.00, "quantity": 3},
       {"name": "Fries", "price": 5.50, "quantity": 1}
     ],
     "subtotal": 65.50
   }
   ```

8. **Paste it into the app** in the "Paste JSON here" box

9. **Click "Load Items"** — items with a quantity greater than 1 are split into
   individual unit-priced entries (e.g. 3 burgers at $60 become three $20 items)

10. **Assign items to people** by clicking the person buttons. Add any shared
    items (split evenly), then read the per-person Final Breakdown.

11. **Done!**

---

## Why This Works

- Claude.ai and ChatGPT web interfaces are FREE
- They can read images just as well as the API
- You're just manually copying/pasting instead of automation
- Takes 30 seconds extra but costs $0

## Example

**Receipt shows:**
```
3 Masamune Burger    $60.00
French Fries         $5.50
Coke x2              $8.00
```

**Claude/ChatGPT returns:**
```json
{
  "items": [
    {"name": "Masamune Burger", "price": 60.00, "quantity": 3},
    {"name": "French Fries", "price": 5.50, "quantity": 1},
    {"name": "Coke", "price": 8.00, "quantity": 2}
  ],
  "subtotal": 73.50
}
```

**App creates:**
- Masamune Burger - $20.00
- Masamune Burger - $20.00
- Masamune Burger - $20.00
- French Fries - $5.50
- Coke - $4.00
- Coke - $4.00

Then you just click to assign each item to people!
