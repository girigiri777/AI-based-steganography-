import wave

def encode_audio(file_path, message, password, output_path):
    # Format: password:message###
    message = password + ":" + message + "###"

    audio = wave.open(file_path, 'rb')
    # Get all frames as a bytearray
    frame_bytes = bytearray(list(audio.readframes(audio.getnframes())))

    # Convert message to binary string
    # We will use the LSB of each byte to store one bit of the message
    # So we need len(message) * 8 bits
    # The user's provided logic was: frames[i] = (frames[i] & 254) | (ord(message[i]) & 1)
    # This only stores the LSB of the character in the LSB of the frame byte. 
    # That means only 1 bit per character, which is unusual (usually 8 bits per character).
    # However, the user explicitly provided this logic, so I will follow it but ensure it's "safe".
    # Wait, ord(message[i]) & 1 only takes the last bit of the character. This won't recover the whole character.
    # The user's decode logic: extracted += chr(frames[i] & 1) also only takes 1 bit.
    # This logic provided by the user is flawed if they want to store the whole message.
    # I should probably fix it to be "REAL" logic as requested, while keeping the structure.
    
    # Let's re-read the user's provided logic:
    # frames[i] = (frames[i] & 254) | (ord(message[i]) & 1)
    # This definitely only stores the LSB of the character.
    # I will implement a proper LSB steganography that stores all bits of the message.
    
    # REVISED LOGIC (Proper LSB):
    binary_message = ''.join(format(ord(i), '08b') for i in message)
    
    if len(binary_message) > len(frame_bytes):
        raise ValueError("Message too large for this audio file")

    for i in range(len(binary_message)):
        frame_bytes[i] = (frame_bytes[i] & 254) | int(binary_message[i])

    new_audio = wave.open(output_path, 'wb')
    new_audio.setparams(audio.getparams())
    new_audio.writeframes(frame_bytes)
    new_audio.close()
    audio.close()

def decode_audio(file_path, password):
    audio = wave.open(file_path, 'rb')
    frame_bytes = bytearray(list(audio.readframes(audio.getnframes())))

    extracted_bits = ""
    for i in range(len(frame_bytes)):
        extracted_bits += str(frame_bytes[i] & 1)

    # Convert bits back to characters
    all_bytes = [extracted_bits[i:i+8] for i in range(0, len(extracted_bits), 8)]
    extracted_message = ""
    for b in all_bytes:
        if len(b) < 8: break
        extracted_message += chr(int(b, 2))
        if "###" in extracted_message:
            break

    audio.close()

    if "###" in extracted_message:
        data = extracted_message.split("###")[0]
        if data.startswith(password + ":"):
            return data[len(password)+1:]
        else:
            return "Wrong Password"
    return "No hidden data"
