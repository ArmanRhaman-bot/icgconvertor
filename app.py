from flask import Flask, request, send_file, jsonify
from PIL import Image, ImageDraw, ImageFont
import requests
import io
import os
from functools import lru_cache

app = Flask(__name__)

BANNER_URL = os.environ.get("BANNER_URL", "https://iili.io/oALGKIs.md.jpg")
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
        
        # লোগোকে বড় করে রিসাইজ করা (High quality)
        logo = logo.resize((size, size), Image.LANCZOS)

        # গোলাকার মাস্ক (Circular Crop) — শুধু গোল বর্ডার দিতে
        mask = Image.new("L", (size, size), 0)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.ellipse((0, 0, size, size), fill=255)
        banner.paste(logo, (x, y), mask)
    except Exception as e:
        print(f"Logo load failed ({logo_url}): {e}")

def draw_coin_name(draw, text, x, y, font, fill=(0, 0, 0, 255)):
    draw.text((x, y), text.upper(), font=font, fill=fill)

def draw_price(draw, text, right_x, y, font, fill=(0, 0, 0, 255)):
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    x = right_x - text_w
    y_adj = y - bbox[1]
    draw.text((x, y_adj), text, font=font, fill=fill)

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
    # পজিশন (নতুন কার্ড অনুযায়ী)
    # =========================
    left_logo_x = int(670 * sx)
    left_text_x = int(750 * sx)
    right_price_x = int(1280 * sx)

    # লোগোর সাইজ বড় করা হলো (৮০px)
    logo_size = int(80 * sy)

    # উপরের সারি (From Currency)
    top_logo_y = int(265 * sy)
    top_text_y = int(280 * sy)

    # নিচের সারি (To Currency)
    bottom_logo_y = int(460 * sy)
    bottom_text_y = int(475 * sy)

    coin_font = get_font(int(48 * sy))
    price_font = get_font(int(46 * sy))
    text_color = (0, 0, 0, 255)

    # লোগো বসানো
    paste_coin_logo(img, get_coin_logo_url(from_currency), left_logo_x, top_logo_y, logo_size)
    paste_coin_logo(img, get_coin_logo_url(to_currency), left_logo_x, bottom_logo_y, logo_size)

    draw = ImageDraw.Draw(img)

    # কয়েনের নাম ও প্রাইস
    draw_coin_name(draw, from_currency, left_text_x, top_text_y, coin_font, text_color)
    draw_price(draw, from_amount, right_price_x, top_text_y, price_font, text_color)

    draw_coin_name(draw, to_currency, left_text_x, bottom_text_y, coin_font, text_color)
    draw_price(draw, to_amount, right_price_x, bottom_text_y, price_font, text_color)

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