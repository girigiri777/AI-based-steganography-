import stego_utils as stego
import json
import base64

def encode_gps(lat, lng, secret_text, password):
    """
    Hides secret_text inside a GPS location packet using encryption.
    """
    # 1. Encrypt the secret text
    encrypted_payload = stego.encrypt_data(secret_text, password)
    
    # 2. Create a location packet (JSON) and encode to base64 to look like a "Token"
    packet = {
        "lat": lat,
        "lng": lng,
        "data": encrypted_payload
    }
    
    packet_json = json.dumps(packet)
    stego_token = base64.b64encode(packet_json.encode()).decode()
    
    # Return a formatted "Stego Coordinate"
    return f"LOC-{stego_token}"

def decode_gps(stego_token, password):
    """
    Extracts the location and secret message from a GPS stego token.
    """
    try:
        if stego_token.startswith("LOC-"):
            stego_token = stego_token[4:]
            
        # 1. Decode the token
        decoded_json = base64.b64decode(stego_token).decode()
        packet = json.loads(decoded_json)
        
        lat = packet.get("lat")
        lng = packet.get("lng")
        encrypted_data = packet.get("data")
        
        # 2. Decrypt the secret message
        secret_text = stego.decrypt_data(encrypted_data, password)
        
        if secret_text is None:
            return None # Invalid password
            
        return {
            "lat": lat,
            "lng": lng,
            "secret": secret_text
        }
    except Exception as e:
        return None
