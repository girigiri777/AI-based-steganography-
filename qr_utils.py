import qrcode
import cv2
import numpy as np
import os
import stego_utils as stego

def encode_qr(cover_path, secret_text, password, output_path):
    """
    Embeds encrypted secret_text into an existing QR code image (LSB).
    """
    # 1. Load cover QR image
    img = stego.image_input_module(cover_path)
    
    # 2. Embed using the same modular logic as Image Steganography
    # We can just reuse the image_embedding_module from stego_utils
    stego_img = stego.image_embedding_module(img, secret_text, password)
    
    # 3. Save as PNG
    stego_img.save(output_path, format="PNG")
    return output_path

def decode_qr(image_path, password):
    """
    Extracts data from a stego QR code image.
    """
    # Reuses image_extraction_module
    img = stego.image_input_module(image_path)
    raw_data = stego.image_extraction_module(img, password)
    
    if raw_data is None:
        return "Invalid password or no hidden data found in this QR code."

    return raw_data
