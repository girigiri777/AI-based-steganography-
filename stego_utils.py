import base64
import zlib
import hashlib
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from PIL import Image
import os
import random

# ===================================================================
# UTILITY / ENCRYPTION FUNCTIONS
# ===================================================================

def get_aes_key(password):
    """Derive a 256-bit AES key from a password using SHA-256."""
    return hashlib.sha256(password.encode()).digest()

def encrypt_data(data, password):
    """Encrypt a string using AES-256-CBC with the given password.
    Returns a base64-encoded string containing IV + ciphertext."""
    key = get_aes_key(password)
    cipher = AES.new(key, AES.MODE_CBC)
    ct_bytes = cipher.encrypt(pad(data.encode('utf-8'), AES.block_size))
    # Return base64 encoded string combining iv and ciphertext
    return base64.b64encode(cipher.iv + ct_bytes).decode('utf-8')

def decrypt_data(b64_data, password):
    """Decrypt a base64-encoded AES-256-CBC ciphertext using the given password.
    Returns the plaintext string, or None if decryption fails (wrong password)."""
    try:
        raw_data = base64.b64decode(b64_data)
        iv = raw_data[:16]
        ct = raw_data[16:]
        key = get_aes_key(password)
        cipher = AES.new(key, AES.MODE_CBC, iv)
        pt = unpad(cipher.decrypt(ct), AES.block_size)
        return pt.decode('utf-8')
    except Exception as e:
        return None

# ===================================================================
# TEXT STEGANOGRAPHY — SEPARATE MODULES
# ===================================================================

# Zero-width characters for binary encoding
ZW_CHARS = ['\u200C', '\u200D', '\u200E', '\u200F']


# ----- Module 1: Input Module -----
def input_module(text):
    """Input Module: Validates the input text.
    Ensures the text is a non-empty string and strips whitespace.
    Returns the cleaned text or raises ValueError if invalid."""
    if not text or not isinstance(text, str):
        raise ValueError("Input text must be a non-empty string.")
    cleaned = text.strip()
    if len(cleaned) == 0:
        raise ValueError("Input text cannot be empty or whitespace only.")
    return cleaned


# ----- Module 2: Compression Module -----
def compression_module(text):
    """Compression Module: Compresses the input text using zlib.
    Returns the compressed data as a hex string for safe text handling."""
    compressed_bytes = zlib.compress(text.encode('utf-8'))
    return compressed_bytes.hex()


# ----- Module 3: Character Grouping Module -----
def character_grouping_module(text):
    """Character Grouping Module: Converts text into binary representation.
    Each character is converted to its 8-bit binary equivalent.
    Returns a binary string."""
    return ''.join(format(ord(c), '08b') for c in text)


# ----- Module 4: Text Generation Module -----
def text_generation_module(text=None):
    """Text Generation Module: Generates AI-simulated carrier text.
    The carrier text is used to hide the secret message within it.
    The 'text' parameter is accepted for interface consistency but the
    carrier is generated independently from a pool of sentences."""
    sentences = [
        "AI is revolutionizing the way we work and live.",
        "The future of technology relies on machine learning.",
        "Deep learning models require vast amounts of data.",
        "Cybersecurity measures must adapt to intelligent threats.",
        "Natural language processing bridges humans and machines.",
        "Steganography conceals messages within non-secret data.",
        "Modern encryption ensures data confidentiality and integrity.",
        "Quantum computing presents new challenges for cryptography.",
        "Neural networks are inspired by the human brain.",
        "Data privacy is a fundamental right in the digital age."
    ]
    return random.choice(sentences)


# ----- Module 5: Embedding Module -----
def embedding_module(cover_text, secret_text, password):
    """Embedding Module: Embeds an encrypted secret message into cover text
    using zero-width Unicode characters.

    Pipeline:
    1. Validate input via input_module
    2. Compress secret text via compression_module
    3. Encrypt compressed data using AES with password
    4. Convert encrypted data to binary via character_grouping_module
    5. Map binary pairs to zero-width characters
    6. Insert zero-width characters into the middle of cover text

    Returns the stego text (cover text with hidden zero-width payload)."""
    # Step 1: Validate
    validated_secret = input_module(secret_text)

    if not password or not isinstance(password, str) or len(password.strip()) == 0:
        raise ValueError("Password is required and cannot be empty.")

    # Step 2: Compress
    compressed_hex = compression_module(validated_secret)

    # Step 3: Encrypt
    encrypted_b64 = encrypt_data(compressed_hex, password)

    # Step 4: Convert to binary
    binary_payload = character_grouping_module(encrypted_b64)

    # Step 5: Map binary pairs to zero-width characters
    hidden_payload = ""
    for i in range(0, len(binary_payload), 2):
        chunk = binary_payload[i:i + 2]
        if chunk == '00':
            hidden_payload += ZW_CHARS[0]
        elif chunk == '01':
            hidden_payload += ZW_CHARS[1]
        elif chunk == '10':
            hidden_payload += ZW_CHARS[2]
        elif chunk == '11':
            hidden_payload += ZW_CHARS[3]

    # Step 6: Embed in the middle of the cover text
    if not cover_text or len(cover_text.strip()) == 0:
        cover_text = text_generation_module()

    mid = len(cover_text) // 2
    stego_text = cover_text[:mid] + hidden_payload + cover_text[mid:]
    return stego_text


