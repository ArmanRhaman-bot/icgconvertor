from flask import Flask, request, send_file, jsonify
from PIL import Image, ImageDraw, ImageFont
import requests
import io
import os
from functools import lru_cache

app = Flask(__name__)

BANNER_URL = os.environ.get("BANNER_URL", "https://iili.io/oAZqH57.jpg")
REF_WIDTH = 1364
REF_HEIGHT = 768

FONT_BOLD_URL = "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf"
LOCAL_FONT_PATH = "Poppins-Bold.ttf"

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
    resp = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    return resp.content

def get_coin_logo_url(currency):
    return os.environ.get(currency.upper(), None)

def paste_coin_logo(banner, logo_url, x, y, size):
    if not logo_url:
        return
    try:
        raw = fetch_image_bytes(logo_url)
        logo = Image.open(io.BytesIO(raw)).convert("RGBA")
        logo = logo.resize((size, size), Image.LANCZOS)

        mask = Image.new("L", (size, size), 0)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.ellipse((0, 0, size, size), fill=255)
        banner.paste(logo, (x, y), mask)
    except Exception as e:
        print(f"Logo load failed ({logo_url}): {e}")

def draw_vertically_centered_text(draw, text, x, center_y, font, fill=(0, 0, 0, 255)):
    """টেক্সটকে নির্দিষ্ট Y পয়েন্টের ঠিক মাঝ বরাবর বসানোর ফাংশন"""
    bbox = draw.textbbox((0, 0), text, font=font)
    text_h = bbox[3] - bbox[1]
    # বক্সের উচ্চতা বাদ দিয়ে সেন্টার এলাইনমেন্ট
    y = center_y - (text_h / 2) - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)

def draw_right_aligned_centered_text(draw, text, right_x, center_y, font, fill=(0, 0, 0, 255)):
    """প্রাইসকে ডান দিকে এবং লোগোর মাঝ বরাবর বসানোর ফাংশন"""
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = right_x - text_w
    y = center_y - (text_h / 2) - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)

@app.route("/", methods=["GET"])
def home():
    coins = [k for k in os.environ.keys() if k not in ("BANNER_URL", "PORT", "PYTHON_VERSION")]
    return jsonify({"status": "ok", "available_coins": coins})

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200

@app.route("/converter/image", methods=["GET"])
def converter_image():
    from_amount = request.args.get("from_amount", "0.1")
    from_currency = request.args.get("from_currency", "BNB").upper()
    to_amount = request.args.get("to_amount", "44.488")
    to_currency = request.args.get("to_currency", "USDT").upper()

    try:
        raw_banner = fetch_image_bytes(BANNER_URL)
        img = Image.open(io.BytesIO(raw_banner)).convert("RGBA")
    except Exception as e:
        return jsonify({"error": f"Failed to load banner: {str(e)}"}), 500

    width, height = img.size
    sx = width / REF_WIDTH
    sy = height / REF_HEIGHT

    # =========================
    # পজিশন কনফিগারেশন (ফিক্সড)
    # =========================
    
    # লোগোর বাম দিকের X এবং সাইজ
    logo_x = int(670 * sx)
    logo_size = int(80 * sy)

    # টেক্সট লোগো থেকে কতটুকু ডানে থাকবে (গ্যাপ)
    text_x = int(783 * sx)  # আগে 750 ছিল, এখন 785 করা হলো যাতে সুন্দর গ্যাপ হয়

    # প্রাইসের ডান দিকের X সীমানা
    right_price_x = int(1280 * sx)

    # উপরের সারি (From Currency) এর মাঝ বরাবর Y-Coordinate
    top_center_y = int(265 * sy) + (logo_size // 2)

    # নিচের সারি (To Currency) এর মাঝ বরাবর Y-Coordinate
    bottom_center_y = int(460 * sy) + (logo_size // 2)

    coin_font = get_font(int(48 * sy))
    price_font = get_font(int(46 * sy))
    text_color = (0, 0, 0, 255)

    # ১. লোগো বসানো
    paste_coin_logo(img, get_coin_logo_url(from_currency), logo_x, int(265 * sy), logo_size)
    paste_coin_logo(img, get_coin_logo_url(to_currency), logo_x, int(460 * sy), logo_size)

    draw = ImageDraw.Draw(img)

    # ২. কয়েনের নাম বসানো (লোগোর ঠিক মাঝ বরাবর)
    draw_vertically_centered_text(draw, from_currency, text_x, top_center_y, coin_font, text_color)
    draw_vertically_centered_text(draw, to_currency, text_x, bottom_center_y, coin_font, text_color)

    # ৩. প্রাইস বসানো (ডান দিকে এবং মাঝ বরাবর)
    draw_right_aligned_centered_text(draw, from_amount, right_price_x, top_center_y, price_font, text_color)
    draw_right_aligned_centered_text(draw, to_amount, right_price_x, bottom_center_y, price_font, text_color)

    output = io.BytesIO()
    img.convert("RGB").save(output, format="JPEG", quality=95)
    output.seek(0)
    return send_file(output, mimetype="image/jpeg")

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Route not found"}), 404

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)