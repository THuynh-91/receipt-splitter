import streamlit as st
from PIL import Image
import base64
import io
import json

# Try to import APIs (optional)
try:
    import anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False

try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

# Page config
st.set_page_config(page_title="Bill Splitter", layout="wide")

# Modern CSS
st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); }
    h1 { color: #667eea; font-weight: 700; }
    .person-zone {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 16px;
        padding: 20px;
        margin: 10px 0;
        color: white;
        min-height: 200px;
    }
    .prompt-box {
        background: #2d3748;
        color: #e2e8f0;
        padding: 15px;
        border-radius: 8px;
        font-family: monospace;
        margin: 10px 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'people' not in st.session_state:
    st.session_state.people = ['Person 1', 'Person 2', 'Person 3']
if 'assigned_items' not in st.session_state:
    st.session_state.assigned_items = {p: [] for p in st.session_state.people}
if 'unassigned_items' not in st.session_state:
    st.session_state.unassigned_items = []
if 'shared_items' not in st.session_state:
    st.session_state.shared_items = []

# Title
st.title("🧾 Bill Splitter")

# Mode selection
mode = st.radio("Choose how to read your receipt:",
                ["💰 FREE - Manual (paste from Claude.ai or ChatGPT)",
                 "🤖 Claude API (requires key, ~$0.01/receipt)",
                 "🤖 GPT-4 Vision API (requires key, ~$0.01/receipt)"],
                horizontal=False)

# Settings
col1, col2 = st.columns([1, 1])
with col1:
    tax_rate = st.number_input("Tax %", 0.0, 50.0, 8.5, 0.1)
with col2:
    tip_rate = st.number_input("Tip %", 0.0, 50.0, 15.0, 0.1)

st.divider()

# The prompt to use
PROMPT = """Extract ALL food/drink items from this receipt.

For each item, detect:
- The EXACT item name (remove quantity indicators from the name)
- The TOTAL price for that line
- The QUANTITY (look for "3 Burger", "Burger x2", "2x Fries", etc.)

CRITICAL: If you see "3 Masamune Burger $60", that means:
- name: "Masamune Burger" (remove the "3")
- price: 60.00 (total for all 3)
- quantity: 3

Return ONLY this JSON (no markdown, no extra text):
{
  "items": [
    {"name": "Burger", "price": 20.00, "quantity": 1},
    {"name": "Fries", "price": 30.00, "quantity": 3}
  ],
  "subtotal": 50.00
}

Rules:
- Remove "3 ", "x2", "2x" from item names
- Price is TOTAL for that line (not per-item)
- Skip tax, tip, total, subtotal lines
- If no quantity shown, use 1

Extract now:"""

# Upload
st.subheader("📸 Upload Receipt")
uploaded_file = st.file_uploader("Drop receipt here", type=['png', 'jpg', 'jpeg', 'webp'])

if uploaded_file:
    image = Image.open(uploaded_file)

    # MODE 1: Manual / Free
    if "FREE" in mode:
        col1, col2 = st.columns(2)

        with col1:
            st.image(image, use_container_width=True)
            if st.button("📋 Copy Prompt", use_container_width=True):
                st.code(PROMPT, language="text")

        with col2:
            st.markdown("### How to use (100% FREE):")
            st.markdown("1. **Go to [Claude.ai](https://claude.ai) or [ChatGPT](https://chat.openai.com)** (both are free)")
            st.markdown("2. **Upload your receipt image** (click the image below to download it)")
            st.markdown("3. **Copy this prompt** and paste it:")
            st.code(PROMPT, language="text")
            st.markdown("4. **Copy the JSON response** Claude/ChatGPT gives you")
            st.markdown("5. **Paste it below:**")

            json_input = st.text_area("Paste JSON here", height=200, placeholder='{"items": [...], "subtotal": 0}')

            if st.button("✅ Load Items", type="primary"):
                try:
                    data = json.loads(json_input)
                    raw_items = data.get("items", [])

                    # Split by quantity
                    for item in raw_items:
                        name = item.get("name", "Item")
                        price = item.get("price", 0)
                        qty = item.get("quantity", 1)

                        if qty > 1 and price > 0:
                            per_item = round(price / qty, 2)
                            for _ in range(qty):
                                st.session_state.unassigned_items.append({"name": name, "price": per_item})
                        else:
                            st.session_state.unassigned_items.append({"name": name, "price": price})

                    st.success(f"✅ Loaded {len(st.session_state.unassigned_items)} items!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")

    # MODE 2: Claude API
    elif "Claude API" in mode:
        if not HAS_ANTHROPIC:
            st.error("Install: `pip install anthropic`")
        else:
            api_key = st.text_input("Claude API Key", type="password",
                                   value=st.session_state.get('claude_key', ''),
                                   help="Get from console.anthropic.com")

            col1, col2 = st.columns(2)

            with col1:
                st.image(image, use_container_width=True)

            with col2:
                if api_key and st.button("🤖 Read with Claude", type="primary", use_container_width=True):
                    st.session_state.claude_key = api_key
                    with st.spinner("Reading..."):
                        try:
                            buffered = io.BytesIO()
                            image.save(buffered, format="PNG")
                            img_str = base64.b64encode(buffered.getvalue()).decode()

                            client = anthropic.Anthropic(api_key=api_key)
                            message = client.messages.create(
                                model="claude-3-5-sonnet-20241022",
                                max_tokens=2048,
                                messages=[{
                                    "role": "user",
                                    "content": [
                                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_str}},
                                        {"type": "text", "text": PROMPT}
                                    ]
                                }]
                            )

                            response_text = message.content[0].text.strip()
                            if "```" in response_text:
                                response_text = response_text.split("```")[1].replace("json", "").strip()
                            start = response_text.find("{")
                            end = response_text.rfind("}") + 1
                            if start != -1 and end > start:
                                response_text = response_text[start:end]

                            data = json.loads(response_text)
                            raw_items = data.get("items", [])

                            for item in raw_items:
                                name = item.get("name", "Item")
                                price = item.get("price", 0)
                                qty = item.get("quantity", 1)

                                if qty > 1 and price > 0:
                                    per_item = round(price / qty, 2)
                                    for _ in range(qty):
                                        st.session_state.unassigned_items.append({"name": name, "price": per_item})
                                else:
                                    st.session_state.unassigned_items.append({"name": name, "price": price})

                            st.success(f"✅ Found {len(st.session_state.unassigned_items)} items!")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Error: {e}")

    # MODE 3: GPT-4 Vision
    elif "GPT-4" in mode:
        if not HAS_OPENAI:
            st.error("Install: `pip install openai`")
        else:
            api_key = st.text_input("OpenAI API Key", type="password",
                                   value=st.session_state.get('openai_key', ''),
                                   help="Get from platform.openai.com")

            col1, col2 = st.columns(2)

            with col1:
                st.image(image, use_container_width=True)

            with col2:
                if api_key and st.button("🤖 Read with GPT-4", type="primary", use_container_width=True):
                    st.session_state.openai_key = api_key
                    with st.spinner("Reading..."):
                        try:
                            buffered = io.BytesIO()
                            image.save(buffered, format="PNG")
                            img_str = base64.b64encode(buffered.getvalue()).decode()

                            client = openai.OpenAI(api_key=api_key)
                            response = client.chat.completions.create(
                                model="gpt-4-vision-preview",
                                messages=[{
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": PROMPT},
                                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_str}"}}
                                    ]
                                }],
                                max_tokens=2048
                            )

                            response_text = response.choices[0].message.content.strip()
                            if "```" in response_text:
                                response_text = response_text.split("```")[1].replace("json", "").strip()
                            start = response_text.find("{")
                            end = response_text.rfind("}") + 1
                            if start != -1 and end > start:
                                response_text = response_text[start:end]

                            data = json.loads(response_text)
                            raw_items = data.get("items", [])

                            for item in raw_items:
                                name = item.get("name", "Item")
                                price = item.get("price", 0)
                                qty = item.get("quantity", 1)

                                if qty > 1 and price > 0:
                                    per_item = round(price / qty, 2)
                                    for _ in range(qty):
                                        st.session_state.unassigned_items.append({"name": name, "price": per_item})
                                else:
                                    st.session_state.unassigned_items.append({"name": name, "price": price})

                            st.success(f"✅ Found {len(st.session_state.unassigned_items)} items!")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Error: {e}")