# ----- Module 6: Extraction Module -----
def extraction_module(stego_text, password):
    """Extraction Module: Extracts the encrypted payload from stego text.

    Pipeline:
    1. Scan stego text for zero-width characters
    2. Reconstruct binary from zero-width character sequence
    3. Convert binary back to base64 text
    4. Decrypt using AES with password
    5. Return the compressed hex string (still needs decompression)

    Returns the decrypted compressed hex, or an error message string."""
    if not stego_text or not isinstance(stego_text, str):
        raise ValueError("Stego text is required.")

    if not password or not isinstance(password, str) or len(password.strip()) == 0:
        raise ValueError("Password is required for extraction.")

    # Step 1: Extract zero-width characters
    zw_extracted = [c for c in stego_text if c in ZW_CHARS]
    if not zw_extracted:
        return None  # No hidden message found

    # Step 2: Reconstruct binary
    binary_payload = ""
    for c in zw_extracted:
        if c == ZW_CHARS[0]:
            binary_payload += '00'
        elif c == ZW_CHARS[1]:
            binary_payload += '01'
        elif c == ZW_CHARS[2]:
            binary_payload += '10'
        elif c == ZW_CHARS[3]:
            binary_payload += '11'

    # Step 3: Convert binary to text (base64 encoded ciphertext)
    b64_payload = ""
    for i in range(0, len(binary_payload), 8):
        byte = binary_payload[i:i + 8]
        if len(byte) == 8:
            b64_payload += chr(int(byte, 2))

    # Step 4: Decrypt
    decrypted_hex = decrypt_data(b64_payload, password)
    if decrypted_hex is None:
        return None  # Wrong password / corrupted

    return decrypted_hex


# ----- Module 7: Decoding Module -----
def decoding_module(extracted_hex):
    """Decoding Module: Decompresses the extracted hex data back to the
    original plaintext message.

    Takes the hex string from extraction_module and decompresses it
    using zlib to recover the original secret text."""
    if not extracted_hex or not isinstance(extracted_hex, str):
        raise ValueError("No data to decode.")

    try:
        decompressed_bytes = zlib.decompress(bytes.fromhex(extracted_hex))
        return decompressed_bytes.decode('utf-8')
    except Exception as e:
        raise ValueError(f"Failed to decompress data: {str(e)}")


# ===================================================================
# TEXT STEGANOGRAPHY — HIGH-LEVEL WRAPPERS
# (These call the modular functions above and are used by the routes)
# ===================================================================

def generate_carrier_text():
    """Generate carrier text (wrapper for text_generation_module)."""
    return text_generation_module()

def text_to_binary(text):
    """Convert text to binary (wrapper for character_grouping_module)."""
    return character_grouping_module(text)

def binary_to_text(binary):
    """Convert binary string back to ASCII text."""
    text = ""
    for i in range(0, len(binary), 8):
        byte = binary[i:i + 8]
        if len(byte) == 8:
            text += chr(int(byte, 2))
    return text

def encode_text(secret_text, password):
    """High-level text encoding: validates, compresses, encrypts, and
    embeds the secret text into AI-generated carrier text.
    Uses all modular functions in sequence."""
    # Generate carrier text
    carrier = text_generation_module()
    # Use the embedding module (which internally calls input, compression,
    # character_grouping modules)
    return embedding_module(carrier, secret_text, password)

def decode_text(encoded_text, password):
    """High-level text decoding: extracts, decrypts, and decompresses
    the secret message from stego text.
    Uses extraction_module and decoding_module in sequence."""
    # Extract the encrypted compressed hex
    extracted = extraction_module(encoded_text, password)

    if extracted is None:
        # Check if it was no message or wrong password
        zw_extracted = [c for c in encoded_text if c in ZW_CHARS]
        if not zw_extracted:
            return "No hidden message found."
        else:
            return "Invalid password or corrupted data."

    # Decode (decompress) the extracted data
    try:
        return decoding_module(extracted)
    except ValueError as e:
        return str(e)


# ===================================================================
# IMAGE STEGANOGRAPHY — SEPARATE MODULES (LSB Method)
# ===================================================================

# ----- Image Module 1: Input Module -----
def image_input_module(image_path):
    """Image Input Module: Validates and loads an image file.
    Converts to RGB mode if necessary.
    Returns a PIL Image object."""
    if not image_path or not os.path.exists(image_path):
        raise ValueError(f"Image file not found: {image_path}")

    img = Image.open(image_path)
    # Convert to RGB if not already (handles RGBA, P, L modes etc.)
    if img.mode != 'RGB':
        img = img.convert('RGB')

    return img


