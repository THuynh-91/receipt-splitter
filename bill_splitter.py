import streamlit as st
import ollama
import os
from PIL import Image, ImageEnhance, ImageFilter
import base64
import io
import json
import re
import numpy as np
import cv2


# Page config
st.set_page_config(page_title="Bill Splitter", layout="wide", initial_sidebar_state="collapsed")

# Modern CSS styling
st.markdown("""
<style>
    /* Main app styling */
    .main {
        padding: 1rem 2rem;
    }

    /* Headers */
    h1 {
        font-size: 2.5rem !important;
        font-weight: 700 !important;
        margin-bottom: 0.5rem !important;
        background: linear-gradient(120deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    h2 {
        font-size: 1.5rem !important;
        font-weight: 600 !important;
        margin-top: 2rem !important;
    }

    h3 {
        font-size: 1.2rem !important;
        font-weight: 600 !important;
    }

    /* Cards */
    .card {
        background: white;
        border-radius: 12px;
        padding: 1.5rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        margin-bottom: 1rem;
        border: 1px solid #e0e0e0;
    }

    .item-card {
        background: #f8f9fa;
        border-radius: 8px;
        padding: 0.75rem 1rem;
        margin: 0.5rem 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        border: 1px solid #dee2e6;
        transition: all 0.2s ease;
    }

    .item-card:hover {
        background: #e9ecef;
        border-color: #667eea;
        cursor: pointer;
    }

    .unassigned-item {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        font-weight: 500;
    }

    .unassigned-item:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
    }

    /* Person cards */
    .person-card {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        border-radius: 12px;
        padding: 1.25rem;
        margin-bottom: 1rem;
        border: 2px solid transparent;
        transition: all 0.3s ease;
    }

    .person-card:hover {
        border-color: #667eea;
        box-shadow: 0 4px 16px rgba(102, 126, 234, 0.2);
    }

    /* Buttons */
    .stButton>button {
        border-radius: 8px;
        font-weight: 500;
        transition: all 0.2s ease;
    }

    /* Upload area */
    .uploadedFile {
        border-radius: 8px;
    }

    /* Metrics */
    .total-badge {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        font-size: 1.25rem;
        font-weight: 700;
        text-align: center;
        margin-top: 1rem;
    }

    .stNumberInput>div>div>input {
        border-radius: 8px;
    }

    .stTextInput>div>div>input {
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'people' not in st.session_state:
    st.session_state.people = ['Person 1', 'Person 2', 'Person 3']

if 'assigned_items' not in st.session_state:
    st.session_state.assigned_items = {person: [] for person in st.session_state.people}

if 'unassigned_items' not in st.session_state:
    st.session_state.unassigned_items = []

if 'shared_items' not in st.session_state:
    st.session_state.shared_items = []

if 'selected_person' not in st.session_state:
    st.session_state.selected_person = None

if 'parsed_items_pending' not in st.session_state:
    st.session_state.parsed_items_pending = None

if 'receipt_total' not in st.session_state:
    st.session_state.receipt_total = None

if 'debug_mode' not in st.session_state:
    st.session_state.debug_mode = False

# Image preprocessing function
def preprocess_receipt_image(image):
    """Enhance receipt image for better OCR accuracy"""
    # Convert PIL to OpenCV format
    img_array = np.array(image)

    # Convert to grayscale
    if len(img_array.shape) == 3:
        gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
    else:
        gray = img_array

    # Increase contrast using CLAHE (Contrast Limited Adaptive Histogram Equalization)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    enhanced = clahe.apply(gray)

    # Denoise
    denoised = cv2.fastNlMeansDenoising(enhanced, None, 10, 7, 21)

    # Sharpen
    kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
    sharpened = cv2.filter2D(denoised, -1, kernel)

    # Threshold to make text more prominent
    _, thresh = cv2.threshold(sharpened, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Convert back to PIL
    processed_image = Image.fromarray(thresh)

    return processed_image

# Title
st.markdown("# 🧾 Bill Splitter")
st.markdown("Upload a receipt or add items manually, then assign them to people")

# Settings row
col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
with col1:
    model_type = st.selectbox("AI Provider",
                             options=["Anthropic Claude (API)", "Ollama (Local)"],
                             help="⭐ Claude is MUCH more accurate for receipts. Ollama runs locally but struggles with OCR.")
with col2:
    if model_type == "Ollama (Local)":
        model_name = st.selectbox("Model",
                                 options=[
                                     "minicpm-v:8b",
                                     "llava:34b",
                                     "llava:13b",
                                     "llava:latest",
                                     "cogvlm",
                                     "moondream"
                                 ],
                                 help="Recommended: minicpm-v:8b for best OCR accuracy")
    else:
        model_name = "claude-3-5-sonnet-20241022"
        anthropic_key = st.text_input("API Key", type="password",
                                     value=os.getenv("ANTHROPIC_API_KEY", ""),
                                     help="Get from console.anthropic.com")
with col3:
    tax_rate = st.number_input("Tax %", min_value=0.0, max_value=50.0, value=8.5, step=0.1)
with col4:
    tip_rate = st.number_input("Tip %", min_value=0.0, max_value=50.0, value=15.0, step=0.1)

# Model recommendation info
col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    if model_type == "Ollama (Local)":
        st.warning("⚠️ **Ollama models often struggle with receipts.** For accurate results, switch to Claude API above.")
        if model_name in ["llava:latest", "moondream"]:
            st.error("❌ This model is not good at OCR. Try: `ollama pull minicpm-v:8b`")
        elif model_name == "minicpm-v:8b":
            st.info("✅ Best Ollama option for OCR, but Claude is still more accurate.")

        with st.expander("📖 First time using this model?"):
            st.code(f"ollama pull {model_name}", language="bash")
            st.markdown("Run this command in your terminal to download the model before using it.")

with col2:
    enhance_image = st.checkbox("Enhance Image", value=True, help="Improve contrast and sharpness for better OCR")

with col3:
    debug_mode = st.checkbox("Debug Mode", value=False, help="Show raw model output for troubleshooting")
    st.session_state.debug_mode = debug_mode

st.divider()

# Receipt Upload Section
st.markdown("### 📸 Upload Receipt")
uploaded_file = st.file_uploader("Drop your receipt image here", type=['png', 'jpg', 'jpeg', 'webp'])

if uploaded_file:
    col1, col2 = st.columns([1, 1])

    with col1:
        original_image = Image.open(uploaded_file)

        # Apply preprocessing if enabled
        if enhance_image:
            processed_image = preprocess_receipt_image(original_image)
            st.image(processed_image, caption="Enhanced Receipt (what AI sees)", use_container_width=True)
            with st.expander("Show Original"):
                st.image(original_image, caption="Original Receipt", use_container_width=True)
        else:
            processed_image = original_image
            st.image(original_image, caption="Original Receipt", use_container_width=True)

    with col2:
        # Check if we can proceed
        can_parse = True
        if model_type == "Anthropic Claude (API)" and (not HAS_ANTHROPIC or not anthropic_key):
            can_parse = False
            if not HAS_ANTHROPIC:
                st.warning("⚠️ Install anthropic: `pip install anthropic`")
            elif not anthropic_key:
                st.warning("⚠️ Please enter your Anthropic API key")

        if can_parse and st.button("🤖 Parse Receipt with AI", type="primary", use_container_width=True):
            with st.spinner(f"Analyzing receipt with {model_name}..."):
                try:
                    # Use processed image for AI
                    image_to_analyze = processed_image

                    # Convert image to base64
                    buffered = io.BytesIO()
                    image_to_analyze.save(buffered, format="PNG")
                    img_bytes = buffered.getvalue()
                    img_str = base64.b64encode(img_bytes).decode()

                    prompt = """You are analyzing a restaurant receipt. Extract ALL items EXACTLY as written.

CRITICAL INSTRUCTIONS - FOLLOW EXACTLY:

1. COPY TEXT EXACTLY: Write item names character-for-character as shown on receipt
2. DO NOT rename, rephrase, or "fix" item names
3. DETECT QUANTITIES: Look for patterns like:
   - "3 Burger" (number before item)
   - "Burger x3" (x after item)
   - "2x Fries" (number with x before)
   - "Soda (3)" (number in parentheses)
4. EXTRACT QUANTITIES: Set the quantity field based on what you see:
   - If you see "3 " at start → quantity: 3
   - If you see " x2" or "x2" at end → quantity: 2
   - If no number → quantity: 1
5. PRICES: Extract the TOTAL price for that line (not per-item price)
6. SKIP: subtotal, tax, tip, service charges, total

EXAMPLES WITH QUANTITIES:
Input: "3 Masamune Burger     $60.00"
Output: {"name": "3 Masamune Burger", "price": 60.00, "quantity": 3}
Explanation: $60 is total for 3 burgers, we'll split it later

Input: "Coke x2               $8.00"
Output: {"name": "Coke x2", "price": 8.00, "quantity": 2}

Input: "2x French Fries       $11.00"
Output: {"name": "2x French Fries", "price": 11.00, "quantity": 2}

Input: "Salad                 $12.00"
Output: {"name": "Salad", "price": 12.00, "quantity": 1}

REQUIRED JSON FORMAT (return NOTHING else):
{
  "items": [
    {"name": "EXACT TEXT FROM RECEIPT", "price": 12.99, "quantity": 3},
    {"name": "EXACT TEXT FROM RECEIPT", "price": 8.50, "quantity": 1}
  ],
  "subtotal": 21.49,
  "total": 25.00
}

CRITICAL:
- quantity MUST be a number (1, 2, 3, etc.), not 0
- If unsure about quantity, use 1
- Include quantity indicators in the name ("3 Burger" not just "Burger")

Now extract from the receipt:"""

                    # Call appropriate API
                    if model_type == "Ollama (Local)":
                        response = ollama.generate(
                            model=model_name,
                            prompt=prompt,
                            images=[img_str]
                        )
                        response_text = response['response'].strip()
                    else:  # Anthropic Claude
                        client = anthropic.Anthropic(api_key=anthropic_key)
                        message = client.messages.create(
                            model=model_name,
                            max_tokens=2048,
                            messages=[{
                                "role": "user",
                                "content": [
                                    {
                                        "type": "image",
                                        "source": {
                                            "type": "base64",
                                            "media_type": "image/png",
                                            "data": img_str,
                                        },
                                    },
                                    {
                                        "type": "text",
                                        "text": prompt
                                    }
                                ],
                            }],
                        )
                        response_text = message.content[0].text.strip()

                    # Parse response
                    # Remove markdown code blocks if present
                    if response_text.startswith("```"):
                        lines = response_text.split("```")
                        for line in lines:
                            if line.strip().startswith("{") or line.strip().startswith("json"):
                                response_text = line.replace("json", "").strip()
                                break

                    # Try to find JSON in the response
                    start_idx = response_text.find("{")
                    end_idx = response_text.rfind("}") + 1
                    if start_idx != -1 and end_idx > start_idx:
                        response_text = response_text[start_idx:end_idx]

                    data = json.loads(response_text)
                    raw_items = data.get("items", [])
                    receipt_total = data.get("subtotal", data.get("total", 0))

                    # Process quantities - split items with quantity > 1 into individual items
                    items = []
                    for item in raw_items:
                        quantity = item.get("quantity", 1)
                        total_price = item.get("price", 0)
                        item_name = item.get("name", "Unknown Item")

                        # Fallback: Try to extract quantity from name if model missed it
                        if quantity == 1:
                            # Check for patterns like "3 Burger", "2x Fries", "Coke x2"
                            match = re.match(r'^(\d+)\s*x?\s+', item_name)  # "3 Burger" or "3x Burger"
                            if not match:
                                match = re.search(r'\s*x\s*(\d+)$', item_name)  # "Burger x 3"
                            if match:
                                quantity = int(match.group(1))
                                if quantity > 1:
                                    st.warning(f"⚠️ Detected quantity {quantity} from item name: '{item_name}' - AI missed it!")

                        # If quantity > 1, split into individual items
                        if quantity > 1 and total_price > 0:
                            price_per_item = round(total_price / quantity, 2)
                            # Remove quantity indicators from name
                            clean_name = item_name
                            # Remove patterns like "3 ", "x3", "3x", " x 3" from the name
                            clean_name = re.sub(r'^\d+\s*x?\s*', '', clean_name)  # "3 Burger" or "3x Burger"
                            clean_name = re.sub(r'\s*x\s*\d+$', '', clean_name)   # "Burger x 3"
                            clean_name = re.sub(r'^\d+\s+', '', clean_name)       # "3 Burger"

                            # Add individual items
                            for _ in range(quantity):
                                items.append({
                                    "name": clean_name.strip(),
                                    "price": price_per_item
                                })
                        else:
                            # Single item or quantity = 1
                            items.append({
                                "name": item_name,
                                "price": total_price
                            })

                    # Smart price calculation for missing prices
                    items_with_no_price = [item for item in items if item.get("price", 0) == 0]
                    items_with_price = [item for item in items if item.get("price", 0) > 0]

                    if items_with_no_price and receipt_total > 0:
                        sum_of_known_prices = sum(item["price"] for item in items_with_price)
                        remaining_amount = receipt_total - sum_of_known_prices
                        price_per_unknown = remaining_amount / len(items_with_no_price) if items_with_no_price else 0

                        for item in items_with_no_price:
                            item["price"] = round(price_per_unknown, 2)

                    # Debug mode - show raw response
                    if st.session_state.debug_mode:
                        with st.expander("🔍 Debug: Raw AI Response"):
                            st.code(response_text if 'response_text' in locals() else "No response")
                            st.json({"extracted_items": items, "receipt_total": receipt_total})

                    # Store in pending review
                    st.session_state.parsed_items_pending = items
                    st.session_state.receipt_total = receipt_total
                    st.rerun()

                except Exception as e:
                    st.error(f"❌ Error parsing receipt: {str(e)}")
                    if model_type == "Ollama (Local)":
                        st.warning(f"Make sure Ollama is running: `ollama serve`")
                        st.info(f"And that you have the model: `ollama pull {model_name}`")
                        st.error("💡 **TIP:** Ollama struggles with receipts. Switch to Claude API for much better results!")
                    with st.expander("🔍 Debug: Raw AI Response"):
                        st.code(response_text if 'response_text' in locals() else "No response")

# Review parsed items
if st.session_state.parsed_items_pending:
    st.markdown("### ✏️ Review Extracted Items")
    st.info("Review and edit the items below before adding them to the pool")

    # Show receipt total
    if st.session_state.receipt_total:
        st.markdown(f"**Receipt Subtotal: ${st.session_state.receipt_total:.2f}**")

    # Create editable table
    for idx, item in enumerate(st.session_state.parsed_items_pending):
        col1, col2, col3 = st.columns([3, 2, 1])
        with col1:
            item['name'] = st.text_input("Item", value=item['name'], key=f"review_name_{idx}", label_visibility="collapsed")
        with col2:
            item['price'] = st.number_input("Price", value=float(item['price']), min_value=0.0, step=0.01,
                                           key=f"review_price_{idx}", label_visibility="collapsed")
        with col3:
            if st.button("✕", key=f"review_delete_{idx}"):
                st.session_state.parsed_items_pending.pop(idx)
                st.rerun()

    # Calculate total
    extracted_total = sum(item['price'] for item in st.session_state.parsed_items_pending)
    st.markdown(f"**Extracted Total: ${extracted_total:.2f}**")

    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        if st.button("✅ Accept Items", type="primary", use_container_width=True):
            st.session_state.unassigned_items.extend(st.session_state.parsed_items_pending)
            st.session_state.parsed_items_pending = None
            st.session_state.receipt_total = None
            st.success("Items added to pool!")
            st.rerun()
    with col2:
        if st.button("❌ Cancel", use_container_width=True):
            st.session_state.parsed_items_pending = None
            st.session_state.receipt_total = None
            st.rerun()
    with col3:
        if st.button("➕ Add Row", use_container_width=True):
            st.session_state.parsed_items_pending.append({"name": "New Item", "price": 0.0})
            st.rerun()

st.divider()

# Unassigned Items Pool
st.markdown("### 🎯 Unassigned Items")
st.markdown("**Assign items by clicking the person buttons** or use the dropdown for quick assignment")

if st.session_state.unassigned_items:
    # Show each unassigned item with assign buttons
    for idx, item in enumerate(st.session_state.unassigned_items):
        col1, col2, col3 = st.columns([2, 3, 1])

        with col1:
            st.markdown(f"**{item['name']}**")
            st.markdown(f"${item['price']:.2f}")

        with col2:
            # Create assign buttons for each person
            person_cols = st.columns(len(st.session_state.people))
            for p_idx, person in enumerate(st.session_state.people):
                with person_cols[p_idx]:
                    if st.button(f"→ {person}", key=f"assign_to_{person}_{idx}", use_container_width=True):
                        # Move item to person
                        moved_item = st.session_state.unassigned_items.pop(idx)
                        st.session_state.assigned_items[person].append(moved_item)
                        st.rerun()

        with col3:
            if st.button("🗑️", key=f"delete_unassigned_{idx}"):
                st.session_state.unassigned_items.pop(idx)
                st.rerun()

        st.markdown("---")
else:
    st.info("No unassigned items. Upload a receipt or add items manually below.")

# Manual item entry
with st.expander("➕ Add Item Manually"):
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        manual_name = st.text_input("Item name", key="manual_name")
    with col2:
        manual_price = st.number_input("Price", min_value=0.0, step=0.01, key="manual_price")
    with col3:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Add to Pool"):
            if manual_name and manual_price > 0:
                st.session_state.unassigned_items.append({"name": manual_name, "price": manual_price})
                st.rerun()

st.divider()

# People Management
col1, col2 = st.columns([3, 1])
with col1:
    st.markdown("### 👥 People")
with col2:
    if st.button("➕ Add Person"):
        new_person = f"Person {len(st.session_state.people) + 1}"
        st.session_state.people.append(new_person)
        st.session_state.assigned_items[new_person] = []
        st.rerun()

# Display people cards
cols = st.columns(min(3, len(st.session_state.people)))
for idx, person in enumerate(st.session_state.people):
    with cols[idx % 3]:
        st.markdown(f'<div class="person-card">', unsafe_allow_html=True)

        # Person name input
        new_name = st.text_input("Name", value=person, key=f"person_name_{idx}", label_visibility="collapsed")
        if new_name != person:
            old_items = st.session_state.assigned_items[person]
            st.session_state.people[idx] = new_name
            st.session_state.assigned_items[new_name] = old_items
            del st.session_state.assigned_items[person]
            st.rerun()

        # Show assigned items
        if st.session_state.assigned_items[new_name]:
            st.markdown("**Items:**")
            for item_idx, item in enumerate(st.session_state.assigned_items[new_name]):
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    st.markdown(f"• {item['name']}: ${item['price']:.2f}")
                with col_b:
                    if st.button("✕", key=f"remove_{idx}_{item_idx}"):
                        removed_item = st.session_state.assigned_items[new_name].pop(item_idx)
                        st.session_state.unassigned_items.append(removed_item)
                        st.rerun()
        else:
            st.markdown("*No items assigned*")

        # Subtotal
        subtotal = sum(item['price'] for item in st.session_state.assigned_items[new_name])
        st.markdown(f"**Subtotal: ${subtotal:.2f}**")

        # Remove person button
        if len(st.session_state.people) > 1:
            if st.button("🗑️ Remove", key=f"remove_person_{idx}"):
                # Return items to unassigned
                st.session_state.unassigned_items.extend(st.session_state.assigned_items[new_name])
                st.session_state.people.pop(idx)
                del st.session_state.assigned_items[new_name]
                st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)

        # Start new row every 3 people
        if (idx + 1) % 3 == 0 and idx + 1 < len(st.session_state.people):
            cols = st.columns(min(3, len(st.session_state.people) - idx - 1))

st.divider()

# Shared Items Section
st.markdown("### 🍽️ Shared Items (split evenly)")

col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    shared_name = st.text_input("Shared item name", key="shared_name")
with col2:
    shared_price = st.number_input("Price", min_value=0.0, step=0.01, key="shared_price")
with col3:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Add Shared Item"):
        if shared_name and shared_price > 0:
            st.session_state.shared_items.append({"name": shared_name, "price": shared_price})
            st.rerun()

if st.session_state.shared_items:
    cols = st.columns(3)
    for idx, item in enumerate(st.session_state.shared_items):
        with cols[idx % 3]:
            col_a, col_b = st.columns([4, 1])
            with col_a:
                st.markdown(f"• {item['name']}: ${item['price']:.2f}")
            with col_b:
                if st.button("✕", key=f"remove_shared_{idx}"):
                    st.session_state.shared_items.pop(idx)
                    st.rerun()

st.divider()

# Final Breakdown
st.markdown("## 💰 Final Breakdown")

shared_total = sum(item['price'] for item in st.session_state.shared_items)
shared_per_person = shared_total / len(st.session_state.people) if st.session_state.people else 0

final_cols = st.columns(min(4, len(st.session_state.people)))
for idx, person in enumerate(st.session_state.people):
    with final_cols[idx % 4]:
        st.markdown(f"### {person}")

        individual_subtotal = sum(item['price'] for item in st.session_state.assigned_items[person])
        subtotal_with_shared = individual_subtotal + shared_per_person

        st.markdown(f"Individual Items: **${individual_subtotal:.2f}**")
        st.markdown(f"Shared Portion: **${shared_per_person:.2f}**")
        st.markdown(f"Subtotal: **${subtotal_with_shared:.2f}**")

        # Tax
        tax_amount = subtotal_with_shared * (tax_rate / 100)
        st.markdown(f"Tax ({tax_rate}%): **${tax_amount:.2f}**")

        # Tip (based on subtotal only, NOT including tax)
        tip_amount = subtotal_with_shared * (tip_rate / 100)
        st.markdown(f"Tip ({tip_rate}%): **${tip_amount:.2f}**")

        # Final total
        final_total = subtotal_with_shared + tax_amount + tip_amount
        st.markdown(f'<div class="total-badge">Total: ${final_total:.2f}</div>', unsafe_allow_html=True)