st.divider()

# Unassigned items
st.subheader("🎯 Unassigned Items")

if st.session_state.unassigned_items:
    for idx, item in enumerate(st.session_state.unassigned_items):
        cols = st.columns([2] + [1] * len(st.session_state.people) + [0.5])

        with cols[0]:
            st.markdown(f"**{item['name']}** - ${item['price']:.2f}")

        for p_idx, person in enumerate(st.session_state.people):
            with cols[p_idx + 1]:
                if st.button(f"→ {person}", key=f"assign_{idx}_{p_idx}", use_container_width=True):
                    moved = st.session_state.unassigned_items.pop(idx)
                    st.session_state.assigned_items[person].append(moved)
                    st.rerun()

        with cols[-1]:
            if st.button("🗑️", key=f"del_unassigned_{idx}"):
                st.session_state.unassigned_items.pop(idx)
                st.rerun()
else:
    st.info("No unassigned items")

# Manual add
with st.expander("➕ Add Item Manually"):
    c1, c2, c3 = st.columns([3, 1, 1])
    with c1:
        manual_name = st.text_input("Name", key="mn")
    with c2:
        manual_price = st.number_input("Price", 0.0, step=0.01, key="mp")
    with c3:
        st.write("")
        st.write("")
        if st.button("Add"):
            if manual_name and manual_price > 0:
                st.session_state.unassigned_items.append({"name": manual_name, "price": manual_price})
                st.rerun()