# ----- Image Module 2: Embedding Module -----
def image_embedding_module(image, secret_text, password):
    """Image Embedding Module: Embeds encrypted secret text into the image
    using Least Significant Bit (LSB) steganography on the red channel.

    Pipeline:
    1. Validate inputs
    2. Encrypt secret text using AES with password
    3. Convert encrypted data to binary
    4. Append end-of-message delimiter (16 consecutive 1s + terminal 0)
    5. Modify the LSB of the red channel for each pixel
    6. Return the modified image

    Returns a PIL Image with the hidden message embedded."""
    # Validate inputs
    validated_text = input_module(secret_text)

    if not password or not isinstance(password, str) or len(password.strip()) == 0:
        raise ValueError("Password is required for image embedding.")

    if not isinstance(image, Image.Image):
        raise ValueError("A valid PIL Image object is required.")

    # Encrypt the secret text
    encrypted_base64 = encrypt_data(validated_text, password)

    # Convert to binary with end delimiter
    binary_payload = character_grouping_module(encrypted_base64) + '1111111111111110'

    # Check capacity
    width, height = image.size
    max_bits = width * height
    if len(binary_payload) > max_bits:
        raise ValueError(
            f"Image too small to hold the message. Need {len(binary_payload)} "
            f"pixels but image only has {max_bits}."
        )

    # Embed using LSB on red channel
    pixels = image.load()
    data_index = 0
    payload_len = len(binary_payload)

    for y in range(height):
        for x in range(width):
            if data_index < payload_len:
                r, g, b = pixels[x, y]
                bit = int(binary_payload[data_index])
                r = (r & ~1) | bit
                data_index += 1
                pixels[x, y] = (r, g, b)
            else:
                break
        if data_index >= payload_len:
            break

    return image


# ----- Image Module 3: Extraction Module -----
def image_extraction_module(image, password):
    """Image Extraction Module: Extracts hidden data from a stego image
    by reading the LSB of the red channel.

    Pipeline:
    1. Read LSB of red channel pixel by pixel
    2. Check for end-of-message delimiter
    3. Convert binary to base64 text
    4. Decrypt using AES with password
    5. Return the raw decrypted text

    Returns the decrypted secret text, or error message string."""
    if not isinstance(image, Image.Image):
        raise ValueError("A valid PIL Image object is required.")

    if not password or not isinstance(password, str) or len(password.strip()) == 0:
        raise ValueError("Password is required for extraction.")

    pixels = image.load()
    width, height = image.size

    binary_data = ""
    delimiter = '1111111111111110'

    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            binary_data += str(r & 1)

            if len(binary_data) >= 16 and binary_data.endswith(delimiter):
                # Found the delimiter — extract the payload
                payload_binary = binary_data[:-16]
                b64_payload = binary_to_text(payload_binary)
                decrypted_text = decrypt_data(b64_payload, password)
                if decrypted_text is None:
                    return None  # Wrong password
                return decrypted_text

    return None  # No delimiter found


# ----- Image Module 4: Decoding Module -----
def image_decoding_module(data):
    """Image Decoding Module: Post-processes extracted data if needed.
    For image steganography, the extraction module already returns the
    final plaintext, so this module validates and returns it.
    Can be extended for additional decoding steps."""
    if data is None:
        raise ValueError("No data to decode — extraction may have failed.")

    if not isinstance(data, str):
        raise ValueError("Expected string data for decoding.")

    return data


# ===================================================================
# IMAGE STEGANOGRAPHY — HIGH-LEVEL WRAPPERS
# (These call the modular functions above and are used by the routes)
# ===================================================================

def encode_image(img_path, secret_text, password, output_path):
    """High-level image encoding: loads image, embeds secret, saves output.
    Uses image_input_module and image_embedding_module."""
    # Load and validate image
    img = image_input_module(img_path)

    # Embed secret text into the image
    stego_img = image_embedding_module(img, secret_text, password)

    # Save the result as PNG (lossless to preserve LSB data)
    stego_img.save(output_path, format="PNG")
    return output_path

def decode_image(img_path, password):
    """High-level image decoding: loads stego image, extracts secret.
    Uses image_input_module, image_extraction_module, and image_decoding_module."""
    # Load and validate image
    img = image_input_module(img_path)

    # Extract hidden data
    raw_data = image_extraction_module(img, password)

    if raw_data is None:
        # Determine the cause
        pixels = img.load()
        binary_data = ""
        delimiter = '1111111111111110'
        width, height = img.size
        found_delimiter = False
        for y in range(height):
            for x in range(width):
                r, g, b = pixels[x, y]
                binary_data += str(r & 1)
                if len(binary_data) >= 16 and binary_data.endswith(delimiter):
                    found_delimiter = True
                    break
            if found_delimiter:
                break

        if found_delimiter:
            return "Invalid password or corrupted image."
        else:
            return "No hidden message found."

    # Decode (post-process)
    return image_decoding_module(raw_data)
