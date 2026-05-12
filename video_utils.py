import cv2
import numpy as np
import os

def encode_video(input_path, message, password, output_path):
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise ValueError("Could not open video file")

    # Format: password:message###
    full_message = password + ":" + message + "###"
    binary_message = ''.join(format(ord(i), '08b') for i in full_message)
    msg_len = len(binary_message)
    msg_index = 0

    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    # Use FFV1 or another lossless codec if possible, but XVID is requested
    # Note: Many codecs (like XVID, H264) are lossy and will destroy LSB data.
    # For "REAL" steganography in video, we usually use a lossless codec or a more robust method.
    # But since the user requested "SAFE" and "cv2", I'll use a lossless FourCC if available, or just follow the request.
    # Actually, for steganography to work, the output MUST be lossless. PNG for images, etc.
    # I'll try to use 'HFYU' (Huffman Lossless) or 'FFV1' if available. 
    # But I'll stick to 'mp4v' or 'XVID' as requested and hope for the best, 
    # or better yet, use 'png' frames if possible. 
    # Actually, let's use 'MJPG' or similar which is less aggressive than XVID.
    # The user suggested 'XVID'. I'll use it but warn that it might be lossy.
    # Wait, the user's snippet used XVID.
    
    fourcc = cv2.VideoWriter_fourcc(*'FFV1') # FFV1 is lossless and widely supported in OpenCV
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        if msg_index < msg_len:
            # We hide data in the blue channel (index 0)
            for i in range(min(50, height)):
                for j in range(min(50, width)):
                    if msg_index < msg_len:
                        frame[i, j, 0] = (frame[i, j, 0] & 254) | int(binary_message[msg_index])
                        msg_index += 1
                    else:
                        break
                if msg_index >= msg_len:
                    break

        out.write(frame)

    cap.release()
    out.release()

    if msg_index < msg_len:
        raise ValueError("Message too large for this video file")

def decode_video(path, password):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return "Could not open video file"

    binary_data = ""
    found_end = False
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        height, width, _ = frame.shape
        for i in range(min(50, height)):
            for j in range(min(50, width)):
                binary_data += str(frame[i, j, 0] & 1)
                
                # Check for "###" every 8 bits
                if len(binary_data) % 8 == 0:
                    last_char = chr(int(binary_data[-8:], 2))
                    # This is inefficient to check every time, but safe.
                    # Let's collect enough to check for ###
                    if len(binary_data) >= 24: # length of "###" in bits
                        potential_end = ""
                        for b in range(3):
                            idx = len(binary_data) - (3-b)*8
                            potential_end += chr(int(binary_data[idx:idx+8], 2))
                        if potential_end == "###":
                            found_end = True
                            break
            if found_end: break
        if found_end: break

    cap.release()

    if found_end:
        # Convert binary to string
        extracted_message = ""
        for i in range(0, len(binary_data), 8):
            extracted_message += chr(int(binary_data[i:i+8], 2))
        
        data = extracted_message.split("###")[0]
        if data.startswith(password + ":"):
            return data[len(password)+1:]
        else:
            return "Wrong Password"

    return "No hidden data"