st.divider()

# People
col1, col2 = st.columns([3, 1])
with col1:
    st.subheader("👥 People & Their Items")
with col2:
    if st.button("➕ Add Person"):
        new = f"Person {len(st.session_state.people) + 1}"
        st.session_state.people.append(new)
        st.session_state.assigned_items[new] = []
        st.rerun()

cols = st.columns(len(st.session_state.people))
for idx, person in enumerate(st.session_state.people):
    with cols[idx]:
        st.markdown(f'<div class="person-zone">', unsafe_allow_html=True)

        # Name
        new_name = st.text_input("", value=person, key=f"name_{idx}", label_visibility="collapsed")
        if new_name != person:
            st.session_state.assigned_items[new_name] = st.session_state.assigned_items.pop(person)
            st.session_state.people[idx] = new_name
            st.rerun()

        # Items
        if st.session_state.assigned_items[new_name]:
            for i_idx, item in enumerate(st.session_state.assigned_items[new_name]):
                col_a, col_b = st.columns([4, 1])
                with col_a:
                    st.write(f"• {item['name']}: ${item['price']:.2f}")
                with col_b:
                    if st.button("✕", key=f"rm_{idx}_{i_idx}"):
                        removed = st.session_state.assigned_items[new_name].pop(i_idx)
                        st.session_state.unassigned_items.append(removed)
                        st.rerun()
        else:
            st.write("*No items*")

        # Subtotal
        subtotal = sum(i['price'] for i in st.session_state.assigned_items[new_name])
        st.markdown(f"**Subtotal: ${subtotal:.2f}**")

        # Remove person
        if len(st.session_state.people) > 1:
            if st.button("Remove Person", key=f"rmp_{idx}"):
                st.session_state.unassigned_items.extend(st.session_state.assigned_items[new_name])
                del st.session_state.assigned_items[new_name]
                st.session_state.people.pop(idx)
                st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)

st.divider()

# Shared items
st.subheader("🍽️ Shared Items (split evenly)")
c1, c2, c3 = st.columns([3, 1, 1])
with c1:
    sh_name = st.text_input("Shared item", key="shn")
with c2:
    sh_price = st.number_input("Price", 0.0, step=0.01, key="shp")
with c3:
    st.write("")
    st.write("")
    if st.button("Add Shared"):
        if sh_name and sh_price > 0:
            st.session_state.shared_items.append({"name": sh_name, "price": sh_price})
            st.rerun()

if st.session_state.shared_items:
    for idx, item in enumerate(st.session_state.shared_items):
        col_a, col_b = st.columns([5, 1])
        with col_a:
            st.write(f"• {item['name']}: ${item['price']:.2f}")
        with col_b:
            if st.button("✕", key=f"rmsh_{idx}"):
                st.session_state.shared_items.pop(idx)
                st.rerun()

st.divider()

# Final breakdown
st.subheader("💰 Final Breakdown")

shared_total = sum(i['price'] for i in st.session_state.shared_items)
shared_per_person = shared_total / len(st.session_state.people) if st.session_state.people else 0

cols = st.columns(len(st.session_state.people))
for idx, person in enumerate(st.session_state.people):
    with cols[idx]:
        st.markdown(f"### {person}")

        individual = sum(i['price'] for i in st.session_state.assigned_items[person])
        subtotal = individual + shared_per_person

        st.write(f"Individual: ${individual:.2f}")
        st.write(f"Shared: ${shared_per_person:.2f}")
        st.write(f"Subtotal: ${subtotal:.2f}")

        tax = subtotal * (tax_rate / 100)
        st.write(f"Tax ({tax_rate}%): ${tax:.2f}")

        tip = subtotal * (tip_rate / 100)
        st.write(f"Tip ({tip_rate}%): ${tip:.2f}")

        total = subtotal + tax + tip
        st.markdown(f"### **Total: ${total:.2f}**")
