from flask import Flask, request, send_file, jsonify
from PIL import Image, ImageDraw, ImageFont
import requests
import io
import os
from functools import lru_cache

app = Flask(__name__)

# =========================
# কনফিগারেশন (.env থেকে)
# =========================
BANNER_URL = os.environ.get("BANNER_URL", "https://iili.io/oAZqH57.md.jpg")

# রেফারেন্স সাইজ (আপনার ব্যানার 1364x768)
REF_WIDTH = 1364
REF_HEIGHT = 768

# ফন্ট সেটআপ
FONT_BOLD_URL = "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf"
LOCAL_FONT_PATH = "Poppins-Bold.ttf"

# =========================
# হেল্পার ফাংশন
# =========================
def ensure_font():
    if not os.path.exists(LOCAL_FONT_PATH):
        try:
            r = requests.get(FONT_BOLD_URL, timeout=15)
            if r.status_code == 200:
                with open(LOCAL_FONT_PATH, "wb") as f:
                    f.write(r.content)
        except Exception:
            pass

def get_font(size):
    ensure_font()
    if os.path.exists(LOCAL_FONT_PATH):
        try:
            return ImageFont.truetype(LOCAL_FONT_PATH, size)
        except Exception:
            pass
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

@lru_cache(maxsize=128)
def fetch_image_bytes(url):
    """ইমেজ ডাউনলোড ও ক্যাশ করা"""
    resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    return resp.content

def get_coin_logo_url(currency):
    """ENV থেকে কয়েনের লোগো লিংক খোঁজা"""
    return os.environ.get(currency.upper(), None)

def paste_coin_logo(banner, logo_url, x, y, size):
    """লোগো রেসাইজ করে নির্দিষ্ট পজিশনে বসানো"""
    if not logo_url:
        return
    try:
        raw = fetch_image_bytes(logo_url)
        logo = Image.open(io.BytesIO(raw)).convert("RGBA")
        logo = logo.resize((size, size), Image.LANCZOS)

        # গোলাকার (Circular) মাস্ক তৈরি (যদি লোগো চারকোনা হয়)
        mask = Image.new("L", (size, size), 0)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.ellipse((0, 0, size, size), fill=255)
        banner.paste(logo, (x, y), mask)
    except Exception as e:
        print(f"Logo load failed ({logo_url}): {e}")

def draw_coin_name(draw, text, x, y, font, fill=(0, 0, 0, 255)):
    """কয়েনের নাম বাম দিকে বসানো"""
    draw.text((x, y), text.upper(), font=font, fill=fill)

def draw_price(draw, text, right_x, y, font, fill=(0, 0, 0, 255)):
    """প্রাইস ডান দিকে রাইট-অ্যালাইন করে বসানো"""
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = right_x - text_w
    y_adj = y - bbox[1]
    draw.text((x, y_adj), text, font=font, fill=fill)

# =========================
# রাউট ১: হোম
# =========================
@app.route("/", methods=["GET"])
def home():
    coins = [k for k in os.environ.keys() if k not in ("BANNER_URL", "PORT", "PYTHON_VERSION")]
    return jsonify({
        "status": "ok",
        "service": "mrXwalletbot Instant Crypto Price Converter",
        "available_coins": coins,
        "example": "/converter/image?from_amount=0.1&from_currency=CGATE&to_amount=0.026&to_currency=USDT"
    })

# =========================
# রাউট ২: হেলথ চেক
# =========================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200

# =========================
# রাউট ৩: ডাইনামিক ব্যানার জেনারেটর
# =========================
@app.route("/converter/image", methods=["GET"])
def converter_image():
    from_amount = request.args.get("from_amount", "0.1")
    from_currency = request.args.get("from_currency", "BNB").upper()
    to_amount = request.args.get("to_amount", "44.488")
    to_currency = request.args.get("to_currency", "USDT").upper()

    # ব্যানার লোড
    try:
        raw_banner = fetch_image_bytes(BANNER_URL)
        img = Image.open(io.BytesIO(raw_banner)).convert("RGBA")
    except Exception as e:
        return jsonify({"error": f"Failed to load banner: {str(e)}"}), 500

    width, height = img.size
    sx = width / REF_WIDTH
    sy = height / REF_HEIGHT

    # =========================
    # পজিশন কনফিগারেশন (1364x768 অনুযায়ী)
    # নতুন ফাঁকা ব্যানার অনুযায়ী ক্যালিব্রেট করা
    # =========================
    
    # কার্ডের ভেতরের বাম দিকের এক্স (লোগো + কয়েন নাম)
    left_x = int(660 * sx)
    
    # ডান দিকের এক্স (প্রাইস)
    right_x = int(1270 * sx)

    # লোগোর সাইজ
    logo_size = int(68 * sy)

    # উপরের সারি (From Currency) Y-Coordinates
    top_logo_x = left_x
    top_logo_y = int(280 * sy)
    top_text_x = int(745 * sx)
    top_text_y = int(295 * sy)
    top_price_y = int(295 * sy)

    # নিচের সারি (To Currency) Y-Coordinates
    bottom_logo_x = left_x
    bottom_logo_y = int(470 * sy)
    bottom_text_x = int(745 * sx)
    bottom_text_y = int(485 * sy)
    bottom_price_y = int(485 * sy)

    # ফন্ট সাইজ
    coin_font_size = int(48 * sy)
    price_font_size = int(46 * sy)
    coin_font = get_font(coin_font_size)
    price_font = get_font(price_font_size)
    
    text_color = (0, 0, 0, 255)  # কালো বোল্ড টেক্সট

    # লোগো বসানো
    from_logo_url = get_coin_logo_url(from_currency)
    to_logo_url = get_coin_logo_url(to_currency)
    
    paste_coin_logo(img, from_logo_url, top_logo_x, top_logo_y, logo_size)
    paste_coin_logo(img, to_logo_url, bottom_logo_x, bottom_logo_y, logo_size)

    draw = ImageDraw.Draw(img)

    # কয়েনের নাম ও প্রাইস বসানো
    draw_coin_name(draw, from_currency, top_text_x, top_text_y, coin_font, text_color)
    draw_price(draw, from_amount, right_x, top_price_y, price_font, text_color)

    draw_coin_name(draw, to_currency, bottom_text_x, bottom_text_y, coin_font, text_color)
    draw_price(draw, to_amount, right_x, bottom_price_y, price_font, text_color)

    # ছবি রিটার্ন
    output = io.BytesIO()
    img.convert("RGB").save(output, format="JPEG", quality=92)
    output.seek(0)

    return send_file(output, mimetype="image/jpeg")

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Route not found"}), 404

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)