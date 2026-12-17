from flask import Flask, request, send_file, jsonify
from PIL import Image, ImageDraw, ImageFont
import requests
import io
import os

app = Flask(__name__)

# =========================
# কনফিগারেশন
# =========================
BANNER_URL = "https://iili.io/oALGKIs.md.jpg"

# ফন্ট (Render-এ অটো ডাউনলোড হবে)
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

def draw_centered_text(draw, box, text, font, fill):
    x1, y1, x2, y2 = box
    max_width = (x2 - x1) - 20

    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # টেক্সট বড় হলে অটো ফন্ট ছোট করা
    while text_w > max_width and font.size > 12:
        font = get_font(font.size - 2)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

    x = x1 + (x2 - x1 - text_w) / 2
    y = y1 + (y2 - y1 - text_h) / 2 - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)

# =========================
# রাউট ১: হোম
# =========================
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "ok",
        "service": "MrxWalletBot Instant Crypto Price Converter",
        "example": "/converter/image?from_amount=0.5&from_currency=BNB&to_amount=222.8025&to_currency=USDT"
    })

# =========================
# রাউট ২: হেলথ চেক (Render)
# =========================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200

# =========================
# রাউট ৩: ডাইনামিক ব্যানার জেনারেটর
# =========================
@app.route("/converter/image", methods=["GET"])
def converter_image():
    from_amount = request.args.get("from_amount", "0.5")
    from_currency = request.args.get("from_currency", "BNB").upper()
    to_amount = request.args.get("to_amount", "222.8025")
    to_currency = request.args.get("to_currency", "USDT").upper()

    try:
        resp = requests.get(BANNER_URL, timeout=15)
        resp.raise_for_status()
        img = Image.open(io.BytesIO(resp.content)).convert("RGBA")
    except Exception as e:
        return jsonify({"error": f"Failed to load banner: {str(e)}"}), 500

    # মূল ব্যানার 1364x768 না হলেও Ratio অনুযায়ী কাজ করবে
    width, height = img.size
    sx = width / 1364.0
    sy = height / 768.0

    # 1364x768 অনুযায়ী ফিক্সড পিক্সেল বক্স
    left_box = (
        int(655 * sx), int(268 * sy),
        int(915 * sx), int(382 * sy)
    )
    right_box = (
        int(1055 * sx), int(268 * sy),
        int(1320 * sx), int(382 * sy)
    )

    draw = ImageDraw.Draw(img)
    font_size = max(20, int(42 * sy))  # 1364x768 এ ফন্ট সাইজ ৪২px
    font = get_font(font_size)
    text_color = (15, 35, 80, 255)  # ডার্ক নেভি ব্লু

    draw_centered_text(draw, left_box, f"{from_amount} {from_currency}", font, text_color)
    draw_centered_text(draw, right_box, f"{to_amount} {to_currency}", font, text_color)

    output = io.BytesIO()
    img.convert("RGB").save(output, format="JPEG", quality=92)
    output.seek(0)

    return send_file(output, mimetype="image/jpeg")

# =========================
# এরর হ্যান্ডলার
# =========================
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Route not found"}), 404

# =========================
# রান
# =========================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)