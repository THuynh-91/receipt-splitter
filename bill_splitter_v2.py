import streamlit as st
from PIL import Image
import base64
import io
import json

from receipt_utils import parse_receipt_json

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
    /* Keep text inside the gradient person-zone legible (white on purple). */
    .person-zone, .person-zone p, .person-zone label, .person-zone span,
    .person-zone strong, .person-zone em { color: #ffffff !important; }
    /* Inputs inside the person-zone: dark text on light field so they stay readable. */
    .person-zone input { color: #1a202c !important; background: #ffffff !important; }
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


def default_people():
    return ['Person 1', 'Person 2', 'Person 3']


# Initialize session state
if 'people' not in st.session_state:
    st.session_state.people = default_people()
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

# Clear note on what works for free vs. what needs an API key
st.caption(
    "💡 **FREE mode** works with **no API key and no extra packages** — you paste JSON "
    "from Claude.ai or ChatGPT. The two **API modes** need an API key (and the "
    "`anthropic` or `openai` package installed) and send the image to the model for you."
)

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


def load_image(uploaded):
    """Open an uploaded image; returns a PIL image or None on failure."""
    try:
        image = Image.open(uploaded)
        image.load()
        return image
    except Exception as e:
        st.error(f"Could not read that image file: {e}")
        st.info("Please upload a valid PNG, JPG, JPEG, or WEBP image.")
        return None


# ---------------------------------------------------------------------------
# MODE 1: FREE manual-paste — works with NO image upload required.
# ---------------------------------------------------------------------------
if "FREE" in mode:
    st.subheader("💰 FREE Mode — Paste JSON (no API key needed)")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 📸 Optional: preview your receipt here")
        st.caption("Uploading here is just a local preview — you do NOT need to "
                   "upload it to this app for FREE mode to work.")
        uploaded_file = st.file_uploader(
            "Drop receipt here (optional)", type=['png', 'jpg', 'jpeg', 'webp'],
            key="free_uploader"
        )
        if uploaded_file:
            image = load_image(uploaded_file)
            if image is not None:
                st.image(image, use_container_width=True)
        if st.button("📋 Show Prompt to Copy", use_container_width=True):
            st.code(PROMPT, language="text")

    with col2:
        st.markdown("### How to use (100% FREE):")
        st.markdown("1. **Go to [Claude.ai](https://claude.ai) or [ChatGPT](https://chat.openai.com)** (both are free)")
        st.markdown("2. **Upload your receipt image there** (not here)")
        st.markdown("3. **Copy this prompt** and paste it:")
        st.code(PROMPT, language="text")
        st.markdown("4. **Copy the JSON response** Claude/ChatGPT gives you")
        st.markdown("5. **Paste it below:**")

        json_input = st.text_area("Paste JSON here", height=200,
                                  placeholder='{"items": [...], "subtotal": 0}')

        if st.button("✅ Load Items", type="primary"):
            if not json_input or not json_input.strip():
                st.warning("Please paste the JSON response first.")
            else:
                try:
                    items, _ = parse_receipt_json(json_input)
                    if not items:
                        st.warning("No items found in that JSON.")
                    else:
                        st.session_state.unassigned_items.extend(items)
                        st.success(f"✅ Loaded {len(items)} items!")
                        st.rerun()
                except ValueError as e:
                    st.error(f"Could not read that JSON: {e}")

# ---------------------------------------------------------------------------
# MODE 2: Claude API — image upload required (it gets sent to the model).
# ---------------------------------------------------------------------------
elif "Claude API" in mode:
    st.subheader("🤖 Claude API Mode")
    if not HAS_ANTHROPIC:
        st.warning("The `anthropic` package is not installed. Install it with "
                   "`pip install anthropic` to use this mode.")
        st.info("👉 No worries — switch to **FREE** mode above to use the app right now "
                "with no packages or API key.")
    else:
        api_key = st.text_input("Claude API Key", type="password",
                               value=st.session_state.get('claude_key', ''),
                               help="Get from console.anthropic.com")

        st.markdown("#### 📸 Upload Receipt (required for this mode)")
        uploaded_file = st.file_uploader(
            "Drop receipt here", type=['png', 'jpg', 'jpeg', 'webp'],
            key="claude_uploader"
        )

        if not uploaded_file:
            st.info("Upload a receipt image to send to Claude.")
        else:
            image = load_image(uploaded_file)
            if image is not None:
                col1, col2 = st.columns(2)
                with col1:
                    st.image(image, use_container_width=True)
                with col2:
                    if not api_key:
                        st.info("Enter your Claude API key above to enable reading.")
                    elif st.button("🤖 Read with Claude", type="primary", use_container_width=True):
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

                                response_text = message.content[0].text
                                items, _ = parse_receipt_json(response_text)
                                if not items:
                                    st.warning("No items found on the receipt.")
                                else:
                                    st.session_state.unassigned_items.extend(items)
                                    st.success(f"✅ Found {len(items)} items!")
                                    st.rerun()

                            except ValueError as e:
                                st.error(f"Could not parse the receipt: {e}")
                            except Exception as e:
                                st.error(f"Error reading receipt: {e}")

# ---------------------------------------------------------------------------
# MODE 3: GPT-4 Vision — image upload required (it gets sent to the model).
# ---------------------------------------------------------------------------
elif "GPT-4" in mode:
    st.subheader("🤖 GPT-4 Vision Mode")
    if not HAS_OPENAI:
        st.warning("The `openai` package is not installed. Install it with "
                   "`pip install openai` to use this mode.")
        st.info("👉 No worries — switch to **FREE** mode above to use the app right now "
                "with no packages or API key.")
    else:
        api_key = st.text_input("OpenAI API Key", type="password",
                               value=st.session_state.get('openai_key', ''),
                               help="Get from platform.openai.com")

        st.markdown("#### 📸 Upload Receipt (required for this mode)")
        uploaded_file = st.file_uploader(
            "Drop receipt here", type=['png', 'jpg', 'jpeg', 'webp'],
            key="gpt_uploader"
        )

        if not uploaded_file:
            st.info("Upload a receipt image to send to GPT-4 Vision.")
        else:
            image = load_image(uploaded_file)
            if image is not None:
                col1, col2 = st.columns(2)
                with col1:
                    st.image(image, use_container_width=True)
                with col2:
                    if not api_key:
                        st.info("Enter your OpenAI API key above to enable reading.")
                    elif st.button("🤖 Read with GPT-4", type="primary", use_container_width=True):
                        st.session_state.openai_key = api_key
                        with st.spinner("Reading..."):
                            try:
                                buffered = io.BytesIO()
                                image.save(buffered, format="PNG")
                                img_str = base64.b64encode(buffered.getvalue()).decode()

                                client = openai.OpenAI(api_key=api_key)
                                response = client.chat.completions.create(
                                    model="gpt-4o",
                                    messages=[{
                                        "role": "user",
                                        "content": [
                                            {"type": "text", "text": PROMPT},
                                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_str}"}}
                                        ]
                                    }],
                                    max_tokens=2048
                                )

                                response_text = response.choices[0].message.content
                                items, _ = parse_receipt_json(response_text)
                                if not items:
                                    st.warning("No items found on the receipt.")
                                else:
                                    st.session_state.unassigned_items.extend(items)
                                    st.success(f"✅ Found {len(items)} items!")
                                    st.rerun()

                            except ValueError as e:
                                st.error(f"Could not parse the receipt: {e}")
                            except Exception as e:
                                st.error(f"Error reading receipt: {e}")

st.divider()

# Clear All / Reset
reset_col1, reset_col2 = st.columns([3, 1])
with reset_col1:
    st.caption("Reset everything back to a clean slate (3 default people, no items).")
with reset_col2:
    if st.button("🧹 Clear All / Reset", use_container_width=True):
        st.session_state.people = default_people()
        st.session_state.assigned_items = {p: [] for p in st.session_state.people}
        st.session_state.unassigned_items = []
        st.session_state.shared_items = []
        st.success("Reset complete!")
        st.rerun()

st.divider()

# Unassigned items
st.subheader("🎯 Unassigned Items")
st.caption("Items waiting to be assigned to a person. Use the buttons to send each to someone.")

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
    st.info("No unassigned items yet — load a receipt above or add an item manually below.")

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
            if not manual_name or not manual_name.strip():
                st.warning("Please enter an item name.")
            elif manual_price < 0:
                st.warning("Price must be 0 or greater.")
            else:
                st.session_state.unassigned_items.append(
                    {"name": manual_name.strip(), "price": manual_price})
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

if st.session_state.people:
    cols = st.columns(len(st.session_state.people))
    for idx, person in enumerate(st.session_state.people):
        with cols[idx]:
            st.markdown(f'<div class="person-zone">', unsafe_allow_html=True)

            # Name
            new_name = st.text_input("Person name", value=person, key=f"name_{idx}",
                                     label_visibility="collapsed")
            if new_name != person:
                if not new_name or not new_name.strip():
                    st.warning("Name cannot be empty.")
                    new_name = person
                elif new_name in st.session_state.people:
                    st.warning("That name is already taken.")
                    new_name = person
                else:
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
else:
    st.info("No people yet — add a person to start assigning items.")

st.divider()

# Shared items
st.subheader("🍽️ Shared Items (split evenly)")
st.caption("These are split evenly across everyone in the People list.")
c1, c2, c3 = st.columns([3, 1, 1])
with c1:
    sh_name = st.text_input("Shared item", key="shn")
with c2:
    sh_price = st.number_input("Price", 0.0, step=0.01, key="shp")
with c3:
    st.write("")
    st.write("")
    if st.button("Add Shared"):
        if not sh_name or not sh_name.strip():
            st.warning("Please enter a shared item name.")
        elif sh_price < 0:
            st.warning("Price must be 0 or greater.")
        else:
            st.session_state.shared_items.append(
                {"name": sh_name.strip(), "price": sh_price})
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
else:
    st.info("No shared items.")

st.divider()

# Final breakdown
st.subheader("💰 Final Breakdown")

if not st.session_state.people:
    st.info("Add at least one person to see the breakdown.")
else:
    shared_total = sum(i['price'] for i in st.session_state.shared_items)
    # Guard division: people is non-empty here, but stay defensive.
    num_people = len(st.session_state.people)
    shared_per_person = shared_total / num_people if num_people else 0

    grand_total = 0.0
    cols = st.columns(num_people)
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
            grand_total += total
            st.markdown(f"### **Total: ${total:.2f}**")

    st.divider()
    st.markdown(f"## 🧮 Grand Total (everyone): ${grand_total:.2f}")
    st.caption("Sanity-check this against your receipt total (subtotals + tax + tip).")
