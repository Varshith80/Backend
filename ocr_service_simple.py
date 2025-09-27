from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import pytesseract
from PIL import Image, ImageOps, ImageFilter, ImageEnhance
import json
import datetime
import requests

app = Flask(__name__)
CORS(app)  # Enable CORS for all origins

# Path to your project root and database
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB_PATH = os.path.join(PROJECT_ROOT, 'db.json')

def save_temp_image(file_storage):
    """Save the uploaded file temporarily and return its path."""
    img_bytes = file_storage.read()
    timestamp = datetime.datetime.utcnow().timestamp()
    tmp_path = os.path.join(os.path.dirname(__file__), f'tmp_upload_{timestamp}.png')
    with open(tmp_path, 'wb') as f:
        f.write(img_bytes)
    return tmp_path

def preprocess_image_pil(path):
    """Preprocess the image to improve OCR accuracy."""
    try:
        img = Image.open(path).convert('RGB')
        img = ImageOps.autocontrast(img, cutoff=1)
        img = img.filter(ImageFilter.MedianFilter(size=3))
        
        if img.width > 1800:
            ratio = 1800 / img.width
            new_height = int(img.height * ratio)
            img = img.resize((1800, new_height), Image.Resampling.LANCZOS)
        
        img = ImageEnhance.Contrast(img).enhance(1.2)
        img = ImageEnhance.Sharpness(img).enhance(1.1)
        return img
    except Exception as e:
        print(f"Preprocessing error: {e}")
        return Image.open(path).convert('RGB')

def perform_ocr(img_path):
    """Perform OCR using Tesseract with multiple configs to get best result."""
    try:
        img = preprocess_image_pil(img_path)
        
        configs = [
            '--oem 3 --psm 6',
            '--oem 3 --psm 3', 
            '--oem 3 --psm 11'
        ]
        
        best_text = ""
        for cfg in configs:
            try:
                text = pytesseract.image_to_string(img, config=cfg, lang='eng')
                if len(text.strip()) > len(best_text.strip()):
                    best_text = text
            except Exception:
                continue
                
        return best_text.strip()
    except Exception as e:
        print(f"OCR error: {e}")
        return ""

@app.route('/api/ocr', methods=['POST'])
def ocr_endpoint():
    """Endpoint to receive a certificate file, run OCR, and return results."""
    
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    f = request.files['file']
    if not f.filename:
        return jsonify({"error": "No file selected"}), 400
    
    tmp_path = None
    try:
        # Save uploaded file temporarily
        tmp_path = save_temp_image(f)
        
        # Perform OCR
        text = perform_ocr(tmp_path)
        
        # Return result
        result = {
            'extractedtext': text,
            'parsedfields': text[:200] + '...' if len(text) > 200 else text,
            'verification': {
                'matched': False,
                'method': 'basic',
                'score': 0.0
            }
        }
        
        return jsonify(result)
        
    except Exception as e:
        print(f"OCR processing error: {e}")
        return jsonify({"error": f"Processing failed: {e}"}), 500
    finally:
        # Clean up temp file
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({"status": "OK", "service": "OCR Service"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
