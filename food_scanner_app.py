import io
import re

import requests
import streamlit as st
from google import genai
from google.genai.types import HttpOptions, HttpRetryOptions
from PIL import Image

# ---------------------------------------------------------
# 1. SETUP: AI Client (cached to avoid recreation on rerun)
# ---------------------------------------------------------

@st.cache_resource
def get_client():
    return genai.Client(
        api_key=st.secrets["GEMINI_API_KEY"],
        http_options=HttpOptions(
            retry_options=HttpRetryOptions(
                attempts=4,
                initial_delay=2.0
            )
        )
    )

MODEL_ID = "gemini-2.5-flash"

st.set_page_config(page_title="Smart Food Scanner", page_icon="🍎", layout="centered")

# ---------------------------------------------------------
# 2. HELPERS: Image Conversion
# ---------------------------------------------------------

def pil_to_bytes(image: Image.Image) -> bytes:
    """Convert a PIL Image to JPEG bytes for the Gemini API."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG")
    return buf.getvalue()

# ---------------------------------------------------------
# 3. HELPERS: AI & Translation
# ---------------------------------------------------------

def get_barcode_from_ai(image: Image.Image) -> str | None:
    """Use Gemini to extract a barcode number from an image."""
    client = get_client()
    image_bytes = pil_to_bytes(image)
    prompt = "Read the barcode digits. Output ONLY the numbers, no spaces or text."
    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=[prompt, {"mime_type": "image/jpeg", "data": image_bytes}]
        )
        text = re.sub(r"\D", "", response.text.strip())
        if not text:
            st.warning("AI could not detect a barcode. Try a clearer photo.")
            return None
        # Pad UPC-A (12 digits) if AI returned 10 or 11 digits
        return text.zfill(12) if 10 <= len(text) <= 11 else text
    except Exception as e:
        st.error(f"AI barcode read error: {e}")
        return None


@st.cache_data(show_spinner=False)
def translate_text(text: str, language: str) -> str:
    """Translate text to the target language using Gemini (cached)."""
    if language == "English" or not text:
        return text
    client = get_client()
    try:
        prompt = f"Translate this food text to {language}. Output ONLY the translated text: {text}"
        response = client.models.generate_content(model=MODEL_ID, contents=[prompt])
        return response.text.strip()
    except Exception as e:
        st.warning(f"Translation failed, showing English: {e}")
        return text


def analyze_fresh_food(image: Image.Image, diet: str, language: str) -> None:
    """Use Gemini to identify and analyze a fresh food item."""
    client = get_client()
    image_bytes = pil_to_bytes(image)
    prompt = (
        f"Identify this food and translate all output to {language}. "
        f"Analyze if it fits a '{diet}' diet. "
        f"Structure your response with these sections:\n"
        f"1. Name\n"
        f"2. Verdict (✅ Approved or ❌ Not Approved)\n"
        f"3. Reasons\n"
        f"4. Estimated Macros per 100g (Calories, Protein, Fat, Carbs, Sugars)"
    )
    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=[prompt, {"mime_type": "image/jpeg", "data": image_bytes}]
        )
        st.write(response.text)
    except Exception as e:
        st.error(f"AI analysis failed: {e}")

# ---------------------------------------------------------
# 4. HELPERS: Data Fetching
# ---------------------------------------------------------

def safe_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def get_product_from_openfoodfacts(barcode: str) -> dict | None:
    """Fetch product data from Open Food Facts. Returns per-100g nutrients."""
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
    headers = {"User-Agent": "SmartFoodScanner - GraduateProject - v1.0"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        if data.get("status") in ["success", 1]:
            p = data.get("product", {})
            n = p.get("nutriments", {})
            return {
                "name": p.get("product_name", "Unknown Product"),
                "ingredients": p.get("ingredients_text", "Not listed"),
                "serving_qty": safe_float(p.get("serving_quantity")) or 100.0,
                "serving_text": p.get("serving_size", "100g"),
                "per_100g": True,  # OpenFoodFacts always returns per-100g
                "nuts": {
                    "calories": safe_float(n.get("energy-kcal_100g") or n.get("energy-kcal")),
                    "carbs":    safe_float(n.get("carbohydrates_100g") or n.get("carbohydrates")),
                    "sugars":   safe_float(n.get("sugars_100g") or n.get("sugars")),
                    "fat":      safe_float(n.get("fat_100g") or n.get("fat")),
                    "protein":  safe_float(n.get("proteins_100g") or n.get("proteins")),
                }
            }
    except requests.RequestException as e:
        st.warning(f"Open Food Facts lookup failed: {e}")
    except Exception as e:
        st.warning(f"Open Food Facts parse error: {e}")
    return None


def get_product_from_usda(barcode: str) -> dict | None:
    """
    Fetch product data from USDA FoodData Central.
    USDA branded-food nutrients are typically per-100g.
    """
    api_key = st.secrets["USDA_API_KEY"]
    url = f"https://api.nal.usda.gov/fdc/v1/foods/search?api_key={api_key}&query={barcode}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        if data.get("foods"):
            item = data["foods"][0]
            nutrients = item.get("foodNutrients", [])

            def find_nut(ids: list[int], name_fragment: str) -> float:
                """
                Match by nutrientId (int or string) or nutrientName substring.
                USDA uses both 'nutrientId' and 'nutrientNumber' (string) fields.
                """
                for x in nutrients:
                    nid_raw = x.get("nutrientId") or x.get("nutrientNumber")
                    try:
                        nid = int(nid_raw)
                    except (TypeError, ValueError):
                        nid = -1
                    if nid in ids or name_fragment.lower() in x.get("nutrientName", "").lower():
                        return safe_float(x.get("value"))
                return 0.0

            serving_qty = safe_float(item.get("servingSize")) or 100.0
            serving_unit = item.get("servingSizeUnit", "g")

            return {
                "name": item.get("description", "Unknown Product"),
                "ingredients": item.get("ingredients", "Not listed"),
                "serving_qty": serving_qty,
                "serving_text": f"{serving_qty} {serving_unit}",
                "per_100g": True,  # USDA branded foods report per 100g
                "nuts": {
                    "calories": find_nut([1008, 2047, 2048], "energy"),
                    "carbs":    find_nut([1005],             "carbohydrate"),
                    "sugars":   find_nut([2000],             "sugar"),
                    "fat":      find_nut([1004],             "total lipid"),
                    "protein":  find_nut([1003],             "protein"),
                }
            }
    except requests.RequestException as e:
        st.warning(f"USDA lookup failed: {e}")
    except Exception as e:
        st.warning(f"USDA parse error: {e}")
    return None

# ---------------------------------------------------------
# 5. HELPERS: Diet Analysis
# ---------------------------------------------------------

def analyze_product(product: dict, diet: str) -> tuple[bool, list[str]]:
    """
    Analyze a product against the chosen diet.
    Always uses per-100g values for consistent thresholds.
    """
    reasons, approved = [], True
    ingredients = (product.get("ingredients") or "").lower()
    nuts = product.get("nuts", {})

    carbs  = nuts.get("carbs",    0.0)
    sugars = nuts.get("sugars",   0.0)
    cals   = nuts.get("calories", 0.0)

    if diet == "Keto":
        if carbs > 10:
            approved = False
            reasons.append(f"High carbs ({carbs:.1f}g per 100g)")
        if sugars > 5:
            approved = False
            reasons.append(f"High sugar ({sugars:.1f}g per 100g)")

    elif diet == "Vegan":
        animal_products = [
            "milk", "whey", "casein", "butter", "cheese",
            "egg", "honey", "gelatin", "lard", "cream", "lactose"
        ]
        found = [w for w in animal_products if w in ingredients]
        if found:
            approved = False
            reasons.append(f"Contains non-vegan ingredient(s): {', '.join(found)}")

    elif diet == "Weight Loss":
        if cals > 250:
            approved = False
            reasons.append(f"High calorie density ({cals:.0f} kcal per 100g)")

    if approved:
        reasons.append(f"Fits your {diet} guidelines ✅")
    return approved, reasons

# ---------------------------------------------------------
# 6. MAIN UI
# ---------------------------------------------------------

st.title("🍎 Smart Food Scanner")

mode = st.radio("Choose scan type", ["Barcode (Packaged)", "Fresh Food Scanner"])
diet = st.selectbox("Choose your diet", ["Keto", "Vegan", "Weight Loss"])
target_language = st.selectbox(
    "Select Language",
    ["English", "Spanish", "Hindi", "Vietnamese", "Chinese", "Arabic", "French", "Russian", "Portuguese"]
)
camera_image = st.camera_input("Take a photo")

if camera_image:
    img = Image.open(camera_image)

    # Basic sanity check: warn on very small images
    w, h = img.size
    if w < 100 or h < 100:
        st.warning("⚠️ Image looks very small or blurry. For best results, hold the camera steady and closer.")

    # ── BARCODE MODE ──────────────────────────────────────────────────────────
    if mode == "Barcode (Packaged)":
        with st.spinner("Reading barcode with AI..."):
            barcode = get_barcode_from_ai(img)

        if barcode:
            st.caption(f"Detected barcode: `{barcode}`")

            # Build a list of variants to try (UPC-A 12-digit + EAN-13 13-digit)
            variations = [barcode]
            if len(barcode) == 12:
                variations.append("0" + barcode)   # EAN-13 padded
            elif len(barcode) == 13:
                variations.append(barcode[1:])      # Strip leading 0 for UPC-A

            product, source = None, ""
            with st.spinner("Searching databases..."):
                for b in variations:
                    product = get_product_from_usda(b)
                    if product:
                        source = "USDA FoodData Central"
                        break
                    product = get_product_from_openfoodfacts(b)
                    if product:
                        source = "Open Food Facts"
                        break

            if product:
                display_name = translate_text(product["name"], target_language)
                st.success(f"✅ Found in {source}!")
                st.subheader(display_name)

                # ── Diet verdict ──────────────────────────────────────────────
                ok, reasons = analyze_product(product, diet)
                verdict_icon = "✅" if ok else "❌"
                verdict_label = translate_text("Verdict", target_language)
                st.markdown(f"### {verdict_icon} {verdict_label}")

                all_reasons_text = "\n".join([f"- {r}" for r in reasons])
                st.write(translate_text(all_reasons_text, target_language))

                # ── Nutrition facts ───────────────────────────────────────────
                nuts = product["nuts"]
                serving_qty = product["serving_qty"]

                # Both sources are per-100g; scale to serving size
                multiplier = serving_qty / 100.0

                nf_label = translate_text("Nutrition Facts", target_language)
                st.markdown(f"### {nf_label}")

                m1, m2, m3, m4, m5 = st.columns(5)
                with m1: st.metric(translate_text("Calories", target_language),
                                   f"{round(nuts['calories'] * multiplier)} kcal")
                with m2: st.metric(translate_text("Protein",  target_language),
                                   f"{round(nuts['protein']  * multiplier, 1)}g")
                with m3: st.metric(translate_text("Fat",      target_language),
                                   f"{round(nuts['fat']      * multiplier, 1)}g")
                with m4: st.metric(translate_text("Carbs",    target_language),
                                   f"{round(nuts['carbs']    * multiplier, 1)}g")
                with m5: st.metric(translate_text("Sugars",   target_language),
                                   f"{round(nuts['sugars']   * multiplier, 1)}g")

                st.caption(
                    f"Values shown per serving: **{product['serving_text']}** "
                    f"(source data is per 100g)"
                )

                ingredients_label = translate_text("Show Detailed Ingredients", target_language)
                with st.expander(ingredients_label):
                    st.write(translate_text(product["ingredients"], target_language))

            else:
                st.error(
                    f"Product not found in any database (barcode tried: {', '.join(variations)}). "
                    "Try a clearer photo or check that the barcode is fully visible."
                )

    # ── FRESH FOOD MODE ───────────────────────────────────────────────────────
    else:
        with st.spinner("AI is analyzing your food..."):
            analyze_fresh_food(img, diet, target_language)


# ---------------------------------------------------------

# ---------------------------------------------------------